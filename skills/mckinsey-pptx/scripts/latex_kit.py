#!/usr/bin/env python3
"""Zero-dependency LaTeX math rendering helper for McKinsey PowerPoint decks.

Uses Matplotlib's bundled Computer Modern ('cm') and STIX mathtext fonts to
render crisp, transparent 400-DPI RGBA equation PNGs without requiring an
external TeX installation (pdflatex/tectonic).
"""

from __future__ import annotations

import hashlib
import io
import re
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image

_MACRO_SUBS: list[tuple[str, str]] = [
    (r"\\ge(?![a-zA-Z])", r"\\geq"),
    (r"\\le(?![a-zA-Z])", r"\\leq"),
    (r"\\ne(?![a-zA-Z])", r"\\neq"),
    (r"\\tfrac(?![a-zA-Z])", r"\\frac"),
    (r"\\lvert(?![a-zA-Z])", "|"),
    (r"\\rvert(?![a-zA-Z])", "|"),
    (r"\\lVert(?![a-zA-Z])", r"\\Vert"),
    (r"\\rVert(?![a-zA-Z])", r"\\Vert"),
    (r"\\\|", r"\\Vert "),
    (r"\\implies(?![a-zA-Z])", r"\\Longrightarrow"),
    (r"\\iff(?![a-zA-Z])", r"\\Longleftrightarrow"),
    (r"\\to(?![a-zA-Z])", r"\\rightarrow"),
    (r"\\gets(?![a-zA-Z])", r"\\leftarrow"),
    (r"\\colon(?![a-zA-Z])", ":"),
    (r"\\mid(?![a-zA-Z])", "|"),
    (r"\\land(?![a-zA-Z])", r"\\wedge"),
    (r"\\lor(?![a-zA-Z])", r"\\vee"),
    (r"\\neg(?![a-zA-Z])", r"\\lnot"),
]


def configure_mathtext(fontset: str = "cm") -> None:
    """Configure Matplotlib mathtext fontset (default Computer Modern 'cm')."""
    plt.rcParams["mathtext.fontset"] = fontset


def _brace_cmd_to_math(expr: str, cmd: str, target_cmd: str) -> str:
    pattern = re.compile(rf"\\{cmd}\{{([^{{}}]*)\}}")
    return pattern.sub(
        lambda m: f"\\{target_cmd}{{" + m.group(1).replace(" ", r"\ ") + "}",
        expr,
    )


def normalize_latex(expr: str) -> str:
    """Normalize common LaTeX macros so Matplotlib mathtext parses them cleanly."""
    s = expr.strip()
    if s.startswith("$$") and s.endswith("$$") and len(s) > 4:
        s = "$" + s[2:-2].strip() + "$"
    elif s.startswith(r"\[") and s.endswith(r"\]") and len(s) > 4:
        s = "$" + s[2:-2].strip() + "$"
    elif s.startswith(r"\(") and s.endswith(r"\)") and len(s) > 4:
        s = "$" + s[2:-2].strip() + "$"
    elif not (s.startswith("$") and s.endswith("$") and len(s) >= 2):
        s = f"${s}$"

    s = _brace_cmd_to_math(s, "text", "mathrm")
    s = _brace_cmd_to_math(s, "textbf", "mathbf")
    s = _brace_cmd_to_math(s, "textit", "mathit")
    s = re.sub(
        r"\\operatorname\*?\{([^{}]*)\}",
        lambda m: r"\mathrm{" + m.group(1).replace(" ", r"\ ") + "}",
        s,
    )

    for pat, rep in _MACRO_SUBS:
        s = re.sub(pat, rep, s)
    return s


def normalize_inline_mathtext(text: str) -> str:
    """Normalize `$...$` math spans inside mixed prose/chart labels."""
    if "$" not in text:
        return text

    def _repl(match: re.Match[str]) -> str:
        inner = match.group(1)
        # Skip accidental currency-pair spans like "$18M vs $42M"
        if re.match(r"^\d+(?:[.,]\d+)?\s*[MBKmkb%]?\b", inner) and not re.search(r"[\\_^={}<>]", inner):
            return match.group(0)
        return normalize_latex(match.group(0))

    return re.sub(r"(?<!\\)\$([^$\n]+?)(?<!\\)\$", _repl, text)


def render_latex_image(
    expr: str,
    out_path: str | Path | None = None,
    font_pt: float = 16.5,
    dpi: int = 400,
    color: str = "#051C2C",
    fontset: str = "cm",
) -> tuple[Path, float, float]:
    """Render a LaTeX math expression to a tight-cropped transparent RGBA PNG.

    Returns ``(image_path, width_inches, height_inches)`` at the requested DPI.
    """
    configure_mathtext(fontset)
    norm = normalize_latex(expr)

    if out_path is None:
        cache_dir = Path(tempfile.gettempdir()) / "mckinsey_pptx_latex"
        cache_dir.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(
            f"{norm}|{font_pt:.2f}|{dpi}|{color}|{fontset}".encode("utf-8")
        ).hexdigest()[:20]
        dest = cache_dir / f"eq_{digest}.png"
        if dest.exists():
            with Image.open(dest) as cached_im:
                return dest, cached_im.width / dpi, cached_im.height / dpi
    else:
        dest = Path(out_path)
        dest.parent.mkdir(parents=True, exist_ok=True)

    fig = plt.figure(figsize=(0.1, 0.1))
    fig.patch.set_alpha(0.0)
    fig.text(0.0, 0.0, norm, fontsize=font_pt, color=color)

    buf = io.BytesIO()
    try:
        fig.savefig(
            buf,
            format="png",
            dpi=dpi,
            transparent=True,
            bbox_inches="tight",
            pad_inches=0.02,
        )
    finally:
        plt.close(fig)

    buf.seek(0)
    with Image.open(buf) as raw_im:
        im = raw_im.convert("RGBA")
        bbox = im.getbbox()
        if bbox:
            pad = max(2, int(round(dpi * 0.015)))
            crop_box = (
                max(0, bbox[0] - pad),
                max(0, bbox[1] - pad),
                min(im.width, bbox[2] + pad),
                min(im.height, bbox[3] + pad),
            )
            im = im.crop(crop_box)
        im.save(dest, format="PNG")
        w_in = im.width / dpi
        h_in = im.height / dpi

    return dest, w_in, h_in
