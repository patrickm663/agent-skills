#!/usr/bin/env python3
"""McKinsey-standard .pptx QA auditor and visual slide preview renderer.

Usage:
    python3 audit_deck.py deck.pptx [--render-dir ./previews] [--strict] [--json]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable

from lxml import etree
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn

EMU_PER_INCH = 914400.0
EXPECTED_W = 13.333
EXPECTED_H = 7.500

BANNED_BUZZWORDS = [
    r"\bdelve(?:s|d|ing)?\b",
    r"\btapestry\b",
    r"\bleverage(?:s|d|ing)?\b",
    r"\bunlock(?:s|ed|ing)?\b",
    r"\bunleash(?:es|ed|ing)?\b",
    r"\bseamless(?:ly)?\b",
    r"\bgame[- ]changing\b",
    r"\btransformative\b",
    r"\bholistic(?:ally)?\b",
    r"\bsynerg(?:y|ies|istic)\b",
    r"\bempower(?:s|ed|ing|ment)?\b",
    r"\bparadigm shift\b",
    r"\bcutting[- ]edge\b",
    r"\bbest[- ]in[- ]class\b",
    r"\bworld[- ]class\b",
    r"\brobust\b",
    r"\blandscape\b",
    r"\brevolutioniz(?:e|es|ed|ing)\b",
    r"\belevate(?:s|d|ing)?\b",
    r"\bstreamlin(?:e|es|ed|ing)\b",
    r"\becosystem(?:s)?\b",
    r"\bnext[- ]generation\b",
    r"\bspearhead(?:s|ed|ing)?\b",
    r"\bfoster(?:s|ed|ing)?\b",
    r"\bharness(?:es|ed|ing)?\b",
    r"\brealm\b",
    r"\bpivotal\b",
    r"\bbeacon\b",
    r"\bcatalyst\b",
    r"\bsupercharg(?:e|es|ed|ing)\b",
    r"\bturbocharg(?:e|es|ed|ing)\b",
    r"\bfuture[- ]proof(?:ing)?\b",
    r"\blow[- ]hanging fruit\b",
    r"\bboil the ocean\b",
    r"\bmove the needle\b",
    r"\bnorth star\b",
    r"\bvalue[- ]add\b",
    r"\bdeep dive\b",
    r"\bmission[- ]critical\b",
]
BUZZWORD_RE = re.compile("|".join(BANNED_BUZZWORDS), re.IGNORECASE)
ANTITHESIS_RE = re.compile(
    r"\bnot\s+(?:just|only|merely)\b[^.!?\n]{1,60}(?:—|--|-|,|;)\s*(?:it\s+is|it's|they\s+are|we\s+are)\b",
    re.IGNORECASE,
)
EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001F9FF"
    "\U0001FA00-\U0001FAFF"
    "\u2600-\u26FF"
    "\u2700-\u27BF"
    "]",
    flags=re.UNICODE,
)
NUMERIC_CLAIM_RE = re.compile(r"(?:\$\s*\d|\d+(?:\.\d+)?\s*%|\b\d+(?:\.\d+)?\s*(?:bps|x|M|B|K)\b)", re.IGNORECASE)

RAW_TEX_CMD_RE = re.compile(
    r"\\(?:frac|dfrac|tfrac|sum|int|prod|exp|log|ln|sqrt|alpha|beta|gamma|delta|epsilon|"
    r"theta|kappa|lambda|mu|rho|sigma|omega|mathrm|mathbf|mathit|text|mathbb|mathcal|"
    r"left|right|cdot|times|leq|geq|neq|approx|partial|nabla|infty)\b"
)
RAW_TEX_SPAN_RE = re.compile(r"(?<!\\)\$([^$\n]{1,120})(?<!\\)\$")
ASCII_GREEK_RE = re.compile(
    r"\b(?:alpha|beta|gamma|delta|epsilon|theta|kappa|lambda|mu|rho|sigma|omega)"
    r"\s*(?:_[A-Za-z0-9]+|[=<>≤≥≈±]|/\s*yr\b)",
    re.IGNORECASE,
)
ASCII_MATH_FN_RE = re.compile(r"\b(?:exp|ln|log1p|sqrt)\s*\(")
ASCII_POW_RE = re.compile(r"\b[A-Za-z0-9_]+\^[A-Za-z0-9_({+-]+")
ASCII_OP_RE = re.compile(r"(?:<=|>=|!=|->|<-)")
SCI_NOTATION_RE = re.compile(r"\b\d+(?:\.\d+)?e[-+]\d+\b")
CODE_FILE_RE = re.compile(
    r"\b[\w-]+\.(?:py|jl|ipynb|json|csv|tsv|parquet|yaml|yml|toml|sql|sh|md|pkl|onnx)\b",
    re.IGNORECASE,
)
SNAKE_CASE_RE = re.compile(r"\b[A-Za-z]+_[A-Za-z0-9_]+\b")


@dataclass
class Issue:
    severity: str  # "ERROR" | "WARNING"
    slide: int
    category: str
    message: str


def _in(emu: int | None) -> float:
    return (emu or 0) / EMU_PER_INCH


def _is_dark_slide(slide: Any) -> bool:
    try:
        fill = slide.background.fill
        if fill.type is not None and fill.fore_color and fill.fore_color.rgb:
            r, g, b = fill.fore_color.rgb
            return (0.299 * r + 0.587 * g + 0.114 * b) < 90
    except Exception:
        pass
    return False


def _is_divider_or_cover(slide_idx: int, slide: Any) -> bool:
    if slide_idx == 1:
        return True
    if _is_dark_slide(slide):
        return True
    non_bg = [s for s in slide.shapes if not (_in(s.width) > 12.5 and _in(s.height) > 6.5)]
    if len(non_bg) <= 3 and not any(s.has_table or s.shape_type == MSO_SHAPE_TYPE.PICTURE for s in slide.shapes):
        return True
    return False


def _iter_slide_texts(slide: Any) -> Iterable[tuple[str, str]]:
    """Yield (location_label, text) from all shapes and tables on a slide."""
    for s_idx, shape in enumerate(slide.shapes, start=1):
        if shape.has_text_frame:
            txt = shape.text_frame.text.strip()
            if txt:
                yield f"shape#{s_idx}", txt
        if shape.has_table:
            for r_i, row in enumerate(shape.table.rows):
                for c_i, cell in enumerate(row.cells):
                    ctxt = cell.text.strip()
                    if ctxt:
                        yield f"table#{s_idx}[r{r_i},c{c_i}]", ctxt


def _estimate_text_height_in(shape: Any) -> tuple[float, float]:
    """Return (required_height_in, available_height_in) for a text-frame shape."""
    tf = shape.text_frame
    w_in = max(_in(shape.width) - _in(tf.margin_left) - _in(tf.margin_right), 0.2)
    h_in = max(_in(shape.height) - _in(tf.margin_top) - _in(tf.margin_bottom), 0.1)

    total_h = 0.0
    for para in tf.paragraphs:
        text = para.text
        if not text:
            total_h += (11.0 / 72.0) * 1.15
            continue

        # Determine dominant font size and bold factor
        sizes = [r.font.size.pt for r in para.runs if r.font.size is not None]
        bolds = [bool(r.font.bold) for r in para.runs if r.text.strip()]
        pt = max(sizes) if sizes else 11.0
        is_bold = any(bolds)
        char_factor = 0.56 if is_bold else 0.50
        avg_char_in = (pt * char_factor) / 72.0
        chars_per_line = max(int(w_in / max(avg_char_in, 0.03)), 4)

        lines = 0
        for raw_line in text.splitlines() or [""]:
            words = raw_line.split()
            if not words:
                lines += 1
                continue
            cur = 0
            line_cnt = 1
            for w in words:
                add = len(w) + (1 if cur > 0 else 0)
                if cur + add > chars_per_line:
                    line_cnt += 1
                    cur = len(w)
                else:
                    cur += add
            lines += line_cnt

        lsp = para.line_spacing if isinstance(para.line_spacing, (int, float)) else 1.18
        total_h += lines * (pt / 72.0) * lsp
        if para.space_after:
            total_h += para.space_after.pt / 72.0

    return total_h, h_in


def _bbox(shape: Any) -> tuple[float, float, float, float]:
    x = _in(shape.left)
    y = _in(shape.top)
    w = _in(shape.width)
    h = _in(shape.height)
    return x, y, x + w, y + h


def _is_chart_exhibit_shape(shape: Any) -> bool:
    """True when shape is a chart/graph picture (excluding LaTeX equation images)."""
    if shape.shape_type != MSO_SHAPE_TYPE.PICTURE:
        return False
    name = (getattr(shape, "name", "") or "").lower()
    if name == "latex_eq":
        return False
    if name == "chart_exhibit":
        return True
    return _in(shape.height) >= 1.80


def _find_raw_latex_matches(text: str) -> list[str]:
    """Detect unrendered LaTeX commands or math spans without flagging currency."""
    hits: list[str] = []
    for m in RAW_TEX_CMD_RE.finditer(text):
        hits.append(m.group(0))
    for m in RAW_TEX_SPAN_RE.finditer(text):
        inner = m.group(1)
        if re.search(r"[\\_^={}]", inner):
            hits.append(m.group(0))
        elif not re.match(r"^\s*(?:\d|[MBKmkb]\b|\))", inner) and re.search(r"[+\-*/<>]", inner):
            hits.append(m.group(0))
    return hits


def _is_content_shape(shape: Any) -> bool:
    """True if shape is a visual content block (text/image/table), not a rule/background."""
    w = _in(shape.width)
    h = _in(shape.height)
    if min(w, h) <= 0.12:
        return False
    if shape.has_table or shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
        return True
    if shape.has_text_frame and shape.text_frame.text.strip():
        return True
    return False


def audit_pptx(pptx_path: Path) -> tuple[list[Issue], dict[str, Any]]:
    issues: list[Issue] = []

    if not pptx_path.exists():
        return [Issue("ERROR", 0, "file", f"File not found: {pptx_path}")], {}

    if not zipfile.is_zipfile(pptx_path):
        return [Issue("ERROR", 0, "ooxml", "Not a valid .pptx zip archive")], {}

    try:
        prs = Presentation(str(pptx_path))
    except Exception as exc:
        return [Issue("ERROR", 0, "ooxml", f"Failed to parse .pptx: {exc}")], {}

    n_slides = len(prs.slides)
    if n_slides == 0:
        issues.append(Issue("ERROR", 0, "structure", "Presentation has 0 slides"))

    sw = _in(prs.slide_width)
    sh = _in(prs.slide_height)
    if abs(sw - EXPECTED_W) > 0.15 or abs(sh - EXPECTED_H) > 0.15:
        issues.append(
            Issue(
                "WARNING",
                0,
                "canvas",
                f"Slide size is {sw:.3f}\" x {sh:.3f}\", expected 16:9 widescreen ({EXPECTED_W}\" x {EXPECTED_H}\")",
            )
        )

    all_fonts: set[str] = set()
    content_slides = 0
    graph_slides = 0
    max_slide_words = 0
    non_graph_streak = 0

    for s_idx, slide in enumerate(prs.slides, start=1):
        is_special = _is_divider_or_cover(s_idx, slide)
        has_chart_or_table = False
        has_chart_exhibit = False
        has_table = False
        has_numeric = False
        has_footer = False
        slide_words = 0

        # 1. Buzzwords, emojis, antithesis tics, raw LaTeX, ASCII math, code leakage
        for loc, txt in _iter_slide_texts(slide):
            if NUMERIC_CLAIM_RE.search(txt):
                has_numeric = True
            for m in BUZZWORD_RE.finditer(txt):
                issues.append(
                    Issue(
                        "ERROR",
                        s_idx,
                        "buzzword",
                        f"Banned AI/consulting cliché '{m.group(0)}' in {loc}",
                    )
                )
            for m in ANTITHESIS_RE.finditer(txt):
                issues.append(
                    Issue(
                        "WARNING",
                        s_idx,
                        "style",
                        f"Antithesis cliché ('{m.group(0)}') in {loc}; state concrete facts instead",
                    )
                )
            if EMOJI_RE.search(txt):
                issues.append(
                    Issue(
                        "ERROR",
                        s_idx,
                        "emoji",
                        f"Emoji character detected in {loc}; use clean text or Harvey balls",
                    )
                )

            raw_tex = _find_raw_latex_matches(txt)
            if raw_tex:
                issues.append(
                    Issue(
                        "ERROR",
                        s_idx,
                        "latex",
                        f"Unrendered raw LaTeX '{raw_tex[0]}' in {loc}; render via deck.add_latex() or chart_kit",
                    )
                )

            ascii_hits: list[str] = []
            for rx in (ASCII_GREEK_RE, ASCII_MATH_FN_RE, ASCII_POW_RE, ASCII_OP_RE, SCI_NOTATION_RE):
                m_asc = rx.search(txt)
                if m_asc:
                    ascii_hits.append(m_asc.group(0))
            if ascii_hits:
                issues.append(
                    Issue(
                        "WARNING",
                        s_idx,
                        "latex",
                        f"ASCII math/scientific notation '{ascii_hits[0]}' in {loc}; use plain executive prose or deck.add_latex()",
                    )
                )

            m_file = CODE_FILE_RE.search(txt)
            if m_file:
                issues.append(
                    Issue(
                        "WARNING",
                        s_idx,
                        "formality",
                        f"Internal code/data filename '{m_file.group(0)}' in {loc}; cite a formal business source instead",
                    )
                )

            m_snake = SNAKE_CASE_RE.search(txt)
            if m_snake:
                issues.append(
                    Issue(
                        "WARNING",
                        s_idx,
                        "formality",
                        f"Code-style identifier '{m_snake.group(0)}' in {loc}; use plain English or LaTeX subscripts",
                    )
                )

        # 2. Bounds, overflow, density, typography, and header/footer detection
        header_candidates: list[tuple[float, str, float]] = []
        content_boxes: list[tuple[int, str, tuple[float, float, float, float]]] = []

        for sh_idx, shape in enumerate(slide.shapes, start=1):
            x1, y1, x2, y2 = _bbox(shape)
            w = x2 - x1
            h = y2 - y1

            if x1 < -0.03 or y1 < -0.03 or x2 > sw + 0.03 or y2 > sh + 0.03:
                issues.append(
                    Issue(
                        "ERROR",
                        s_idx,
                        "bounds",
                        f"Shape#{sh_idx} extends outside slide canvas ({x1:.2f}, {y1:.2f}, {x2:.2f}, {y2:.2f})",
                    )
                )

            if shape.has_table:
                has_chart_or_table = True
                has_table = True
                for row in shape.table.rows:
                    for cell in row.cells:
                        ct = cell.text.strip()
                        if ct:
                            slide_words += len(ct.split())
            if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                has_chart_or_table = True
                if _is_chart_exhibit_shape(shape):
                    has_chart_exhibit = True

            if shape.has_text_frame:
                txt = shape.text_frame.text.strip()
                if txt and y1 >= 6.80:
                    has_footer = True

                # Collect font metrics
                pt_sizes: list[float] = []
                for p in shape.text_frame.paragraphs:
                    for r in p.runs:
                        if r.font.name:
                            all_fonts.add(r.font.name)
                        if r.font.size is not None:
                            pt = r.font.size.pt
                            pt_sizes.append(pt)
                            if pt < 7.5:
                                issues.append(
                                    Issue("WARNING", s_idx, "typography", f"Font size {pt:.1f}pt < 7.5pt in shape#{sh_idx}")
                                )
                            elif pt < 8.5 and 1.25 < y1 < 6.80:
                                issues.append(
                                    Issue("WARNING", s_idx, "typography", f"Body text {pt:.1f}pt < 8.5pt in shape#{sh_idx}")
                                )

                # Word count excluding footer and kicker
                max_pt = max(pt_sizes) if pt_sizes else 11.0
                is_kicker = (y1 < 0.38) and (max_pt <= 9.5)
                if txt and y1 < 6.80 and not is_kicker:
                    slide_words += len(txt.split())

                # Per-panel bullet density check
                if not is_special and 1.25 <= y1 < 6.10 and h >= 0.80:
                    non_empty_paras = [p.text.strip() for p in shape.text_frame.paragraphs if p.text.strip()]
                    if len(non_empty_paras) > 4:
                        issues.append(
                            Issue(
                                "WARNING",
                                s_idx,
                                "density",
                                f"Shape#{sh_idx} has {len(non_empty_paras)} bullets (> 4); keep panels to <= 3-4 concise points",
                            )
                        )
                    for p_txt in non_empty_paras:
                        pw = len(p_txt.split())
                        if pw > 24:
                            issues.append(
                                Issue(
                                    "WARNING",
                                    s_idx,
                                    "density",
                                    f"Bullet in shape#{sh_idx} has {pw} words (> 24); tighten to <= 18 words",
                                )
                            )

                # Header action-title candidate
                if txt and y1 < 1.22 and h >= 0.30:
                    header_candidates.append((max_pt, txt, y1))

                # Text overflow estimate (skip single-line narrow labels/footers)
                if txt and h >= 0.25 and not (y1 >= 6.85):
                    req_h, avail_h = _estimate_text_height_in(shape)
                    if req_h > avail_h * 1.18:
                        issues.append(
                            Issue(
                                "WARNING",
                                s_idx,
                                "overflow",
                                f"Text in shape#{sh_idx} may overflow (est {req_h:.2f}\" vs box {avail_h:.2f}\"): '{txt[:48]}...'",
                            )
                        )

            if shape.has_table:
                for row in shape.table.rows:
                    for cell in row.cells:
                        for p in cell.text_frame.paragraphs:
                            for r in p.runs:
                                if r.font.name:
                                    all_fonts.add(r.font.name)

            if _is_content_shape(shape):
                kind = "table" if shape.has_table else ("image" if shape.shape_type == MSO_SHAPE_TYPE.PICTURE else "text")
                content_boxes.append((sh_idx, kind, (x1, y1, x2, y2)))

        # 3. Action-title, density, & graph tracking on content slides
        if not is_special:
            content_slides += 1
            max_slide_words = max(max_slide_words, slide_words)
            if has_chart_exhibit:
                graph_slides += 1
                non_graph_streak = 0
            else:
                non_graph_streak += 1
                if non_graph_streak == 3:
                    issues.append(
                        Issue(
                            "WARNING",
                            s_idx,
                            "visuals",
                            f"Slides {s_idx - 2:02d}-{s_idx:02d} have 3 consecutive non-graph content slides; break up text/tables with a graph",
                        )
                    )

            is_structured = has_table or (s_idx == 2) or (not has_chart_exhibit)
            warn_cap, err_cap = (115, 150) if is_structured else (85, 120)
            kind_lbl = "structured" if is_structured else "graph"
            if slide_words > err_cap:
                issues.append(
                    Issue(
                        "ERROR",
                        s_idx,
                        "density",
                        f"Slide has {slide_words} words (> {err_cap} max for {kind_lbl} slide); cut text for executive readability",
                    )
                )
            elif slide_words > warn_cap:
                issues.append(
                    Issue(
                        "WARNING",
                        s_idx,
                        "density",
                        f"Slide has {slide_words} words (> {warn_cap} target for {kind_lbl} slide); trim prose",
                    )
                )

            # Pick largest-font candidate in header
            title_cands = [c for c in header_candidates if c[0] >= 14.0]
            if not title_cands:
                issues.append(
                    Issue("ERROR", s_idx, "action-title", "Missing action title (>= 14pt) in header zone (y < 1.22\")")
                )
            else:
                title_pt, title_txt, _ = sorted(title_cands, key=lambda c: c[0], reverse=True)[0]
                word_cnt = len(title_txt.split())
                if word_cnt < 5:
                    issues.append(
                        Issue(
                            "ERROR",
                            s_idx,
                            "action-title",
                            f"Title '{title_txt}' has only {word_cnt} words; use a complete quantified takeaway sentence",
                        )
                    )
                if len(title_txt) > 165:
                    issues.append(
                        Issue(
                            "WARNING",
                            s_idx,
                            "action-title",
                            f"Action title is {len(title_txt)} chars (> 165); tighten to <= 2 lines",
                        )
                    )
                if title_pt < 16.0:
                    issues.append(
                        Issue(
                            "WARNING",
                            s_idx,
                            "typography",
                            f"Action title font size {title_pt:.1f}pt < 16pt",
                        )
                    )

            # Body intrusion into footer zone (ignore footer shapes themselves at y1 >= 6.85)
            for sh_idx, kind, (x1, y1, x2, y2) in content_boxes:
                if 1.20 <= y1 < 6.85 and y2 > 6.92:
                    issues.append(
                        Issue("WARNING", s_idx, "bounds", f"{kind}#{sh_idx} intrudes into footer zone (y2={y2:.2f}\")")
                    )

            # Source check on data slides
            if (has_chart_or_table or has_numeric) and not has_footer:
                issues.append(
                    Issue("WARNING", s_idx, "source", "Slide has data/exhibits but no footer source line (y >= 6.80\")")
                )

        # 4. Overlap check among content shapes
        for i in range(len(content_boxes)):
            id1, k1, (ax1, ay1, ax2, ay2) = content_boxes[i]
            for j in range(i + 1, len(content_boxes)):
                id2, k2, (bx1, by1, bx2, by2) = content_boxes[j]
                ox = min(ax2, bx2) - max(ax1, bx1)
                oy = min(ay2, by2) - max(ay1, by1)
                if ox > 0.06 and oy > 0.06:
                    issues.append(
                        Issue(
                            "ERROR",
                            s_idx,
                            "overlap",
                            f"{k1}#{id1} overlaps {k2}#{id2} by {ox:.2f}\" x {oy:.2f}\"",
                        )
                    )

    if content_slides >= 4:
        graph_ratio = graph_slides / content_slides
        if graph_ratio < 0.50:
            issues.append(
                Issue(
                    "ERROR",
                    0,
                    "visuals",
                    f"Only {graph_slides}/{content_slides} ({graph_ratio:.0%}) content slides feature a graph (< 50%); executive decks must be graph-first",
                )
            )
        elif graph_ratio < 0.60:
            issues.append(
                Issue(
                    "WARNING",
                    0,
                    "visuals",
                    f"Only {graph_slides}/{content_slides} ({graph_ratio:.0%}) content slides feature a graph (< 60%); replace text blocks with data graphs",
                )
            )

    if len(all_fonts) > 2:
        issues.append(
            Issue("WARNING", 0, "typography", f"Found {len(all_fonts)} font families ({', '.join(sorted(all_fonts))}); keep <= 2")
        )

    summary = {
        "slides": n_slides,
        "content_slides": content_slides,
        "graph_slides": graph_slides,
        "max_slide_words": max_slide_words,
        "slide_width_in": round(sw, 3),
        "slide_height_in": round(sh, 3),
        "fonts": sorted(all_fonts),
        "errors": sum(1 for it in issues if it.severity == "ERROR"),
        "warnings": sum(1 for it in issues if it.severity == "WARNING"),
    }
    return issues, summary


# ----------------------------------------------------------------------
# Visual Preview Renderer (LibreOffice if present, else Pillow fallback)
# ----------------------------------------------------------------------

def _find_ttf_fonts() -> tuple[str | None, str | None, str | None]:
    """Locate Regular, Bold, and Italic TrueType fonts on Linux/Termux."""
    candidates_reg = [
        "/system/fonts/DroidSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    candidates_bold = [
        "/system/fonts/DroidSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    candidates_ital: list[str] = []

    try:
        import matplotlib

        mpl_ttf = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
        candidates_reg.insert(0, str(mpl_ttf / "DejaVuSans.ttf"))
        candidates_bold.insert(0, str(mpl_ttf / "DejaVuSans-Bold.ttf"))
        candidates_ital.insert(0, str(mpl_ttf / "DejaVuSans-Oblique.ttf"))
    except Exception:
        pass

    reg = next((p for p in candidates_reg if Path(p).exists()), None)
    bold = next((p for p in candidates_bold if Path(p).exists()), reg)
    ital = next((p for p in candidates_ital if Path(p).exists()), reg)
    return reg, bold, ital


class _FontCache:
    def __init__(self) -> None:
        self.reg_path, self.bold_path, self.ital_path = _find_ttf_fonts()
        self._cache: dict[tuple[str, int], ImageFont.ImageFont] = {}

    def get(self, pt: float, bold: bool = False, italic: bool = False, dpi: int = 120) -> ImageFont.ImageFont:
        px = max(int(round(pt * dpi / 72.0)), 8)
        style = "bold" if bold else ("ital" if italic else "reg")
        key = (style, px)
        if key not in self._cache:
            path = self.bold_path if bold else (self.ital_path if italic else self.reg_path)
            if path:
                self._cache[key] = ImageFont.truetype(path, px)
            else:
                self._cache[key] = ImageFont.load_default()
        return self._cache[key]


def _rgb_tuple(color_obj: Any, default: tuple[int, int, int] = (31, 41, 55)) -> tuple[int, int, int]:
    try:
        if color_obj is not None and color_obj.rgb is not None:
            r, g, b = color_obj.rgb
            return (int(r), int(g), int(b))
    except Exception:
        pass
    return default


def _draw_wrapped_text_frame(
    draw: ImageDraw.ImageDraw,
    tf: Any,
    box_px: tuple[int, int, int, int],
    fonts: _FontCache,
    dpi: int,
    default_color: tuple[int, int, int] = (31, 41, 55),
) -> None:
    x1, y1, x2, y2 = box_px
    ml = int(round(_in(tf.margin_left) * dpi))
    mr = int(round(_in(tf.margin_right) * dpi))
    mt = int(round(_in(tf.margin_top) * dpi))
    mb = int(round(_in(tf.margin_bottom) * dpi))

    inner_x1 = x1 + ml
    inner_x2 = max(inner_x1 + 10, x2 - mr)
    inner_w = inner_x2 - inner_x1
    inner_y1 = y1 + mt
    inner_y2 = max(inner_y1 + 10, y2 - mb)

    # Build visual lines first so we can support TOP/MIDDLE/BOTTOM vertical anchors
    rendered_lines: list[tuple[list[tuple[str, ImageFont.ImageFont, tuple[int, int, int]]], int, int, int]] = []
    for para in tf.paragraphs:
        align = para.alignment or PP_ALIGN.LEFT
        lsp = para.line_spacing if isinstance(para.line_spacing, (int, float)) else 1.15
        space_after = int(round((para.space_after.pt if para.space_after else 0.0) * dpi / 72.0))

        tokens: list[tuple[str, ImageFont.ImageFont, tuple[int, int, int]]] = []
        if para.runs:
            for run in para.runs:
                pt = run.font.size.pt if run.font.size is not None else 11.0
                fnt = fonts.get(pt, bold=bool(run.font.bold), italic=bool(run.font.italic), dpi=dpi)
                col = _rgb_tuple(run.font.color, default_color)
                # Split preserving spaces for clean wrapping
                for part in re.findall(r"\S+\s*|\s+", run.text):
                    tokens.append((part, fnt, col))
        elif para.text:
            fnt = fonts.get(11.0, dpi=dpi)
            for part in re.findall(r"\S+\s*|\s+", para.text):
                tokens.append((part, fnt, default_color))

        if not tokens:
            fnt = fonts.get(10.0, dpi=dpi)
            lh = int(round((10.0 * dpi / 72.0) * lsp))
            rendered_lines.append(([], lh, space_after, int(align)))
            continue

        # Split tokens on explicit newlines first so draw.textlength never sees '\n'
        logical_lines: list[list[tuple[str, ImageFont.ImageFont, tuple[int, int, int]]]] = [[]]
        for tok, fnt, col in tokens:
            chunks = tok.replace("\r", "\n").split("\n")
            for c_idx, chunk in enumerate(chunks):
                if c_idx > 0:
                    logical_lines.append([])
                if chunk:
                    logical_lines[-1].append((chunk, fnt, col))

        para_lines: list[list[tuple[str, ImageFont.ImageFont, tuple[int, int, int]]]] = []
        for l_tokens in logical_lines:
            if not l_tokens:
                para_lines.append([])
                continue
            cur_line: list[tuple[str, ImageFont.ImageFont, tuple[int, int, int]]] = []
            cur_w = 0.0
            for tok, fnt, col in l_tokens:
                tw = draw.textlength(tok, font=fnt)
                if cur_line and cur_w + tw > inner_w and tok.strip():
                    para_lines.append(cur_line)
                    cur_line = [(tok, fnt, col)]
                    cur_w = tw
                else:
                    cur_line.append((tok, fnt, col))
                    cur_w += tw
            if cur_line:
                para_lines.append(cur_line)

        for l_idx, line_segs in enumerate(para_lines):
            # Estimate line height from segment fonts
            max_h = 0
            for _, fnt, _ in line_segs:
                sz = getattr(fnt, "size", 14)
                max_h = max(max_h, sz)
            lh = int(round(max(max_h, 12) * lsp))
            sa = space_after if l_idx == len(para_lines) - 1 else 0
            rendered_lines.append((line_segs, lh, sa, int(align)))

    total_h = sum(lh + sa for _, lh, sa, _ in rendered_lines)
    anchor = tf.vertical_anchor
    if anchor == MSO_ANCHOR.MIDDLE:
        cy = inner_y1 + max(0, (inner_y2 - inner_y1 - total_h) // 2)
    elif anchor == MSO_ANCHOR.BOTTOM:
        cy = max(inner_y1, inner_y2 - total_h)
    else:
        cy = inner_y1

    for segs, lh, sa, align_val in rendered_lines:
        if cy > inner_y2:
            break
        line_w = sum(draw.textlength(t, font=f) for t, f, _ in segs)
        if align_val == int(PP_ALIGN.CENTER):
            cx = inner_x1 + max(0.0, (inner_w - line_w) / 2.0)
        elif align_val == int(PP_ALIGN.RIGHT):
            cx = inner_x2 - line_w
        else:
            cx = float(inner_x1)

        for t, f, col in segs:
            draw.text((cx, cy), t, font=f, fill=col)
            cx += draw.textlength(t, font=f)
        cy += lh + sa


def _cell_border_style(cell: Any, side: str) -> tuple[int, tuple[int, int, int]] | None:
    tc_pr = cell._tc.tcPr
    if tc_pr is None:
        return None
    ln = tc_pr.find(qn(f"a:{side}"))
    if ln is None or ln.find(qn("a:noFill")) is not None:
        return None
    w_emu = int(ln.get("w", "12700"))
    w_px = max(1, int(round((w_emu / 12700.0) * (120.0 / 72.0))))
    srgb = ln.find(f".//{qn('a:srgbClr')}")
    if srgb is not None and srgb.get("val"):
        hx = srgb.get("val")
        col = (int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16))
    else:
        col = (203, 213, 225)
    return w_px, col


def _render_with_pillow(pptx_path: Path, render_dir: Path) -> list[Path]:
    prs = Presentation(str(pptx_path))
    dpi = 120
    w_px = int(round(_in(prs.slide_width) * dpi))
    h_px = int(round(_in(prs.slide_height) * dpi))
    fonts = _FontCache()
    slide_pngs: list[Path] = []

    for s_idx, slide in enumerate(prs.slides, start=1):
        bg_col = (255, 255, 255)
        try:
            if slide.background.fill.fore_color and slide.background.fill.fore_color.rgb:
                bg_col = _rgb_tuple(slide.background.fill.fore_color, bg_col)
        except Exception:
            pass

        img = Image.new("RGB", (w_px, h_px), bg_col)
        draw = ImageDraw.Draw(img)

        for shape in slide.shapes:
            x1 = int(round(_in(shape.left) * dpi))
            y1 = int(round(_in(shape.top) * dpi))
            x2 = int(round((_in(shape.left) + _in(shape.width)) * dpi))
            y2 = int(round((_in(shape.top) + _in(shape.height)) * dpi))

            if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                try:
                    from io import BytesIO

                    with Image.open(BytesIO(shape.image.blob)) as pic:
                        pic_rgba = pic.convert("RGBA")
                        resized = pic_rgba.resize((max(1, x2 - x1), max(1, y2 - y1)), Image.Resampling.LANCZOS)
                        img.paste(resized, (x1, y1), resized)
                except Exception:
                    draw.rectangle([x1, y1, x2, y2], outline=(180, 35, 24), width=2)
                continue

            if shape.has_table:
                tbl = shape.table
                col_xs = [x1]
                for col in tbl.columns:
                    col_xs.append(col_xs[-1] + int(round(_in(col.width) * dpi)))
                row_ys = [y1]
                for row in tbl.rows:
                    row_ys.append(row_ys[-1] + int(round(_in(row.height) * dpi)))

                for r_i, row in enumerate(tbl.rows):
                    for c_i, cell in enumerate(row.cells):
                        cx1, cy1, cx2, cy2 = col_xs[c_i], row_ys[r_i], col_xs[c_i + 1], row_ys[r_i + 1]
                        try:
                            if cell.fill.type is not None and cell.fill.fore_color and cell.fill.fore_color.rgb:
                                c_fill = _rgb_tuple(cell.fill.fore_color)
                                draw.rectangle([cx1, cy1, cx2, cy2], fill=c_fill)
                        except Exception:
                            pass

                        for side, pts in (
                            ("lnT", (cx1, cy1, cx2, cy1)),
                            ("lnB", (cx1, cy2, cx2, cy2)),
                            ("lnL", (cx1, cy1, cx1, cy2)),
                            ("lnR", (cx2, cy1, cx2, cy2)),
                        ):
                            bstyle = _cell_border_style(cell, side)
                            if bstyle:
                                bw, bcol = bstyle
                                draw.line(pts, fill=bcol, width=bw)

                        _draw_wrapped_text_frame(draw, cell.text_frame, (cx1, cy1, cx2, cy2), fonts, dpi)
                continue

            # AutoShape / Rectangle / TextBox
            fill_col = None
            try:
                if shape.fill.type is not None and shape.fill.fore_color and shape.fill.fore_color.rgb:
                    fill_col = _rgb_tuple(shape.fill.fore_color)
            except Exception:
                pass

            line_col = None
            line_w = 1
            try:
                if shape.line.fill.type is not None and shape.line.color and shape.line.color.rgb:
                    line_col = _rgb_tuple(shape.line.color)
                    line_w = max(1, int(round((shape.line.width.pt if shape.line.width else 0.75) * dpi / 72.0)))
            except Exception:
                pass

            if fill_col is not None or line_col is not None:
                draw.rectangle([x1, y1, max(x1, x2), max(y1, y2)], fill=fill_col, outline=line_col, width=line_w)

            if shape.has_text_frame and shape.text_frame.text.strip():
                _draw_wrapped_text_frame(draw, shape.text_frame, (x1, y1, x2, y2), fonts, dpi)

        out_png = render_dir / f"slide_{s_idx:02d}.png"
        img.save(out_png)
        slide_pngs.append(out_png)

    return slide_pngs


def _render_with_libreoffice(pptx_path: Path, render_dir: Path) -> list[Path] | None:
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    pdftoppm = shutil.which("pdftoppm")
    if not soffice or not pdftoppm:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        res = subprocess.run(
            [soffice, "--headless", "--convert-to", "pdf", str(pptx_path), "--outdir", str(tmp_dir)],
            capture_output=True,
            text=True,
        )
        pdf_path = tmp_dir / f"{pptx_path.stem}.pdf"
        if res.returncode != 0 or not pdf_path.exists():
            return None
        prefix = render_dir / "slide"
        res2 = subprocess.run(
            [pdftoppm, "-png", "-r", "150", str(pdf_path), str(prefix)],
            capture_output=True,
            text=True,
        )
        if res2.returncode != 0:
            return None
    pngs = sorted(render_dir.glob("slide-*.png"))
    renamed: list[Path] = []
    for idx, p in enumerate(pngs, start=1):
        target = render_dir / f"slide_{idx:02d}.png"
        p.replace(target)
        renamed.append(target)
    return renamed or None


def _build_overview_grid(slide_pngs: list[Path], out_path: Path) -> Path | None:
    if not slide_pngs:
        return None
    cols = 2 if len(slide_pngs) > 1 else 1
    rows = (len(slide_pngs) + cols - 1) // cols
    thumb_w, thumb_h = 800, 450
    pad = 28
    label_h = 26
    canvas_w = cols * thumb_w + (cols + 1) * pad
    canvas_h = rows * (thumb_h + label_h) + (rows + 1) * pad

    grid = Image.new("RGB", (canvas_w, canvas_h), (244, 246, 249))
    draw = ImageDraw.Draw(grid)
    fonts = _FontCache()
    lbl_font = fonts.get(11.0, bold=True, dpi=110)

    for idx, p in enumerate(slide_pngs):
        r = idx // cols
        c = idx % cols
        x = pad + c * (thumb_w + pad)
        y = pad + r * (thumb_h + label_h + pad)
        draw.text((x, y), f"Slide {idx + 1:02d}", font=lbl_font, fill=(5, 28, 44))
        with Image.open(p) as im:
            thumb = im.convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
            grid.paste(thumb, (x, y + label_h))
        draw.rectangle([x - 1, y + label_h - 1, x + thumb_w, y + label_h + thumb_h], outline=(203, 213, 225), width=2)

    grid.save(out_path)
    return out_path


def render_previews(pptx_path: Path, render_dir: Path) -> tuple[str, list[Path], Path | None]:
    render_dir.mkdir(parents=True, exist_ok=True)
    pngs = _render_with_libreoffice(pptx_path, render_dir)
    backend = "libreoffice"
    if not pngs:
        backend = "pillow"
        pngs = _render_with_pillow(pptx_path, render_dir)
    overview = _build_overview_grid(pngs, render_dir / "overview.png")
    return backend, pngs, overview


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit a McKinsey-style .pptx deck and render slide previews.")
    parser.add_argument("pptx", type=Path, help="Path to the .pptx file to audit")
    parser.add_argument("--render-dir", type=Path, default=None, help="Directory to save slide PNGs and overview.png")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero on warnings as well as errors")
    parser.add_argument("--json", action="store_true", help="Output audit report as JSON")
    args = parser.parse_args()

    issues, summary = audit_pptx(args.pptx)
    render_info: dict[str, Any] = {}

    if args.render_dir is not None and args.pptx.exists() and summary.get("slides", 0) > 0:
        backend, pngs, overview = render_previews(args.pptx, args.render_dir)
        render_info = {
            "backend": backend,
            "slides_rendered": [str(p) for p in pngs],
            "overview": str(overview) if overview else None,
        }

    if args.json:
        payload = {
            "summary": summary,
            "issues": [asdict(it) for it in issues],
            "render": render_info,
        }
        print(json.dumps(payload, indent=2))
    else:
        print(f"Audit: {args.pptx}")
        if summary:
            print(
                f"Slides: {summary['slides']} | Graphs: {summary['graph_slides']}/{summary['content_slides']} | "
                f"Max words: {summary['max_slide_words']} | Canvas: {summary['slide_width_in']}\"x{summary['slide_height_in']}\" | "
                f"Fonts: {', '.join(summary['fonts']) or 'none'} | "
                f"Errors: {summary['errors']} | Warnings: {summary['warnings']}"
            )
        for it in issues:
            loc = f"Slide {it.slide:02d}" if it.slide > 0 else "Deck"
            print(f"  [{it.severity}] {loc} ({it.category}): {it.message}")
        if not issues:
            print("  PASS: 0 errors, 0 warnings.")
        if render_info:
            print(f"Previews ({render_info['backend']}): {render_info['overview']}")

    has_err = summary.get("errors", 1) > 0
    has_warn = summary.get("warnings", 0) > 0
    if has_err or (args.strict and has_warn):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
