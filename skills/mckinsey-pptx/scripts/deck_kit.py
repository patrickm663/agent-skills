#!/usr/bin/env python3
"""McKinsey-standard 16:9 PowerPoint deck assembly toolkit.

Provides McKinseyDeck with 10 structured consulting slide archetypes, clean
OOXML table styling, Harvey-ball / status token rendering, aspect-ratio-safe
image placement, and consistent 4-zone canvas geometry (13.333" x 7.5").
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

try:
    from latex_kit import render_latex_image
except ImportError:
    from .latex_kit import render_latex_image

SLIDE_W = 13.333
SLIDE_H = 7.500
MARGIN_X = 0.55
CONTENT_W = SLIDE_W - 2 * MARGIN_X  # 12.233"

HEADER_DIVIDER_Y = 1.24
BODY_TOP_Y = 1.38
BODY_BOTTOM_DEFAULT = 6.82
TAKEAWAY_Y = 6.18
TAKEAWAY_H = 0.58
BODY_BOTTOM_WITH_TAKEAWAY = 6.06
FOOTER_Y = 6.96

PALETTE = {
    "white": RGBColor(0xFF, 0xFF, 0xFF),
    "navy": RGBColor(0x05, 0x1C, 0x2C),
    "blue": RGBColor(0x00, 0x5E, 0xB8),
    "slate": RGBColor(0x4A, 0x77, 0x9D),
    "ice": RGBColor(0x7D, 0xA6, 0xC7),
    "charcoal": RGBColor(0x1F, 0x29, 0x37),
    "muted": RGBColor(0x64, 0x74, 0x8B),
    "border": RGBColor(0xCB, 0xD5, 0xE1),
    "surface": RGBColor(0xF4, 0xF6, 0xF9),
    "surface_dark": RGBColor(0x0E, 0x2A, 0x3F),
    "green": RGBColor(0x1B, 0x7A, 0x43),
    "red": RGBColor(0xB4, 0x23, 0x18),
    "amber": RGBColor(0xB4, 0x53, 0x09),
}

HARVEY_MAP = {
    "[FULL]": ("●", "blue"),
    "[3/4]": ("◕", "blue"),
    "[HALF]": ("◑", "slate"),
    "[1/4]": ("◔", "muted"),
    "[EMPTY]": ("○", "muted"),
}

STATUS_MAP = {
    "[HIGH]": ("High", "green"),
    "[ON TRACK]": ("On Track", "green"),
    "[MED]": ("Medium", "amber"),
    "[MEDIUM]": ("Medium", "amber"),
    "[AT RISK]": ("At Risk", "amber"),
    "[LOW]": ("Low", "red"),
    "[DELAYED]": ("Delayed", "red"),
}


def _hex(color: RGBColor) -> str:
    return f"{color[0]:02X}{color[1]:02X}{color[2]:02X}"


def _disable_shadow(shape: Any) -> None:
    try:
        shape.shadow.inherit = False
    except Exception:
        pass


def _style_rect(
    shape: Any,
    fill: RGBColor | None = None,
    line: RGBColor | None = None,
    line_pt: float = 0.75,
) -> Any:
    _disable_shadow(shape)
    if fill is not None:
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill
    else:
        shape.fill.background()
    if line is not None:
        shape.line.color.rgb = line
        shape.line.width = Pt(line_pt)
    else:
        shape.line.fill.background()
    return shape


def _set_margins(
    tf: Any,
    left: float = 0.04,
    right: float = 0.04,
    top: float = 0.03,
    bottom: float = 0.03,
    anchor: MSO_ANCHOR = MSO_ANCHOR.TOP,
    wrap: bool = True,
) -> None:
    tf.word_wrap = wrap
    tf.vertical_anchor = anchor
    tf.margin_left = Inches(left)
    tf.margin_right = Inches(right)
    tf.margin_top = Inches(top)
    tf.margin_bottom = Inches(bottom)


def _set_cell_border(cell: Any, side: str, width_pt: float | None, color: RGBColor | None) -> None:
    """Set or clear a single border ('lnL', 'lnR', 'lnT', 'lnB') on a table cell."""
    tc_pr = cell._tc.get_or_add_tcPr()
    tag = qn(f"a:{side}")
    for existing in tc_pr.findall(tag):
        tc_pr.remove(existing)

    ln = etree.Element(tag)
    if width_pt is None or color is None:
        etree.SubElement(ln, qn("a:noFill"))
    else:
        ln.set("w", str(int(width_pt * 12700)))
        ln.set("cap", "flat")
        ln.set("cmpd", "sng")
        ln.set("algn", "ctr")
        solid = etree.SubElement(ln, qn("a:solidFill"))
        srgb = etree.SubElement(solid, qn("a:srgbClr"))
        srgb.set("val", _hex(color))
    tc_pr.append(ln)


class McKinseyDeck:
    """Builder for neat, McKinsey-standard 16:9 consulting presentations."""

    def __init__(self, font_family: str = "Arial") -> None:
        self.prs = Presentation()
        self.prs.slide_width = Inches(SLIDE_W)
        self.prs.slide_height = Inches(SLIDE_H)
        self.font_family = font_family
        self._blank_layout = self.prs.slide_layouts[6]

    def _new_slide(self, bg_color: RGBColor | None = None) -> Any:
        slide = self.prs.slides.add_slide(self._blank_layout)
        fill = slide.background.fill
        fill.solid()
        fill.fore_color.rgb = bg_color or PALETTE["white"]
        return slide

    def _add_rect(
        self,
        slide: Any,
        x: float,
        y: float,
        w: float,
        h: float,
        fill: RGBColor | None = None,
        line: RGBColor | None = None,
        line_pt: float = 0.75,
    ) -> Any:
        shape = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)
        )
        return _style_rect(shape, fill=fill, line=line, line_pt=line_pt)

    def _add_textbox(
        self,
        slide: Any,
        x: float,
        y: float,
        w: float,
        h: float,
        text: str = "",
        font_pt: float = 11.0,
        bold: bool = False,
        italic: bool = False,
        color: RGBColor | None = None,
        align: PP_ALIGN = PP_ALIGN.LEFT,
        anchor: MSO_ANCHOR = MSO_ANCHOR.TOP,
        margins: tuple[float, float, float, float] = (0.04, 0.04, 0.02, 0.02),
        line_spacing: float = 1.15,
    ) -> Any:
        tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = tb.text_frame
        _set_margins(tf, *margins, anchor=anchor)
        if text:
            p = tf.paragraphs[0]
            p.alignment = align
            p.line_spacing = line_spacing
            run = p.add_run()
            run.text = text
            run.font.name = self.font_family
            run.font.size = Pt(font_pt)
            run.font.bold = bold
            run.font.italic = italic
            run.font.color.rgb = color or PALETTE["charcoal"]
        return tb

    def _add_bullets(
        self,
        tf: Any,
        items: Sequence[str | tuple[str, str]],
        font_pt: float = 11.0,
        space_after_pt: float = 6.5,
        bullet_prefix: str = "▪  ",
        text_color: RGBColor | None = None,
        lead_color: RGBColor | None = None,
        line_spacing: float = 1.15,
    ) -> None:
        base_col = text_color or PALETTE["charcoal"]
        bold_col = lead_color or PALETTE["navy"]
        first_para = len(tf.paragraphs) == 1 and not tf.paragraphs[0].runs

        for idx, item in enumerate(items):
            p = tf.paragraphs[0] if (idx == 0 and first_para) else tf.add_paragraph()
            p.alignment = PP_ALIGN.LEFT
            p.space_after = Pt(space_after_pt)
            p.line_spacing = line_spacing

            if bullet_prefix:
                r_bul = p.add_run()
                r_bul.text = bullet_prefix
                r_bul.font.name = self.font_family
                r_bul.font.size = Pt(max(font_pt - 1.0, 8.5))
                r_bul.font.bold = True
                r_bul.font.color.rgb = PALETTE["blue"]

            if isinstance(item, tuple) and len(item) == 2:
                lead, body = item
                r1 = p.add_run()
                r1.text = f"{lead.strip()} "
                r1.font.name = self.font_family
                r1.font.size = Pt(font_pt)
                r1.font.bold = True
                r1.font.color.rgb = bold_col

                r2 = p.add_run()
                r2.text = body.strip()
                r2.font.name = self.font_family
                r2.font.size = Pt(font_pt)
                r2.font.color.rgb = base_col
            else:
                r = p.add_run()
                r.text = str(item).strip()
                r.font.name = self.font_family
                r.font.size = Pt(font_pt)
                r.font.color.rgb = base_col

    def _add_image_fit(
        self,
        slide: Any,
        image_path: str | Path,
        x: float,
        y: float,
        max_w: float,
        max_h: float,
        center: bool = True,
    ) -> Any:
        p = Path(image_path)
        if not p.exists():
            raise FileNotFoundError(f"Chart image not found: {p}")
        with Image.open(p) as im:
            px_w, px_h = im.size
        aspect = px_w / max(px_h, 1)
        box_aspect = max_w / max(max_h, 1e-6)
        if aspect >= box_aspect:
            w = max_w
            h = max_w / aspect
        else:
            h = max_h
            w = max_h * aspect
        dx = x + (max_w - w) / 2.0 if center else x
        dy = y + (max_h - h) / 2.0 if center else y
        pic = slide.shapes.add_picture(str(p), Inches(dx), Inches(dy), width=Inches(w), height=Inches(h))
        pic.name = "chart_exhibit"
        return pic

    def add_latex(
        self,
        slide: Any,
        latex: str,
        x: float,
        y: float,
        max_w: float,
        max_h: float,
        font_pt: float = 16.5,
        dpi: int = 400,
        color: RGBColor | str | None = None,
        align: str = "center",
        valign: str = "middle",
    ) -> Any:
        """Render a LaTeX math expression as a transparent 400-DPI PNG on a slide."""
        if isinstance(color, str):
            hex_col = color
        elif color is not None:
            hex_col = f"#{_hex(color)}"
        else:
            hex_col = f"#{_hex(PALETTE['navy'])}"

        png_path, nat_w, nat_h = render_latex_image(
            latex,
            font_pt=font_pt,
            dpi=dpi,
            color=hex_col,
        )
        scale = min(1.0, max_w / max(nat_w, 1e-6), max_h / max(nat_h, 1e-6))
        w = nat_w * scale
        h = nat_h * scale

        align_l = align.lower()
        if align_l == "left":
            dx = x
        elif align_l == "right":
            dx = x + (max_w - w)
        else:
            dx = x + (max_w - w) / 2.0

        valign_l = valign.lower()
        if valign_l == "top":
            dy = y
        elif valign_l == "bottom":
            dy = y + (max_h - h)
        else:
            dy = y + (max_h - h) / 2.0

        pic = slide.shapes.add_picture(str(png_path), Inches(dx), Inches(dy), width=Inches(w), height=Inches(h))
        pic.name = "latex_eq"
        return pic

    def _add_takeaway_bar(self, slide: Any, text: str) -> None:
        self._add_rect(
            slide,
            MARGIN_X,
            TAKEAWAY_Y,
            CONTENT_W,
            TAKEAWAY_H,
            fill=PALETTE["surface"],
            line=PALETTE["border"],
            line_pt=0.5,
        )
        self._add_rect(
            slide,
            MARGIN_X,
            TAKEAWAY_Y,
            0.07,
            TAKEAWAY_H,
            fill=PALETTE["blue"],
            line=None,
        )
        self._add_textbox(
            slide,
            MARGIN_X + 0.16,
            TAKEAWAY_Y + 0.04,
            CONTENT_W - 0.26,
            TAKEAWAY_H - 0.08,
            text=text,
            font_pt=10.5,
            bold=False,
            color=PALETTE["navy"],
            anchor=MSO_ANCHOR.MIDDLE,
            margins=(0.04, 0.04, 0.02, 0.02),
            line_spacing=1.12,
        )

    def _add_chrome(
        self,
        slide: Any,
        action_title: str,
        source: str,
        kicker: str | None = None,
    ) -> int:
        slide_num = len(self.prs.slides)
        if kicker:
            self._add_textbox(
                slide,
                MARGIN_X,
                0.22,
                CONTENT_W,
                0.22,
                text=kicker.upper(),
                font_pt=8.5,
                bold=True,
                color=PALETTE["blue"],
                margins=(0.0, 0.0, 0.0, 0.0),
            )
            title_y = 0.44
            title_h = 0.74
        else:
            title_y = 0.30
            title_h = 0.86

        self._add_textbox(
            slide,
            MARGIN_X,
            title_y,
            CONTENT_W,
            title_h,
            text=action_title,
            font_pt=18.5,
            bold=True,
            color=PALETTE["navy"],
            anchor=MSO_ANCHOR.MIDDLE if not kicker else MSO_ANCHOR.TOP,
            margins=(0.0, 0.0, 0.02, 0.02),
            line_spacing=1.10,
        )
        # Header divider line (implemented as crisp 0.015" rule)
        self._add_rect(
            slide,
            MARGIN_X,
            HEADER_DIVIDER_Y,
            CONTENT_W,
            0.015,
            fill=PALETTE["border"],
            line=None,
        )
        # Footer rule + source + slide number
        self._add_rect(
            slide,
            MARGIN_X,
            FOOTER_Y - 0.06,
            CONTENT_W,
            0.010,
            fill=PALETTE["border"],
            line=None,
        )
        src_txt = source if source.lower().startswith(("source:", "note:")) else f"Source: {source}"
        self._add_textbox(
            slide,
            MARGIN_X,
            FOOTER_Y,
            11.3,
            0.30,
            text=src_txt,
            font_pt=8.0,
            color=PALETTE["muted"],
            margins=(0.0, 0.0, 0.0, 0.0),
        )
        self._add_textbox(
            slide,
            SLIDE_W - MARGIN_X - 0.80,
            FOOTER_Y,
            0.80,
            0.30,
            text=str(slide_num),
            font_pt=8.0,
            bold=True,
            color=PALETTE["muted"],
            align=PP_ALIGN.RIGHT,
            margins=(0.0, 0.0, 0.0, 0.0),
        )
        return slide_num

    def _style_consulting_table(
        self,
        slide: Any,
        x: float,
        y: float,
        w: float,
        h: float,
        headers: Sequence[str],
        rows: Sequence[Sequence[str]],
        col_widths: Sequence[float] | None = None,
        align: Sequence[str] | None = None,
        total_row: bool = False,
        font_pt: float = 10.0,
    ) -> Any:
        n_rows = 1 + len(rows)
        n_cols = len(headers)
        shape = slide.shapes.add_table(n_rows, n_cols, Inches(x), Inches(y), Inches(w), Inches(h))
        table = shape.table

        # Disable PowerPoint default alternating colored banding
        tbl_pr = table._tbl.tblPr
        for attr in ("firstRow", "bandRow", "firstCol", "bandCol", "lastRow"):
            tbl_pr.set(attr, "0")

        if col_widths is not None:
            scale = w / max(sum(col_widths), 1e-6)
            for idx, cw in enumerate(col_widths):
                table.columns[idx].width = Inches(cw * scale)
        else:
            eq = w / max(n_cols, 1)
            for idx in range(n_cols):
                table.columns[idx].width = Inches(eq)

        align_map = {
            "left": PP_ALIGN.LEFT,
            "right": PP_ALIGN.RIGHT,
            "center": PP_ALIGN.CENTER,
        }

        # Infer column alignments from data rows so headers match their columns
        inferred_aligns: list[PP_ALIGN] = []
        for c_idx in range(n_cols):
            if align and c_idx < len(align):
                inferred_aligns.append(align_map.get(align[c_idx].lower(), PP_ALIGN.LEFT))
                continue
            if c_idx == 0:
                inferred_aligns.append(PP_ALIGN.LEFT)
                continue
            col_vals = [str(r[c_idx]).strip() for r in rows if c_idx < len(r) and str(r[c_idx]).strip()]
            if col_vals and all((v.upper() in HARVEY_MAP or v.upper() in STATUS_MAP) for v in col_vals):
                inferred_aligns.append(PP_ALIGN.CENTER)
            else:
                inferred_aligns.append(PP_ALIGN.RIGHT)

        def _cell_align(col_idx: int, _val_text: str = "") -> PP_ALIGN:
            return inferred_aligns[col_idx]

        # Header row
        for c_idx, h_text in enumerate(headers):
            cell = table.cell(0, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = PALETTE["surface"]
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.08)
            cell.margin_top = Inches(0.05)
            cell.margin_bottom = Inches(0.05)
            _set_cell_border(cell, "lnL", None, None)
            _set_cell_border(cell, "lnR", None, None)
            _set_cell_border(cell, "lnT", 1.25, PALETTE["navy"])
            _set_cell_border(cell, "lnB", 1.50, PALETTE["navy"])

            p = cell.text_frame.paragraphs[0]
            p.alignment = _cell_align(c_idx, h_text)
            r = p.add_run()
            r.text = str(h_text)
            r.font.name = self.font_family
            r.font.size = Pt(font_pt)
            r.font.bold = True
            r.font.color.rgb = PALETTE["navy"]

        # Body rows
        for r_idx, row_vals in enumerate(rows):
            is_last = r_idx == len(rows) - 1
            is_tot = total_row and is_last
            for c_idx in range(n_cols):
                raw_val = str(row_vals[c_idx]) if c_idx < len(row_vals) else ""
                key = raw_val.strip().upper()
                cell = table.cell(r_idx + 1, c_idx)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                cell.margin_left = Inches(0.08)
                cell.margin_right = Inches(0.08)
                cell.margin_top = Inches(0.04)
                cell.margin_bottom = Inches(0.04)

                cell.fill.solid()
                cell.fill.fore_color.rgb = PALETTE["surface"] if is_tot else PALETTE["white"]

                _set_cell_border(cell, "lnL", None, None)
                _set_cell_border(cell, "lnR", None, None)
                _set_cell_border(cell, "lnT", 1.0 if is_tot else None, PALETTE["navy"] if is_tot else None)
                if is_tot:
                    _set_cell_border(cell, "lnB", 1.50, PALETTE["navy"])
                elif is_last:
                    _set_cell_border(cell, "lnB", 1.00, PALETTE["navy"])
                else:
                    _set_cell_border(cell, "lnB", 0.50, PALETTE["border"])

                p = cell.text_frame.paragraphs[0]
                p.alignment = _cell_align(c_idx, raw_val)
                r = p.add_run()
                r.font.name = self.font_family

                if key in HARVEY_MAP:
                    sym, col_key = HARVEY_MAP[key]
                    r.text = sym
                    r.font.size = Pt(font_pt + 4.0)
                    r.font.bold = False
                    r.font.color.rgb = PALETTE[col_key]
                elif key in STATUS_MAP:
                    lbl, col_key = STATUS_MAP[key]
                    r.text = lbl
                    r.font.size = Pt(font_pt)
                    r.font.bold = True
                    r.font.color.rgb = PALETTE[col_key]
                else:
                    r.text = raw_val
                    r.font.size = Pt(font_pt)
                    r.font.bold = is_tot or (c_idx == 0)
                    r.font.color.rgb = PALETTE["navy"] if is_tot else PALETTE["charcoal"]

        return shape

    # ------------------------------------------------------------------
    # 10 Slide Archetypes
    # ------------------------------------------------------------------

    def add_cover(
        self,
        title: str,
        subtitle: str,
        metadata_lines: Sequence[str],
        tag: str | None = None,
    ) -> Any:
        """1. Deep-Navy executive cover slide."""
        slide = self._new_slide(PALETTE["navy"])
        # Left vertical blue accent bar
        self._add_rect(slide, 0.0, 0.0, 0.16, SLIDE_H, fill=PALETTE["blue"])
        # Subtle horizontal accent line
        self._add_rect(slide, 0.85, 1.55, 1.20, 0.05, fill=PALETTE["blue"])

        if tag:
            self._add_textbox(
                slide,
                0.85,
                1.10,
                10.5,
                0.35,
                text=tag.upper(),
                font_pt=10.5,
                bold=True,
                color=PALETTE["ice"],
                margins=(0.0, 0.0, 0.0, 0.0),
            )

        self._add_textbox(
            slide,
            0.85,
            1.85,
            11.4,
            1.95,
            text=title,
            font_pt=34.0,
            bold=True,
            color=PALETTE["white"],
            margins=(0.0, 0.0, 0.0, 0.0),
            line_spacing=1.12,
        )
        self._add_textbox(
            slide,
            0.85,
            3.95,
            10.8,
            1.15,
            text=subtitle,
            font_pt=16.5,
            color=PALETTE["ice"],
            margins=(0.0, 0.0, 0.0, 0.0),
            line_spacing=1.22,
        )

        # Bottom metadata separator + lines
        self._add_rect(slide, 0.85, 5.75, 11.4, 0.015, fill=PALETTE["slate"])
        meta_tb = self._add_textbox(
            slide,
            0.85,
            5.92,
            11.4,
            1.05,
            text="",
            margins=(0.0, 0.0, 0.0, 0.0),
        )
        tf = meta_tb.text_frame
        for idx, line in enumerate(metadata_lines):
            p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
            p.space_after = Pt(4)
            r = p.add_run()
            r.text = line
            r.font.name = self.font_family
            r.font.size = Pt(11.0)
            r.font.color.rgb = PALETTE["border"]
        return slide

    def add_section_divider(
        self,
        number: str,
        title: str,
        subtitle: str | None = None,
    ) -> Any:
        """2. Clean section divider slide."""
        slide = self._new_slide(PALETTE["navy"])
        self._add_rect(slide, 0.0, 0.0, 0.16, SLIDE_H, fill=PALETTE["blue"])
        self._add_textbox(
            slide,
            0.95,
            1.95,
            3.0,
            1.10,
            text=str(number),
            font_pt=54.0,
            bold=True,
            color=PALETTE["blue"],
            margins=(0.0, 0.0, 0.0, 0.0),
        )
        self._add_rect(slide, 0.95, 3.12, 11.3, 0.02, fill=PALETTE["slate"])
        self._add_textbox(
            slide,
            0.95,
            3.35,
            11.3,
            1.30,
            text=title,
            font_pt=28.0,
            bold=True,
            color=PALETTE["white"],
            margins=(0.0, 0.0, 0.0, 0.0),
            line_spacing=1.15,
        )
        if subtitle:
            self._add_textbox(
                slide,
                0.95,
                4.70,
                10.5,
                0.95,
                text=subtitle,
                font_pt=14.5,
                color=PALETTE["ice"],
                margins=(0.0, 0.0, 0.0, 0.0),
                line_spacing=1.20,
            )
        return slide

    def add_executive_summary(
        self,
        action_title: str,
        governing_message: str,
        pillars: Sequence[Mapping[str, Any]],
        source: str,
        kicker: str | None = "Executive Summary",
        takeaway: str | None = None,
        banner_label: str = "DECISION & RECOMMENDATION",
    ) -> Any:
        """3. Pyramid Principle Executive Summary: governing decision + 2-4 MECE pillars."""
        slide = self._new_slide()
        self._add_chrome(slide, action_title, source, kicker=kicker)

        # Governing decision banner
        banner_y = BODY_TOP_Y
        banner_h = 1.04
        self._add_rect(slide, MARGIN_X, banner_y, CONTENT_W, banner_h, fill=PALETTE["surface"], line=PALETTE["border"], line_pt=0.5)
        self._add_rect(slide, MARGIN_X, banner_y, 0.08, banner_h, fill=PALETTE["navy"])
        self._add_textbox(
            slide,
            MARGIN_X + 0.18,
            banner_y + 0.06,
            3.60,
            0.24,
            text=banner_label.upper(),
            font_pt=8.5,
            bold=True,
            color=PALETTE["blue"],
            margins=(0.0, 0.0, 0.0, 0.0),
        )
        self._add_textbox(
            slide,
            MARGIN_X + 0.18,
            banner_y + 0.30,
            CONTENT_W - 0.30,
            banner_h - 0.36,
            text=governing_message,
            font_pt=12.0,
            bold=True,
            color=PALETTE["navy"],
            margins=(0.0, 0.0, 0.0, 0.0),
            line_spacing=1.15,
        )

        # MECE Pillars
        n = len(pillars)
        if not 2 <= n <= 4:
            raise ValueError("Executive summary expects 2 to 4 MECE pillars")
        gap = 0.24
        col_w = (CONTENT_W - gap * (n - 1)) / n
        col_top = banner_y + banner_h + 0.24
        bottom_limit = BODY_BOTTOM_WITH_TAKEAWAY if takeaway else BODY_BOTTOM_DEFAULT
        col_h = bottom_limit - col_top

        for idx, pil in enumerate(pillars):
            cx = MARGIN_X + idx * (col_w + gap)
            # Top navy bar + card outline
            self._add_rect(slide, cx, col_top, col_w, col_h, fill=PALETTE["white"], line=PALETTE["border"], line_pt=0.6)
            self._add_rect(slide, cx, col_top, col_w, 0.06, fill=PALETTE["blue"] if idx == 0 else PALETTE["navy"])

            self._add_textbox(
                slide,
                cx + 0.14,
                col_top + 0.14,
                col_w - 0.28,
                0.24,
                text=f"PILLAR {idx + 1}",
                font_pt=8.5,
                bold=True,
                color=PALETTE["blue"],
                margins=(0.0, 0.0, 0.0, 0.0),
            )
            self._add_textbox(
                slide,
                cx + 0.14,
                col_top + 0.38,
                col_w - 0.28,
                0.56,
                text=str(pil["title"]),
                font_pt=12.5,
                bold=True,
                color=PALETTE["navy"],
                margins=(0.0, 0.0, 0.0, 0.0),
                line_spacing=1.12,
            )

            bullet_top = col_top + 0.98
            if pil.get("metric"):
                self._add_textbox(
                    slide,
                    cx + 0.14,
                    col_top + 0.94,
                    col_w - 0.28,
                    0.44,
                    text=str(pil["metric"]),
                    font_pt=20.0,
                    bold=True,
                    color=PALETTE["blue"],
                    margins=(0.0, 0.0, 0.0, 0.0),
                )
                self._add_rect(slide, cx + 0.14, col_top + 1.40, col_w - 0.28, 0.01, fill=PALETTE["border"])
                bullet_top = col_top + 1.50
            else:
                self._add_rect(slide, cx + 0.14, col_top + 0.95, col_w - 0.28, 0.01, fill=PALETTE["border"])
                bullet_top = col_top + 1.05

            tb = self._add_textbox(
                slide,
                cx + 0.14,
                bullet_top,
                col_w - 0.28,
                col_h - (bullet_top - col_top) - 0.10,
                margins=(0.0, 0.0, 0.02, 0.02),
            )
            self._add_bullets(tb.text_frame, pil.get("bullets", []), font_pt=10.5, space_after_pt=6.0)

        if takeaway:
            self._add_takeaway_bar(slide, takeaway)
        return slide

    def add_chart_insights(
        self,
        action_title: str,
        chart_path: str | Path,
        chart_title: str,
        chart_subtitle: str,
        insights_title: str,
        insights: Sequence[str | tuple[str, str]],
        source: str,
        kicker: str | None = None,
        takeaway: str | None = None,
        chart_side: str = "left",
        latex_formula: str | None = None,
    ) -> Any:
        """4. 65% Chart exhibit + 32% structured insight synthesis panel (optional LaTeX card)."""
        slide = self._new_slide()
        self._add_chrome(slide, action_title, source, kicker=kicker)

        bottom_limit = BODY_BOTTOM_WITH_TAKEAWAY if takeaway else BODY_BOTTOM_DEFAULT
        body_h = bottom_limit - BODY_TOP_Y

        chart_w = 7.90
        panel_w = 3.92
        if chart_side.lower() == "right":
            panel_x = MARGIN_X
            div_x = panel_x + panel_w + 0.20
            chart_x = div_x + 0.21
        else:
            chart_x = MARGIN_X
            div_x = chart_x + chart_w + 0.20
            panel_x = div_x + 0.21

        # Chart header + image
        self._add_textbox(
            slide,
            chart_x,
            BODY_TOP_Y,
            chart_w,
            0.30,
            text=chart_title,
            font_pt=12.5,
            bold=True,
            color=PALETTE["navy"],
            margins=(0.0, 0.0, 0.0, 0.0),
        )
        self._add_textbox(
            slide,
            chart_x,
            BODY_TOP_Y + 0.30,
            chart_w,
            0.24,
            text=chart_subtitle,
            font_pt=9.5,
            italic=True,
            color=PALETTE["muted"],
            margins=(0.0, 0.0, 0.0, 0.0),
        )
        self._add_image_fit(
            slide,
            chart_path,
            chart_x,
            BODY_TOP_Y + 0.60,
            chart_w,
            body_h - 0.64,
        )

        # Thin vertical divider
        self._add_rect(slide, div_x, BODY_TOP_Y + 0.05, 0.012, body_h - 0.10, fill=PALETTE["border"])

        # Insight panel
        self._add_rect(slide, panel_x, BODY_TOP_Y, panel_w, 0.05, fill=PALETTE["blue"])
        self._add_textbox(
            slide,
            panel_x,
            BODY_TOP_Y + 0.14,
            panel_w,
            0.34,
            text=insights_title,
            font_pt=12.5,
            bold=True,
            color=PALETTE["navy"],
            margins=(0.0, 0.0, 0.0, 0.0),
        )
        if latex_formula:
            eq_y = BODY_TOP_Y + 0.54
            eq_h = 0.78
            self._add_rect(
                slide,
                panel_x,
                eq_y,
                panel_w,
                eq_h,
                fill=PALETTE["surface"],
                line=PALETTE["border"],
                line_pt=0.5,
            )
            self._add_rect(slide, panel_x, eq_y, 0.06, eq_h, fill=PALETTE["blue"])
            self.add_latex(
                slide,
                latex_formula,
                panel_x + 0.12,
                eq_y + 0.06,
                panel_w - 0.18,
                eq_h - 0.12,
                font_pt=14.5,
                color=PALETTE["navy"],
                align="center",
                valign="middle",
            )
            bullets_top = BODY_TOP_Y + 1.42
            bullets_h = body_h - 1.46
        else:
            bullets_top = BODY_TOP_Y + 0.56
            bullets_h = body_h - 0.60

        tb = self._add_textbox(
            slide,
            panel_x,
            bullets_top,
            panel_w,
            bullets_h,
            margins=(0.0, 0.0, 0.02, 0.02),
        )
        self._add_bullets(tb.text_frame, insights, font_pt=11.0, space_after_pt=8.0)

        if takeaway:
            self._add_takeaway_bar(slide, takeaway)
        return slide

    def add_two_charts(
        self,
        action_title: str,
        left_chart: Mapping[str, Any],
        right_chart: Mapping[str, Any],
        source: str,
        kicker: str | None = None,
        takeaway: str | None = None,
    ) -> Any:
        """5. Balanced two-exhibit comparative slide."""
        slide = self._new_slide()
        self._add_chrome(slide, action_title, source, kicker=kicker)

        bottom_limit = BODY_BOTTOM_WITH_TAKEAWAY if takeaway else BODY_BOTTOM_DEFAULT
        body_h = bottom_limit - BODY_TOP_Y
        col_w = 5.90
        gap = CONTENT_W - 2 * col_w

        for idx, cfg in enumerate((left_chart, right_chart)):
            cx = MARGIN_X + idx * (col_w + gap)
            self._add_rect(slide, cx, BODY_TOP_Y, col_w, 0.04, fill=PALETTE["navy"] if idx == 0 else PALETTE["blue"])
            self._add_textbox(
                slide,
                cx,
                BODY_TOP_Y + 0.10,
                col_w,
                0.30,
                text=str(cfg["title"]),
                font_pt=12.0,
                bold=True,
                color=PALETTE["navy"],
                margins=(0.0, 0.0, 0.0, 0.0),
            )
            if cfg.get("subtitle"):
                self._add_textbox(
                    slide,
                    cx,
                    BODY_TOP_Y + 0.40,
                    col_w,
                    0.24,
                    text=str(cfg["subtitle"]),
                    font_pt=9.2,
                    italic=True,
                    color=PALETTE["muted"],
                    margins=(0.0, 0.0, 0.0, 0.0),
                )
                img_top = BODY_TOP_Y + 0.68
            else:
                img_top = BODY_TOP_Y + 0.46

            cap_h = 0.42 if cfg.get("caption") else 0.0
            img_h = bottom_limit - img_top - cap_h - 0.08
            self._add_image_fit(slide, cfg["path"], cx, img_top, col_w, img_h)

            if cfg.get("caption"):
                self._add_textbox(
                    slide,
                    cx,
                    bottom_limit - cap_h,
                    col_w,
                    cap_h,
                    text=str(cfg["caption"]),
                    font_pt=9.5,
                    color=PALETTE["charcoal"],
                    margins=(0.02, 0.02, 0.02, 0.02),
                )

        # Center subtle separator
        self._add_rect(slide, MARGIN_X + col_w + gap / 2.0 - 0.006, BODY_TOP_Y + 0.10, 0.012, body_h - 0.16, fill=PALETTE["border"])

        if takeaway:
            self._add_takeaway_bar(slide, takeaway)
        return slide

    def add_kpi_table(
        self,
        action_title: str,
        kpis: Sequence[Mapping[str, str]],
        table_title: str,
        headers: Sequence[str],
        rows: Sequence[Sequence[str]],
        source: str,
        kicker: str | None = None,
        col_widths: Sequence[float] | None = None,
        align: Sequence[str] | None = None,
        total_row: bool = False,
        takeaway: str | None = None,
    ) -> Any:
        """6. Top KPI callout strip + clean horizontal-rule consulting table."""
        slide = self._new_slide()
        self._add_chrome(slide, action_title, source, kicker=kicker)

        n = len(kpis)
        if not 2 <= n <= 4:
            raise ValueError("kpis expects 2 to 4 items")
        gap = 0.22
        card_w = (CONTENT_W - gap * (n - 1)) / n
        card_h = 1.12

        for idx, kpi in enumerate(kpis):
            kx = MARGIN_X + idx * (card_w + gap)
            self._add_rect(slide, kx, BODY_TOP_Y, card_w, card_h, fill=PALETTE["surface"], line=PALETTE["border"], line_pt=0.5)
            self._add_rect(slide, kx, BODY_TOP_Y, card_w, 0.05, fill=PALETTE["blue"] if idx == 0 else PALETTE["navy"])
            self._add_textbox(
                slide,
                kx + 0.14,
                BODY_TOP_Y + 0.12,
                card_w - 0.28,
                0.24,
                text=str(kpi["label"]).upper(),
                font_pt=8.5,
                bold=True,
                color=PALETTE["muted"],
                margins=(0.0, 0.0, 0.0, 0.0),
            )
            self._add_textbox(
                slide,
                kx + 0.14,
                BODY_TOP_Y + 0.36,
                card_w - 0.28,
                0.44,
                text=str(kpi["value"]),
                font_pt=24.0,
                bold=True,
                color=PALETTE["navy"],
                margins=(0.0, 0.0, 0.0, 0.0),
            )
            if kpi.get("delta"):
                d_txt = str(kpi["delta"])
                d_col = PALETTE["green"] if d_txt.strip().startswith("+") else (
                    PALETTE["red"] if d_txt.strip().startswith("-") else PALETTE["blue"]
                )
                self._add_textbox(
                    slide,
                    kx + 0.14,
                    BODY_TOP_Y + 0.82,
                    card_w - 0.28,
                    0.24,
                    text=d_txt,
                    font_pt=9.2,
                    bold=True,
                    color=d_col,
                    margins=(0.0, 0.0, 0.0, 0.0),
                )

        tbl_title_y = BODY_TOP_Y + card_h + 0.22
        self._add_textbox(
            slide,
            MARGIN_X,
            tbl_title_y,
            CONTENT_W,
            0.28,
            text=table_title,
            font_pt=12.0,
            bold=True,
            color=PALETTE["navy"],
            margins=(0.0, 0.0, 0.0, 0.0),
        )
        bottom_limit = BODY_BOTTOM_WITH_TAKEAWAY if takeaway else BODY_BOTTOM_DEFAULT
        tbl_y = tbl_title_y + 0.34
        max_tbl_h = bottom_limit - tbl_y
        est_h = min(max_tbl_h, max(1.6, 0.44 + len(rows) * 0.42))
        self._style_consulting_table(
            slide,
            MARGIN_X,
            tbl_y,
            CONTENT_W,
            est_h,
            headers,
            rows,
            col_widths=col_widths,
            align=align,
            total_row=total_row,
            font_pt=10.0,
        )

        if takeaway:
            self._add_takeaway_bar(slide, takeaway)
        return slide

    def add_columns(
        self,
        action_title: str,
        columns: Sequence[Mapping[str, Any]],
        source: str,
        kicker: str | None = None,
        takeaway: str | None = None,
    ) -> Any:
        """7. Structured 2, 3, or 4 column analytical framework."""
        slide = self._new_slide()
        self._add_chrome(slide, action_title, source, kicker=kicker)

        n = len(columns)
        if not 2 <= n <= 4:
            raise ValueError("columns expects 2 to 4 items")
        gap = 0.24
        col_w = (CONTENT_W - gap * (n - 1)) / n
        bottom_limit = BODY_BOTTOM_WITH_TAKEAWAY if takeaway else BODY_BOTTOM_DEFAULT
        col_h = bottom_limit - BODY_TOP_Y

        for idx, col in enumerate(columns):
            cx = MARGIN_X + idx * (col_w + gap)
            accent = PALETTE["blue"] if col.get("accent") else PALETTE["navy"]
            self._add_rect(slide, cx, BODY_TOP_Y, col_w, col_h, fill=PALETTE["white"], line=PALETTE["border"], line_pt=0.6)
            self._add_rect(slide, cx, BODY_TOP_Y, col_w, 0.07, fill=accent)

            self._add_textbox(
                slide,
                cx + 0.16,
                BODY_TOP_Y + 0.16,
                col_w - 0.32,
                0.42,
                text=str(col["title"]),
                font_pt=13.0,
                bold=True,
                color=PALETTE["navy"],
                margins=(0.0, 0.0, 0.0, 0.0),
                line_spacing=1.12,
            )
            cursor_y = BODY_TOP_Y + 0.60
            if col.get("subtitle"):
                self._add_textbox(
                    slide,
                    cx + 0.16,
                    cursor_y,
                    col_w - 0.32,
                    0.28,
                    text=str(col["subtitle"]),
                    font_pt=9.5,
                    italic=True,
                    color=PALETTE["muted"],
                    margins=(0.0, 0.0, 0.0, 0.0),
                )
                cursor_y += 0.30
            if col.get("metric"):
                self._add_textbox(
                    slide,
                    cx + 0.16,
                    cursor_y,
                    col_w - 0.32,
                    0.42,
                    text=str(col["metric"]),
                    font_pt=19.0,
                    bold=True,
                    color=PALETTE["blue"],
                    margins=(0.0, 0.0, 0.0, 0.0),
                )
                cursor_y += 0.46

            self._add_rect(slide, cx + 0.16, cursor_y, col_w - 0.32, 0.012, fill=PALETTE["border"])
            cursor_y += 0.12

            tb = self._add_textbox(
                slide,
                cx + 0.16,
                cursor_y,
                col_w - 0.32,
                (BODY_TOP_Y + col_h) - cursor_y - 0.12,
                margins=(0.0, 0.0, 0.02, 0.02),
            )
            self._add_bullets(tb.text_frame, col.get("bullets", []), font_pt=10.5, space_after_pt=7.0)

        if takeaway:
            self._add_takeaway_bar(slide, takeaway)
        return slide

    def add_matrix(
        self,
        action_title: str,
        headers: Sequence[str],
        rows: Sequence[Sequence[str]],
        source: str,
        kicker: str | None = None,
        col_widths: Sequence[float] | None = None,
        align: Sequence[str] | None = None,
        legend: str | None = "Rating scale:  ● Full / Strong    ◕ High    ◑ Partial    ◔ Limited    ○ Low / None",
        takeaway: str | None = None,
    ) -> Any:
        """8. Decision matrix / scorecard with Harvey balls and semantic status labels."""
        slide = self._new_slide()
        self._add_chrome(slide, action_title, source, kicker=kicker)

        bottom_limit = BODY_BOTTOM_WITH_TAKEAWAY if takeaway else BODY_BOTTOM_DEFAULT
        legend_h = 0.28 if legend else 0.0
        max_tbl_h = bottom_limit - BODY_TOP_Y - legend_h - 0.10
        est_h = min(max_tbl_h, max(2.4, 0.56 + len(rows) * 0.62))

        self._style_consulting_table(
            slide,
            MARGIN_X,
            BODY_TOP_Y,
            CONTENT_W,
            est_h,
            headers,
            rows,
            col_widths=col_widths,
            align=align,
            total_row=False,
            font_pt=10.5,
        )

        if legend:
            self._add_textbox(
                slide,
                MARGIN_X,
                BODY_TOP_Y + est_h + 0.10,
                CONTENT_W,
                0.26,
                text=legend,
                font_pt=9.0,
                color=PALETTE["muted"],
                margins=(0.0, 0.0, 0.0, 0.0),
            )

        if takeaway:
            self._add_takeaway_bar(slide, takeaway)
        return slide

    def add_roadmap(
        self,
        action_title: str,
        phases: Sequence[Mapping[str, str]],
        workstreams: Sequence[Mapping[str, Any]],
        source: str,
        kicker: str | None = None,
        takeaway: str | None = None,
    ) -> Any:
        """9. Phased implementation roadmap (Gantt milestone view)."""
        slide = self._new_slide()
        self._add_chrome(slide, action_title, source, kicker=kicker)

        bottom_limit = BODY_BOTTOM_WITH_TAKEAWAY if takeaway else BODY_BOTTOM_DEFAULT
        n_phases = len(phases)
        if not 2 <= n_phases <= 5:
            raise ValueError("phases expects 2 to 5 items")
        n_ws = len(workstreams)
        if not 1 <= n_ws <= 6:
            raise ValueError("workstreams expects 1 to 6 items")

        ws_col_w = 2.65
        owner_col_w = 1.65
        timeline_w = CONTENT_W - ws_col_w - owner_col_w
        phase_w = timeline_w / n_phases
        timeline_x = MARGIN_X + ws_col_w
        owner_x = timeline_x + timeline_w

        header_h = 0.62
        row_area_top = BODY_TOP_Y + header_h + 0.06
        row_h = min(0.96, (bottom_limit - row_area_top) / n_ws)

        # Header boxes
        self._add_rect(slide, MARGIN_X, BODY_TOP_Y, ws_col_w - 0.06, header_h, fill=PALETTE["navy"])
        self._add_textbox(
            slide,
            MARGIN_X + 0.12,
            BODY_TOP_Y,
            ws_col_w - 0.24,
            header_h,
            text="WORKSTREAM",
            font_pt=9.5,
            bold=True,
            color=PALETTE["white"],
            anchor=MSO_ANCHOR.MIDDLE,
            margins=(0.0, 0.0, 0.0, 0.0),
        )

        for p_idx, ph in enumerate(phases):
            px = timeline_x + p_idx * phase_w
            self._add_rect(
                slide,
                px,
                BODY_TOP_Y,
                phase_w - 0.04,
                header_h,
                fill=PALETTE["blue"] if p_idx == 0 else PALETTE["surface"],
                line=PALETTE["border"],
                line_pt=0.5,
            )
            txt_col = PALETTE["white"] if p_idx == 0 else PALETTE["navy"]
            sub_col = PALETTE["ice"] if p_idx == 0 else PALETTE["muted"]
            self._add_textbox(
                slide,
                px + 0.08,
                BODY_TOP_Y + 0.06,
                phase_w - 0.20,
                0.26,
                text=str(ph["name"]),
                font_pt=10.5,
                bold=True,
                color=txt_col,
                align=PP_ALIGN.CENTER,
                margins=(0.0, 0.0, 0.0, 0.0),
            )
            if ph.get("dates"):
                self._add_textbox(
                    slide,
                    px + 0.08,
                    BODY_TOP_Y + 0.32,
                    phase_w - 0.20,
                    0.22,
                    text=str(ph["dates"]),
                    font_pt=8.8,
                    color=sub_col,
                    align=PP_ALIGN.CENTER,
                    margins=(0.0, 0.0, 0.0, 0.0),
                )

        self._add_rect(slide, owner_x + 0.04, BODY_TOP_Y, owner_col_w - 0.04, header_h, fill=PALETTE["navy"])
        self._add_textbox(
            slide,
            owner_x + 0.10,
            BODY_TOP_Y,
            owner_col_w - 0.16,
            header_h,
            text="OWNER / KPI",
            font_pt=9.5,
            bold=True,
            color=PALETTE["white"],
            align=PP_ALIGN.CENTER,
            anchor=MSO_ANCHOR.MIDDLE,
            margins=(0.0, 0.0, 0.0, 0.0),
        )

        # Workstream lanes
        for w_idx, ws in enumerate(workstreams):
            ry = row_area_top + w_idx * row_h
            lane_fill = PALETTE["surface"] if w_idx % 2 == 1 else PALETTE["white"]
            self._add_rect(slide, MARGIN_X, ry, CONTENT_W, row_h - 0.06, fill=lane_fill, line=PALETTE["border"], line_pt=0.5)

            # Vertical phase gridlines
            for p_idx in range(1, n_phases):
                gx = timeline_x + p_idx * phase_w
                self._add_rect(slide, gx, ry, 0.01, row_h - 0.06, fill=PALETTE["border"])

            self._add_textbox(
                slide,
                MARGIN_X + 0.12,
                ry + 0.06,
                ws_col_w - 0.24,
                row_h - 0.18,
                text=str(ws["name"]),
                font_pt=10.5,
                bold=True,
                color=PALETTE["navy"],
                anchor=MSO_ANCHOR.MIDDLE,
                margins=(0.0, 0.0, 0.0, 0.0),
                line_spacing=1.12,
            )

            bars = ws.get("bars", [])
            bar_h = min(0.46, (row_h - 0.24) / max(len(bars), 1))
            bar_gap = 0.05
            total_bars_h = len(bars) * bar_h + max(len(bars) - 1, 0) * bar_gap
            start_bar_y = ry + (row_h - 0.06 - total_bars_h) / 2.0

            for b_idx, bar in enumerate(bars):
                s_idx = int(bar["start"])
                e_idx = int(bar["end"])
                bx = timeline_x + s_idx * phase_w + 0.08
                bw = (e_idx - s_idx + 1) * phase_w - 0.18
                by = start_bar_y + b_idx * (bar_h + bar_gap)
                col_key = str(bar.get("color", "blue" if b_idx == 0 else "navy")).lower()
                b_fill = PALETTE.get(col_key, PALETTE["blue"])
                self._add_rect(slide, bx, by, bw, bar_h, fill=b_fill)
                self._add_textbox(
                    slide,
                    bx + 0.08,
                    by,
                    bw - 0.16,
                    bar_h,
                    text=str(bar["label"]),
                    font_pt=9.2,
                    bold=True,
                    color=PALETTE["white"],
                    anchor=MSO_ANCHOR.MIDDLE,
                    margins=(0.0, 0.0, 0.0, 0.0),
                )

            self._add_rect(slide, owner_x, ry, 0.012, row_h - 0.06, fill=PALETTE["border"])
            self._add_textbox(
                slide,
                owner_x + 0.08,
                ry + 0.06,
                owner_col_w - 0.14,
                row_h - 0.18,
                text=str(ws.get("owner", "")),
                font_pt=9.5,
                color=PALETTE["charcoal"],
                align=PP_ALIGN.CENTER,
                anchor=MSO_ANCHOR.MIDDLE,
                margins=(0.0, 0.0, 0.0, 0.0),
                line_spacing=1.12,
            )

        if takeaway:
            self._add_takeaway_bar(slide, takeaway)
        return slide

    def add_issue_tree(
        self,
        action_title: str,
        root: str,
        branches: Sequence[Mapping[str, Any]],
        source: str,
        kicker: str | None = None,
        takeaway: str | None = None,
    ) -> Any:
        """10. Left-to-right MECE issue / value-driver decomposition tree."""
        slide = self._new_slide()
        self._add_chrome(slide, action_title, source, kicker=kicker)

        bottom_limit = BODY_BOTTOM_WITH_TAKEAWAY if takeaway else BODY_BOTTOM_DEFAULT
        body_h = bottom_limit - BODY_TOP_Y
        n_b = len(branches)
        if not 2 <= n_b <= 4:
            raise ValueError("branches expects 2 to 4 items")

        root_w = 2.55
        lvl1_w = 3.25
        lvl2_w = 5.45
        conn1_w = 0.48
        conn2_w = 0.48

        root_x = MARGIN_X
        lvl1_x = root_x + root_w + conn1_w
        lvl2_x = lvl1_x + lvl1_w + conn2_w

        # Root box
        root_h = 1.35
        root_y = BODY_TOP_Y + (body_h - root_h) / 2.0
        self._add_rect(slide, root_x, root_y, root_w, root_h, fill=PALETTE["navy"])
        self._add_textbox(
            slide,
            root_x + 0.14,
            root_y + 0.10,
            root_w - 0.28,
            root_h - 0.20,
            text=root,
            font_pt=12.5,
            bold=True,
            color=PALETTE["white"],
            align=PP_ALIGN.CENTER,
            anchor=MSO_ANCHOR.MIDDLE,
            margins=(0.02, 0.02, 0.02, 0.02),
            line_spacing=1.15,
        )

        # Horizontal trunk from root
        trunk_x = root_x + root_w + conn1_w / 2.0
        root_mid_y = root_y + root_h / 2.0
        self._add_rect(slide, root_x + root_w, root_mid_y - 0.01, conn1_w / 2.0, 0.02, fill=PALETTE["slate"])

        branch_gap = 0.18
        branch_h = (body_h - branch_gap * (n_b - 1)) / n_b
        branch_centers: list[float] = []

        for b_idx, br in enumerate(branches):
            by = BODY_TOP_Y + b_idx * (branch_h + branch_gap)
            b_mid = by + branch_h / 2.0
            branch_centers.append(b_mid)

            # Connector into level-1 branch
            self._add_rect(slide, trunk_x, b_mid - 0.01, conn1_w / 2.0, 0.02, fill=PALETTE["slate"])

            # Level-1 box
            l1_h = min(branch_h - 0.08, 1.05)
            l1_y = b_mid - l1_h / 2.0
            self._add_rect(slide, lvl1_x, l1_y, lvl1_w, l1_h, fill=PALETTE["surface"], line=PALETTE["blue"], line_pt=1.0)
            self._add_rect(slide, lvl1_x, l1_y, 0.07, l1_h, fill=PALETTE["blue"])
            self._add_textbox(
                slide,
                lvl1_x + 0.15,
                l1_y + 0.04,
                lvl1_w - 0.24,
                l1_h - 0.08,
                text=str(br["label"]),
                font_pt=11.0,
                bold=True,
                color=PALETTE["navy"],
                anchor=MSO_ANCHOR.MIDDLE,
                margins=(0.0, 0.0, 0.0, 0.0),
                line_spacing=1.12,
            )

            # Level-2 leaves
            subs = br.get("sub_items", [])
            n_s = max(len(subs), 1)
            sub_gap = 0.08
            sub_h = (branch_h - sub_gap * (n_s - 1)) / n_s
            spine2_x = lvl1_x + lvl1_w + conn2_w / 2.0
            self._add_rect(slide, lvl1_x + lvl1_w, b_mid - 0.01, conn2_w / 2.0, 0.02, fill=PALETTE["border"])

            sub_centers = []
            for s_idx, sub_txt in enumerate(subs):
                sy = by + s_idx * (sub_h + sub_gap)
                s_mid = sy + sub_h / 2.0
                sub_centers.append(s_mid)
                self._add_rect(slide, spine2_x, s_mid - 0.01, conn2_w / 2.0, 0.02, fill=PALETTE["border"])
                self._add_rect(slide, lvl2_x, sy, lvl2_w, sub_h, fill=PALETTE["white"], line=PALETTE["border"], line_pt=0.6)
                self._add_textbox(
                    slide,
                    lvl2_x + 0.12,
                    sy + 0.02,
                    lvl2_w - 0.22,
                    sub_h - 0.04,
                    text=str(sub_txt),
                    font_pt=9.8,
                    color=PALETTE["charcoal"],
                    anchor=MSO_ANCHOR.MIDDLE,
                    margins=(0.0, 0.0, 0.0, 0.0),
                    line_spacing=1.10,
                )

            if len(sub_centers) >= 2:
                self._add_rect(
                    slide,
                    spine2_x - 0.01,
                    min(sub_centers),
                    0.02,
                    max(sub_centers) - min(sub_centers),
                    fill=PALETTE["border"],
                )

        # Vertical spine from root trunk
        y_top = min(root_mid_y, min(branch_centers))
        y_bot = max(root_mid_y, max(branch_centers))
        self._add_rect(slide, trunk_x - 0.01, y_top, 0.02, y_bot - y_top, fill=PALETTE["slate"])

        if takeaway:
            self._add_takeaway_bar(slide, takeaway)
        return slide

    def add_hero_chart(
        self,
        action_title: str,
        chart_path: str | Path,
        source: str,
        chart_title: str = "",
        chart_subtitle: str = "",
        callouts: Sequence[Mapping[str, Any]] | None = None,
        kicker: str | None = None,
        latex_note: str | None = None,
        takeaway: str | None = None,
    ) -> Any:
        """11. Less-is-more hero graph slide with optional right KPI/decision callouts."""
        slide = self._new_slide()
        self._add_chrome(slide, action_title, source, kicker=kicker)

        bottom_limit = BODY_BOTTOM_WITH_TAKEAWAY if takeaway else BODY_BOTTOM_DEFAULT
        body_h = bottom_limit - BODY_TOP_Y
        has_callouts = bool(callouts)
        if has_callouts and not (1 <= len(callouts) <= 3):  # type: ignore[arg-type]
            raise ValueError("callouts expects 1 to 3 items")

        chart_x = MARGIN_X
        chart_w = 8.55 if has_callouts else CONTENT_W

        cursor_y = BODY_TOP_Y
        if chart_title:
            self._add_textbox(
                slide,
                chart_x,
                cursor_y,
                chart_w,
                0.28,
                text=chart_title,
                font_pt=12.5,
                bold=True,
                color=PALETTE["navy"],
                margins=(0.0, 0.0, 0.0, 0.0),
            )
            cursor_y += 0.30
        if chart_subtitle:
            self._add_textbox(
                slide,
                chart_x,
                cursor_y,
                chart_w,
                0.22,
                text=chart_subtitle,
                font_pt=9.5,
                italic=True,
                color=PALETTE["muted"],
                margins=(0.0, 0.0, 0.0, 0.0),
            )
            cursor_y += 0.26

        if latex_note:
            note_h = 0.54
            note_y = bottom_limit - note_h - 0.02
            self._add_rect(
                slide,
                chart_x,
                note_y,
                chart_w,
                note_h,
                fill=PALETTE["surface"],
                line=PALETTE["border"],
                line_pt=0.5,
            )
            self._add_rect(slide, chart_x, note_y, 0.06, note_h, fill=PALETTE["blue"])
            self.add_latex(
                slide,
                latex_note,
                chart_x + 0.14,
                note_y + 0.04,
                chart_w - 0.24,
                note_h - 0.08,
                font_pt=14.0 if not has_callouts else 13.0,
                color=PALETTE["navy"],
                align="center",
                valign="middle",
            )
            img_bottom = note_y - 0.08
        else:
            img_bottom = bottom_limit

        self._add_image_fit(
            slide,
            chart_path,
            chart_x,
            cursor_y,
            chart_w,
            max(1.5, img_bottom - cursor_y),
        )

        if has_callouts and callouts is not None:
            div_x = chart_x + chart_w + 0.16
            callout_x = 9.433
            callout_w = 3.35
            self._add_rect(slide, div_x, BODY_TOP_Y + 0.05, 0.012, body_h - 0.10, fill=PALETTE["border"])

            n_c = len(callouts)
            gap = 0.18
            card_h = (body_h - gap * (n_c - 1)) / n_c
            for idx, c in enumerate(callouts):
                cy = BODY_TOP_Y + idx * (card_h + gap)
                is_acc = bool(c.get("accent", idx == 0))
                self._add_rect(
                    slide,
                    callout_x,
                    cy,
                    callout_w,
                    card_h,
                    fill=PALETTE["white"],
                    line=PALETTE["border"],
                    line_pt=0.6,
                )
                self._add_rect(
                    slide,
                    callout_x,
                    cy,
                    callout_w,
                    0.06,
                    fill=PALETTE["blue"] if is_acc else PALETTE["navy"],
                )
                self._add_textbox(
                    slide,
                    callout_x + 0.14,
                    cy + 0.12,
                    callout_w - 0.28,
                    0.22,
                    text=str(c["label"]).upper(),
                    font_pt=8.5,
                    bold=True,
                    color=PALETTE["muted"],
                    margins=(0.0, 0.0, 0.0, 0.0),
                )
                self._add_textbox(
                    slide,
                    callout_x + 0.14,
                    cy + 0.36,
                    callout_w - 0.28,
                    0.44,
                    text=str(c["metric"]),
                    font_pt=22.0,
                    bold=True,
                    color=PALETTE["blue"] if is_acc else PALETTE["navy"],
                    margins=(0.0, 0.0, 0.0, 0.0),
                )
                detail_h = max(0.28, card_h - 0.92)
                if c.get("latex"):
                    self.add_latex(
                        slide,
                        str(c["latex"]),
                        callout_x + 0.14,
                        cy + 0.84,
                        callout_w - 0.28,
                        detail_h,
                        font_pt=13.0,
                        color=PALETTE["charcoal"],
                        align="left",
                        valign="middle",
                    )
                elif c.get("detail"):
                    self._add_textbox(
                        slide,
                        callout_x + 0.14,
                        cy + 0.84,
                        callout_w - 0.28,
                        detail_h,
                        text=str(c["detail"]),
                        font_pt=10.0,
                        color=PALETTE["charcoal"],
                        margins=(0.0, 0.0, 0.0, 0.0),
                        line_spacing=1.15,
                    )

        if takeaway:
            self._add_takeaway_bar(slide, takeaway)
        return slide

    def add_model_spec(
        self,
        action_title: str,
        equations: Sequence[Mapping[str, str]],
        implications_title: str,
        implications: Sequence[str | tuple[str, str]],
        source: str,
        kicker: str | None = None,
        parameter_footer: str | None = None,
        takeaway: str | None = None,
    ) -> Any:
        """12. Formal LaTeX equation specification cards + plain-English executive implications."""
        slide = self._new_slide()
        self._add_chrome(slide, action_title, source, kicker=kicker)

        n_eq = len(equations)
        if not 1 <= n_eq <= 3:
            raise ValueError("equations expects 1 to 3 items")

        bottom_limit = BODY_BOTTOM_WITH_TAKEAWAY if takeaway else BODY_BOTTOM_DEFAULT
        body_h = bottom_limit - BODY_TOP_Y
        eq_x = MARGIN_X
        eq_w = 7.65
        cards_bottom = bottom_limit - 0.44 if parameter_footer else bottom_limit

        gap = 0.18
        card_h = (cards_bottom - BODY_TOP_Y - gap * (n_eq - 1)) / n_eq
        accents = [PALETTE["blue"], PALETTE["navy"], PALETTE["slate"]]

        for idx, eq in enumerate(equations):
            cy = BODY_TOP_Y + idx * (card_h + gap)
            self._add_rect(
                slide,
                eq_x,
                cy,
                eq_w,
                card_h,
                fill=PALETTE["surface"],
                line=PALETTE["border"],
                line_pt=0.6,
            )
            self._add_rect(slide, eq_x, cy, 0.08, card_h, fill=accents[idx % len(accents)])
            self._add_textbox(
                slide,
                eq_x + 0.20,
                cy + 0.08,
                eq_w - 0.32,
                0.26,
                text=str(eq["title"]),
                font_pt=10.5,
                bold=True,
                color=PALETTE["navy"],
                margins=(0.0, 0.0, 0.0, 0.0),
            )
            note = eq.get("note")
            eq_box_h = max(0.36, card_h - (0.72 if note else 0.46))
            self.add_latex(
                slide,
                str(eq["latex"]),
                eq_x + 0.20,
                cy + 0.38,
                eq_w - 0.32,
                eq_box_h,
                font_pt=16.0,
                color=PALETTE["navy"],
                align="center",
                valign="middle",
            )
            if note:
                self._add_textbox(
                    slide,
                    eq_x + 0.20,
                    cy + card_h - 0.30,
                    eq_w - 0.32,
                    0.24,
                    text=str(note),
                    font_pt=9.2,
                    italic=True,
                    color=PALETTE["muted"],
                    margins=(0.0, 0.0, 0.0, 0.0),
                )

        if parameter_footer:
            pf_y = bottom_limit - 0.34
            if any(ch in parameter_footer for ch in ("\\", "$", "_", "^")):
                self.add_latex(
                    slide,
                    parameter_footer,
                    eq_x,
                    pf_y,
                    eq_w,
                    0.30,
                    font_pt=11.5,
                    color=PALETTE["muted"],
                    align="center",
                    valign="middle",
                )
            else:
                self._add_textbox(
                    slide,
                    eq_x,
                    pf_y,
                    eq_w,
                    0.30,
                    text=parameter_footer,
                    font_pt=9.5,
                    color=PALETTE["muted"],
                    align=PP_ALIGN.CENTER,
                    anchor=MSO_ANCHOR.MIDDLE,
                    margins=(0.0, 0.0, 0.0, 0.0),
                )

        div_x = 8.40
        panel_x = 8.60
        panel_w = 4.18
        self._add_rect(slide, div_x, BODY_TOP_Y + 0.05, 0.012, body_h - 0.10, fill=PALETTE["border"])
        self._add_rect(slide, panel_x, BODY_TOP_Y, panel_w, 0.05, fill=PALETTE["blue"])
        self._add_textbox(
            slide,
            panel_x,
            BODY_TOP_Y + 0.14,
            panel_w,
            0.34,
            text=implications_title,
            font_pt=12.5,
            bold=True,
            color=PALETTE["navy"],
            margins=(0.0, 0.0, 0.0, 0.0),
        )
        tb = self._add_textbox(
            slide,
            panel_x,
            BODY_TOP_Y + 0.56,
            panel_w,
            body_h - 0.60,
            margins=(0.0, 0.0, 0.02, 0.02),
        )
        self._add_bullets(tb.text_frame, implications, font_pt=10.8, space_after_pt=8.0)

        if takeaway:
            self._add_takeaway_bar(slide, takeaway)
        return slide

    def add_decision_slide(
        self,
        action_title: str,
        decision_ask: str,
        options: Sequence[Mapping[str, Any]],
        source: str,
        next_steps: Sequence[tuple[str, str]] | None = None,
        kicker: str | None = "DECISION & GOVERNANCE",
    ) -> Any:
        """13. Formal executive decision slide: Decision Ask + 2-3 options + governance gates."""
        slide = self._new_slide()
        self._add_chrome(slide, action_title, source, kicker=kicker)

        n_opt = len(options)
        if not 2 <= n_opt <= 3:
            raise ValueError("options expects 2 to 3 items")
        if next_steps is not None and not 1 <= len(next_steps) <= 3:
            raise ValueError("next_steps expects 1 to 3 tuples")

        # Top Navy Decision Banner
        banner_h = 0.96
        self._add_rect(slide, MARGIN_X, BODY_TOP_Y, CONTENT_W, banner_h, fill=PALETTE["navy"])
        self._add_rect(slide, MARGIN_X, BODY_TOP_Y, 0.08, banner_h, fill=PALETTE["blue"])
        self._add_textbox(
            slide,
            MARGIN_X + 0.18,
            BODY_TOP_Y + 0.07,
            4.0,
            0.22,
            text="DECISION REQUIRED",
            font_pt=8.5,
            bold=True,
            color=PALETTE["ice"],
            margins=(0.0, 0.0, 0.0, 0.0),
        )
        self._add_textbox(
            slide,
            MARGIN_X + 0.18,
            BODY_TOP_Y + 0.31,
            CONTENT_W - 0.30,
            0.58,
            text=decision_ask,
            font_pt=12.0,
            bold=True,
            color=PALETTE["white"],
            margins=(0.0, 0.0, 0.0, 0.0),
            line_spacing=1.15,
        )

        # Middle Option Cards
        opt_top = 2.52
        opt_bottom = 5.80 if next_steps else 6.80
        opt_h = opt_bottom - opt_top
        gap = 0.24
        col_w = (CONTENT_W - gap * (n_opt - 1)) / n_opt

        for idx, opt in enumerate(options):
            cx = MARGIN_X + idx * (col_w + gap)
            is_rec = bool(opt.get("recommended", False))
            self._add_rect(
                slide,
                cx,
                opt_top,
                col_w,
                opt_h,
                fill=PALETTE["white"],
                line=PALETTE["blue"] if is_rec else PALETTE["border"],
                line_pt=1.5 if is_rec else 0.6,
            )
            if is_rec:
                self._add_rect(slide, cx, opt_top, col_w, 0.26, fill=PALETTE["blue"])
                self._add_textbox(
                    slide,
                    cx,
                    opt_top,
                    col_w,
                    0.26,
                    text="RECOMMENDED",
                    font_pt=8.5,
                    bold=True,
                    color=PALETTE["white"],
                    align=PP_ALIGN.CENTER,
                    anchor=MSO_ANCHOR.MIDDLE,
                    margins=(0.0, 0.0, 0.0, 0.0),
                )
            else:
                self._add_rect(slide, cx, opt_top, col_w, 0.06, fill=PALETTE["slate"])

            self._add_textbox(
                slide,
                cx + 0.16,
                opt_top + 0.32,
                col_w - 0.32,
                0.44,
                text=str(opt["name"]),
                font_pt=12.5,
                bold=True,
                color=PALETTE["navy"],
                margins=(0.0, 0.0, 0.0, 0.0),
                line_spacing=1.10,
            )
            self._add_textbox(
                slide,
                cx + 0.16,
                opt_top + 0.80,
                col_w - 0.32,
                0.40,
                text=str(opt["impact"]),
                font_pt=18.5,
                bold=True,
                color=PALETTE["blue"] if is_rec else PALETTE["navy"],
                margins=(0.0, 0.0, 0.0, 0.0),
            )
            if opt.get("risk"):
                self._add_textbox(
                    slide,
                    cx + 0.16,
                    opt_top + 1.24,
                    col_w - 0.32,
                    0.26,
                    text=str(opt["risk"]),
                    font_pt=9.5,
                    bold=True,
                    color=PALETTE["muted"],
                    margins=(0.0, 0.0, 0.0, 0.0),
                )
            self._add_rect(slide, cx + 0.16, opt_top + 1.54, col_w - 0.32, 0.012, fill=PALETTE["border"])

            tb = self._add_textbox(
                slide,
                cx + 0.16,
                opt_top + 1.62,
                col_w - 0.32,
                opt_h - 1.70,
                margins=(0.0, 0.0, 0.02, 0.02),
            )
            self._add_bullets(tb.text_frame, opt.get("bullets", []), font_pt=10.2, space_after_pt=6.0)

        # Optional Bottom Governance Strip
        if next_steps:
            strip_y = 5.96
            strip_h = 0.82
            self._add_rect(
                slide,
                MARGIN_X,
                strip_y,
                CONTENT_W,
                strip_h,
                fill=PALETTE["surface"],
                line=PALETTE["border"],
                line_pt=0.5,
            )
            self._add_rect(slide, MARGIN_X, strip_y, 0.07, strip_h, fill=PALETTE["navy"])
            n_gs = len(next_steps)
            cell_w = (CONTENT_W - 0.14) / n_gs
            for g_idx, (gate_title, gate_action) in enumerate(next_steps):
                gx = MARGIN_X + 0.14 + g_idx * cell_w
                if g_idx > 0:
                    self._add_rect(slide, gx - 0.04, strip_y + 0.12, 0.012, strip_h - 0.24, fill=PALETTE["border"])
                self._add_textbox(
                    slide,
                    gx + 0.06,
                    strip_y + 0.06,
                    cell_w - 0.16,
                    0.24,
                    text=str(gate_title),
                    font_pt=8.8,
                    bold=True,
                    color=PALETTE["navy"],
                    margins=(0.0, 0.0, 0.0, 0.0),
                )
                self._add_textbox(
                    slide,
                    gx + 0.06,
                    strip_y + 0.32,
                    cell_w - 0.16,
                    0.44,
                    text=str(gate_action),
                    font_pt=9.5,
                    color=PALETTE["charcoal"],
                    margins=(0.0, 0.0, 0.0, 0.0),
                    line_spacing=1.12,
                )

        return slide

    def save(self, out_path: str | Path) -> Path:
        dest = Path(out_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        self.prs.save(str(dest))
        return dest
