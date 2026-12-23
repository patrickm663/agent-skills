#!/usr/bin/env python3
"""McKinsey-style 300-DPI Matplotlib exhibit generator.

Produces clean, directly-labeled consulting charts matched to exact PowerPoint
slot dimensions (in inches) with zero chartjunk and strict color hierarchy.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Mapping, Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np

try:
    from latex_kit import configure_mathtext, normalize_inline_mathtext
except ImportError:
    from .latex_kit import configure_mathtext, normalize_inline_mathtext

# Shared consulting palette matching deck_kit.py
PALETTE = {
    "navy": "#051C2C",
    "blue": "#005EB8",
    "slate": "#4A779D",
    "ice": "#7DA6C7",
    "charcoal": "#1F2937",
    "muted": "#64748B",
    "gray_bar": "#CBD5E1",
    "gray_line": "#94A3B8",
    "grid": "#E2E8F0",
    "surface": "#F4F6F9",
    "white": "#FFFFFF",
    "green": "#1B7A43",
    "red": "#B42318",
    "amber": "#B45309",
}

SERIES_COLORS = [
    PALETTE["navy"],
    PALETTE["blue"],
    PALETTE["slate"],
    PALETTE["ice"],
    PALETTE["gray_bar"],
]


def _configure_style() -> None:
    """Apply clean consulting typography, Computer Modern mathtext, and minimal axes."""
    configure_mathtext("cm")
    available = {f.name for f in font_manager.fontManager.ttflist}
    preferred = ["Arial", "Liberation Sans", "DejaVu Sans", "Droid Sans", "sans-serif"]
    chosen = [name for name in preferred if name in available or name == "sans-serif"]
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": chosen,
            "font.size": 10.0,
            "axes.edgecolor": PALETTE["gray_bar"],
            "axes.linewidth": 0.8,
            "axes.facecolor": PALETTE["white"],
            "figure.facecolor": PALETTE["white"],
            "text.color": PALETTE["charcoal"],
            "xtick.color": PALETTE["charcoal"],
            "ytick.color": PALETTE["charcoal"],
            "savefig.dpi": 300,
            "savefig.facecolor": PALETTE["white"],
        }
    )


def _txt(s: object) -> str:
    """Normalize inline $...$ LaTeX spans in chart strings."""
    return normalize_inline_mathtext(str(s))


def _strip_spines(ax: plt.Axes, keep_bottom: bool = True, keep_left: bool = False) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_visible(keep_left)
    ax.spines["bottom"].set_visible(keep_bottom)
    if keep_bottom:
        ax.spines["bottom"].set_color(PALETTE["gray_line"])
        ax.spines["bottom"].set_linewidth(0.9)
    if keep_left:
        ax.spines["left"].set_color(PALETTE["gray_line"])
        ax.spines["left"].set_linewidth(0.9)


def _save_fig(fig: plt.Figure, out_path: str | Path) -> Path:
    dest = Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(dest, dpi=300, bbox_inches="tight", pad_inches=0.10)
    plt.close(fig)
    return dest


def _format_val(val: float, fmt: str, unit: str = "") -> str:
    txt = fmt.format(val)
    return f"{txt}{unit}" if unit else txt


def save_waterfall(
    out_path: str | Path,
    labels: Sequence[str],
    values: Sequence[float],
    is_total: Sequence[bool] | None = None,
    unit: str = "",
    fmt: str = "{:+.1f}",
    total_fmt: str = "{:.1f}",
    width: float = 7.4,
    height: float = 4.2,
    highlight_last: bool = True,
    positive_color: str | None = None,
    negative_color: str | None = None,
) -> Path:
    """Save a McKinsey-style waterfall bridge chart.

    Parameters
    ----------
    labels: Category labels (use '\\n' for clean 2-line wrapping).
    values: Step deltas, or full bar height where `is_total[i]` is True.
        If `is_total` is None, index 0 and the last index default to totals
        when `len(labels) >= 3`, and intermediate items are deltas.
    """
    _configure_style()
    n = len(labels)
    if n == 0 or n != len(values):
        raise ValueError("labels and values must be non-empty and equal length")

    if is_total is None:
        flags = [False] * n
        flags[0] = True
        if n >= 3:
            flags[-1] = True
    else:
        flags = list(is_total)
        if len(flags) != n:
            raise ValueError("is_total length must match labels")

    pos_col = positive_color or PALETTE["blue"]
    neg_col = negative_color or PALETTE["red"]
    tot_col = PALETTE["navy"]
    start_col = PALETTE["slate"]

    bottoms = np.zeros(n)
    heights = np.zeros(n)
    colors = []
    running = 0.0

    for i, (val, tot) in enumerate(zip(values, flags)):
        if tot:
            bottoms[i] = 0.0
            heights[i] = float(val)
            running = float(val)
            if i == n - 1 and highlight_last:
                colors.append(tot_col)
            elif i == 0:
                colors.append(start_col)
            else:
                colors.append(tot_col)
        else:
            delta = float(val)
            if delta >= 0:
                bottoms[i] = running
                heights[i] = delta
                colors.append(pos_col)
            else:
                bottoms[i] = running + delta
                heights[i] = abs(delta)
                colors.append(neg_col)
            running += delta

    tops = bottoms + heights
    y_max_raw = max(float(np.max(tops)), 0.0)
    y_min_raw = min(float(np.min(bottoms)), 0.0)
    span = max(y_max_raw - y_min_raw, 1e-6)

    fig, ax = plt.subplots(figsize=(width, height))
    x = np.arange(n)
    bar_w = 0.56
    ax.bar(x, heights, bottom=bottoms, width=bar_w, color=colors, edgecolor="none", zorder=3)

    # Thin dashed connector lines linking running totals
    running_level = 0.0
    for i in range(n):
        if flags[i]:
            level = float(values[i])
        else:
            level = running_level + float(values[i])
        if i < n - 1:
            ax.plot(
                [x[i] + bar_w / 2.0, x[i + 1] - bar_w / 2.0],
                [level, level],
                color=PALETTE["gray_line"],
                linestyle="--",
                linewidth=0.8,
                zorder=2,
            )
        running_level = level

    # Direct value labels
    pad = span * 0.03
    for i, (val, tot) in enumerate(zip(values, flags)):
        txt = _format_val(float(val), total_fmt if tot else fmt, unit)
        if tot:
            y_pos = bottoms[i] + heights[i] + pad if val >= 0 else bottoms[i] - pad
            va = "bottom" if val >= 0 else "top"
        else:
            if val >= 0:
                y_pos = bottoms[i] + heights[i] + pad
                va = "bottom"
            else:
                y_pos = bottoms[i] - pad
                va = "top"
        ax.text(
            x[i],
            y_pos,
            txt,
            ha="center",
            va=va,
            fontsize=9.2,
            fontweight="bold" if tot else "bold",
            color=PALETTE["navy"] if tot else (pos_col if val >= 0 else neg_col),
        )

    ax.axhline(0.0, color=PALETTE["gray_line"], linewidth=0.9, zorder=1)
    ax.set_xticks(x)
    ax.set_xticklabels([_txt(lbl) for lbl in labels], fontsize=9.0, color=PALETTE["charcoal"])
    ax.tick_params(axis="x", length=0, pad=6)
    ax.set_yticks([])
    _strip_spines(ax, keep_bottom=True, keep_left=False)
    if y_min_raw >= 0:
        ax.set_ylim(0.0, y_max_raw + span * 0.18)
    else:
        ax.set_ylim(y_min_raw - span * 0.16, y_max_raw + span * 0.18)
    ax.set_xlim(-0.55, n - 0.45)

    return _save_fig(fig, out_path)


def save_horizontal_bar(
    out_path: str | Path,
    labels: Sequence[str],
    values: Sequence[float],
    highlight_indices: Iterable[int] | None = None,
    unit: str = "",
    fmt: str = "{:.1f}",
    width: float = 7.4,
    height: float = 4.2,
    sort_desc: bool = True,
    reference_line: float | None = None,
    reference_label: str | None = None,
) -> Path:
    """Save a ranked horizontal bar chart with direct labels."""
    _configure_style()
    n = len(labels)
    if n == 0 or n != len(values):
        raise ValueError("labels and values must be non-empty and equal length")

    hl_set = set(highlight_indices or [])
    items = [
        (_txt(lbl), float(val), idx in hl_set)
        for idx, (lbl, val) in enumerate(zip(labels, values))
    ]
    if sort_desc:
        items.sort(key=lambda item: item[1], reverse=True)

    # Put largest at top
    items = list(reversed(items))
    y_labels = [it[0] for it in items]
    vals = [it[1] for it in items]
    colors = [PALETTE["blue"] if it[2] else PALETTE["gray_bar"] for it in items]

    fig, ax = plt.subplots(figsize=(width, height))
    y = np.arange(n)
    ax.barh(y, vals, height=0.58, color=colors, edgecolor="none", zorder=3)

    v_max = max(max(vals), reference_line or 0.0, 1e-6)
    v_min = min(min(vals), 0.0)
    span = max(v_max - v_min, 1e-6)

    for yi, val, it in zip(y, vals, items):
        txt = _format_val(val, fmt, unit)
        offset = span * 0.02
        x_pos = val + offset if val >= 0 else val - offset
        ha = "left" if val >= 0 else "right"
        ax.text(
            x_pos,
            yi,
            txt,
            va="center",
            ha=ha,
            fontsize=9.0,
            fontweight="bold" if it[2] else "normal",
            color=PALETTE["navy"] if it[2] else PALETTE["charcoal"],
        )

    if reference_line is not None:
        ax.axvline(
            reference_line,
            color=PALETTE["navy"],
            linestyle="--",
            linewidth=1.0,
            zorder=4,
        )
        if reference_label:
            ax.text(
                reference_line,
                n - 0.18,
                f" {_txt(reference_label)}",
                va="bottom",
                ha="left",
                fontsize=8.5,
                fontweight="bold",
                color=PALETTE["navy"],
            )

    ax.axvline(0.0, color=PALETTE["gray_line"], linewidth=0.8, zorder=2)
    ax.set_yticks(y)
    ax.set_yticklabels(y_labels, fontsize=9.2, color=PALETTE["charcoal"])
    ax.tick_params(axis="y", length=0, pad=6)
    ax.set_xticks([])
    _strip_spines(ax, keep_bottom=False, keep_left=True)
    ax.set_xlim(v_min - (span * 0.16 if v_min < 0 else 0.0), v_max + span * 0.24)
    ax.set_ylim(-0.6, n + (0.28 if reference_label else -0.2))

    return _save_fig(fig, out_path)


def save_stacked_bar(
    out_path: str | Path,
    categories: Sequence[str],
    series_dict: Mapping[str, Sequence[float]],
    colors: Sequence[str] | None = None,
    fmt: str = "{:.0f}",
    show_totals: bool = True,
    cagr_span: tuple[int, int] | None = None,
    unit: str = "",
    width: float = 7.4,
    height: float = 4.2,
) -> Path:
    """Save a stacked vertical column chart with optional totals and CAGR annotation."""
    _configure_style()
    n = len(categories)
    series_names = list(series_dict.keys())
    if n == 0 or not series_names:
        raise ValueError("categories and series_dict must be non-empty")

    palette = list(colors) if colors else SERIES_COLORS
    fig, ax = plt.subplots(figsize=(width, height))
    x = np.arange(n)
    bar_w = 0.54

    bottoms = np.zeros(n)
    totals = np.sum([np.asarray(series_dict[k], dtype=float) for k in series_names], axis=0)
    max_tot = max(float(np.max(totals)), 1e-6)

    for idx, name in enumerate(series_names):
        vals = np.asarray(series_dict[name], dtype=float)
        if len(vals) != n:
            raise ValueError(f"Series '{name}' length {len(vals)} != {n}")
        col = palette[idx % len(palette)]
        ax.bar(x, vals, bottom=bottoms, width=bar_w, color=col, label=_txt(name), zorder=3)

        # Show segment label only if tall enough not to collide (>9% of max total)
        for xi, b, v in zip(x, bottoms, vals):
            if v >= max_tot * 0.09:
                txt_col = PALETTE["white"] if col in (PALETTE["navy"], PALETTE["blue"], PALETTE["slate"]) else PALETTE["charcoal"]
                ax.text(
                    xi,
                    b + v / 2.0,
                    fmt.format(v),
                    ha="center",
                    va="center",
                    fontsize=8.3,
                    fontweight="bold",
                    color=txt_col,
                    zorder=4,
                )
        bottoms += vals

    if show_totals:
        for xi, tot in zip(x, totals):
            ax.text(
                xi,
                tot + max_tot * 0.025,
                _format_val(float(tot), fmt, unit),
                ha="center",
                va="bottom",
                fontsize=9.2,
                fontweight="bold",
                color=PALETTE["navy"],
            )

    top_headroom = 1.24 if cagr_span is not None else 1.15
    if cagr_span is not None:
        i0, i1 = cagr_span
        if 0 <= i0 < i1 < n and totals[i0] > 0 and totals[i1] > 0:
            periods = i1 - i0
            cagr = (totals[i1] / totals[i0]) ** (1.0 / periods) - 1.0
            y_hi = max(float(totals[i0]), float(totals[i1])) + max_tot * 0.14
            y_left = float(totals[i0]) + max_tot * 0.09
            y_right = float(totals[i1]) + max_tot * 0.09
            ax.plot(
                [x[i0], x[i0], x[i1], x[i1]],
                [y_left, y_hi, y_hi, y_right],
                color=PALETTE["navy"],
                linewidth=1.0,
            )
            ax.text(
                (x[i0] + x[i1]) / 2.0,
                y_hi + max_tot * 0.02,
                f"{cagr * 100:+.1f}% CAGR",
                ha="center",
                va="bottom",
                fontsize=8.8,
                fontweight="bold",
                color=PALETTE["blue"],
                bbox=dict(boxstyle="round,pad=0.2", facecolor=PALETTE["white"], edgecolor=PALETTE["gray_bar"], linewidth=0.7),
            )
            top_headroom = 1.32

    ax.set_xticks(x)
    ax.set_xticklabels([_txt(c) for c in categories], fontsize=9.2, color=PALETTE["charcoal"])
    ax.tick_params(axis="x", length=0, pad=6)
    ax.set_yticks([])
    _strip_spines(ax, keep_bottom=True, keep_left=False)
    ax.set_ylim(0.0, max_tot * top_headroom)
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, 1.08),
        ncol=min(len(series_names), 4),
        frameon=False,
        fontsize=8.5,
        handlelength=1.2,
        columnspacing=1.2,
    )

    return _save_fig(fig, out_path)


def save_line_chart(
    out_path: str | Path,
    x_labels: Sequence[str],
    series_dict: Mapping[str, Sequence[float]],
    highlight_series: Iterable[str] | None = None,
    unit: str = "",
    fmt: str = "{:.1f}",
    y_min: float | None = None,
    y_max: float | None = None,
    target_line: float | None = None,
    target_label: str | None = None,
    shade_band: tuple[float, float] | None = None,
    width: float = 7.4,
    height: float = 4.2,
) -> Path:
    """Save a directly-labeled trend line chart with highlighted focus series."""
    _configure_style()
    n = len(x_labels)
    names = list(series_dict.keys())
    if n == 0 or not names:
        raise ValueError("x_labels and series_dict must be non-empty")

    hl = set(highlight_series or [names[0]])
    fig, ax = plt.subplots(figsize=(width, height))
    x = np.arange(n)

    all_vals = []
    endpoints = []
    gray_palette = [PALETTE["gray_line"], "#B0BAC5", "#CBD5E1"]
    hl_palette = [PALETTE["blue"], PALETTE["navy"], PALETTE["green"]]
    g_idx, h_idx = 0, 0

    if shade_band is not None:
        ax.axhspan(float(shade_band[0]), float(shade_band[1]), color=PALETTE["surface"], zorder=0)
        all_vals.extend([float(shade_band[0]), float(shade_band[1])])
    if target_line is not None:
        ax.axhline(float(target_line), color=PALETTE["navy"], linestyle="--", linewidth=1.0, zorder=1)
        all_vals.append(float(target_line))

    for name in names:
        vals = np.asarray(series_dict[name], dtype=float)
        if len(vals) != n:
            raise ValueError(f"Series '{name}' length {len(vals)} != {n}")
        all_vals.extend(vals.tolist())
        is_hl = name in hl
        if is_hl:
            col = hl_palette[h_idx % len(hl_palette)]
            h_idx += 1
            lw = 2.6
            z = 4
            ms = 5.5
        else:
            col = gray_palette[g_idx % len(gray_palette)]
            g_idx += 1
            lw = 1.6
            z = 2
            ms = 4.0

        ax.plot(x, vals, color=col, linewidth=lw, marker="o", markersize=ms, zorder=z)
        endpoints.append((float(vals[-1]), _txt(name), col, is_hl))

    lo = min(all_vals) if y_min is None else y_min
    hi = max(all_vals) if y_max is None else y_max
    span = max(hi - lo, 1e-6)
    y_lo = lo - (span * 0.10 if y_min is None else 0.0)
    y_hi = hi + (span * 0.14 if y_max is None else 0.0)

    if target_line is not None and target_label:
        ax.text(
            -0.18,
            float(target_line) + span * 0.025,
            _txt(target_label),
            va="bottom",
            ha="left",
            fontsize=8.3,
            fontweight="bold",
            color=PALETTE["navy"],
            zorder=5,
        )

    # Collision-avoidance spacing for right-hand direct series labels
    endpoints.sort(key=lambda item: item[0])
    min_gap = (y_hi - y_lo) * 0.075
    placed_y: list[float] = []
    for raw_y, name, col, is_hl in endpoints:
        target_y = raw_y
        if placed_y and target_y - placed_y[-1] < min_gap:
            target_y = placed_y[-1] + min_gap
        placed_y.append(target_y)
        lbl = f"{name} ({_format_val(raw_y, fmt, unit)})"
        ax.text(
            x[-1] + 0.16,
            target_y,
            lbl,
            va="center",
            ha="left",
            fontsize=8.8,
            fontweight="bold" if is_hl else "normal",
            color=col if is_hl else PALETTE["muted"],
        )

    ax.yaxis.grid(True, color=PALETTE["grid"], linewidth=0.7, zorder=0)
    ax.set_axisbelow(True)
    ax.set_xticks(x)
    ax.set_xticklabels([_txt(lbl) for lbl in x_labels], fontsize=9.0, color=PALETTE["charcoal"])
    ax.tick_params(axis="x", length=0, pad=6)
    ax.tick_params(axis="y", length=0, labelsize=8.5, colors=PALETTE["muted"])
    _strip_spines(ax, keep_bottom=True, keep_left=False)
    ax.set_ylim(y_lo, max(y_hi, (placed_y[-1] + min_gap * 0.5) if placed_y else y_hi))
    # Extra x-margin on right for direct series labels
    ax.set_xlim(-0.25, n - 1 + max(1.4, n * 0.42))

    return _save_fig(fig, out_path)


def save_grouped_bar(
    out_path: str | Path,
    categories: Sequence[str],
    series_dict: Mapping[str, Sequence[float]],
    colors: Sequence[str] | None = None,
    fmt: str = "{:.1f}",
    unit: str = "",
    width: float = 7.4,
    height: float = 4.2,
) -> Path:
    """Save a grouped vertical bar chart with clean top legend and value labels."""
    _configure_style()
    n = len(categories)
    names = list(series_dict.keys())
    m = len(names)
    if n == 0 or m == 0:
        raise ValueError("categories and series_dict must be non-empty")

    palette = list(colors) if colors else SERIES_COLORS
    fig, ax = plt.subplots(figsize=(width, height))
    x = np.arange(n)
    group_w = 0.72
    bar_w = group_w / m

    all_vals = []
    for k, name in enumerate(names):
        vals = np.asarray(series_dict[name], dtype=float)
        all_vals.extend(vals.tolist())

    v_max = max(max(all_vals), 0.0)
    v_min = min(min(all_vals), 0.0)
    span = max(v_max - v_min, 1e-6)

    for k, name in enumerate(names):
        vals = np.asarray(series_dict[name], dtype=float)
        offsets = x - group_w / 2.0 + (k + 0.5) * bar_w
        col = palette[k % len(palette)]
        ax.bar(offsets, vals, width=bar_w * 0.88, color=col, label=_txt(name), zorder=3)
        for xi, v in zip(offsets, vals):
            y_pos = v + span * 0.02 if v >= 0 else v - span * 0.02
            va = "bottom" if v >= 0 else "top"
            ax.text(
                xi,
                y_pos,
                _format_val(float(v), fmt, unit),
                ha="center",
                va=va,
                fontsize=8.0,
                fontweight="bold" if k == 0 else "normal",
                color=PALETTE["navy"] if k == 0 else PALETTE["charcoal"],
            )

    ax.axhline(0.0, color=PALETTE["gray_line"], linewidth=0.8, zorder=2)
    ax.set_xticks(x)
    ax.set_xticklabels([_txt(c) for c in categories], fontsize=9.0, color=PALETTE["charcoal"])
    ax.tick_params(axis="x", length=0, pad=6)
    ax.set_yticks([])
    _strip_spines(ax, keep_bottom=True, keep_left=False)
    ax.set_ylim(v_min - (span * 0.14 if v_min < 0 else 0.0), v_max + span * 0.22)
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, 1.08),
        ncol=min(m, 4),
        frameon=False,
        fontsize=8.5,
        handlelength=1.2,
    )

    return _save_fig(fig, out_path)


def save_quadrant_scatter(
    out_path: str | Path,
    points: Sequence[Mapping[str, object]],
    x_label: str,
    y_label: str,
    x_mid: float | None = None,
    y_mid: float | None = None,
    quadrant_labels: Sequence[str] | None = None,
    width: float = 7.4,
    height: float = 4.3,
) -> Path:
    """Save a 2x2 strategic prioritization / trade-off scatter plot.

    quadrant_labels order: (top_left, top_right, bottom_left, bottom_right).
    """
    _configure_style()
    if not points:
        raise ValueError("points must be non-empty")

    xs = np.array([float(p["x"]) for p in points])
    ys = np.array([float(p["y"]) for p in points])
    xm = float(np.median(xs)) if x_mid is None else float(x_mid)
    ym = float(np.median(ys)) if y_mid is None else float(y_mid)

    x_span = max(float(np.max(xs) - np.min(xs)), 1.0)
    y_span = max(float(np.max(ys) - np.min(ys)), 1.0)
    x_lo, x_hi = float(np.min(xs)) - x_span * 0.18, float(np.max(xs)) + x_span * 0.22
    y_lo, y_hi = float(np.min(ys)) - y_span * 0.18, float(np.max(ys)) + y_span * 0.20

    fig, ax = plt.subplots(figsize=(width, height))
    ax.axvline(xm, color=PALETTE["gray_bar"], linestyle="--", linewidth=1.0, zorder=1)
    ax.axhline(ym, color=PALETTE["gray_bar"], linestyle="--", linewidth=1.0, zorder=1)

    for p in points:
        px = float(p["x"])
        py = float(p["y"])
        sz = float(p.get("size", 140))
        hl = bool(p.get("highlight", False))
        col = PALETTE["blue"] if hl else PALETTE["slate"]
        ax.scatter([px], [py], s=sz, color=col, alpha=0.90, edgecolors=PALETTE["white"], linewidth=1.2, zorder=4)
        ax.annotate(
            _txt(p["label"]),
            (px, py),
            xytext=(7, 5),
            textcoords="offset points",
            fontsize=8.6,
            fontweight="bold" if hl else "normal",
            color=PALETTE["navy"] if hl else PALETTE["charcoal"],
            zorder=5,
        )

    if quadrant_labels and len(quadrant_labels) == 4:
        corners = [
            (x_lo + (x_hi - x_lo) * 0.02, y_hi - (y_hi - y_lo) * 0.04, "left", "top", quadrant_labels[0]),
            (x_hi - (x_hi - x_lo) * 0.02, y_hi - (y_hi - y_lo) * 0.04, "right", "top", quadrant_labels[1]),
            (x_lo + (x_hi - x_lo) * 0.02, y_lo + (y_hi - y_lo) * 0.04, "left", "bottom", quadrant_labels[2]),
            (x_hi - (x_hi - x_lo) * 0.02, y_lo + (y_hi - y_lo) * 0.04, "right", "bottom", quadrant_labels[3]),
        ]
        for cx, cy, ha, va, qtxt in corners:
            ax.text(cx, cy, _txt(qtxt).upper(), ha=ha, va=va, fontsize=7.8, fontweight="bold", color=PALETTE["muted"])

    ax.set_xlim(x_lo, x_hi)
    ax.set_ylim(y_lo, y_hi)
    ax.set_xlabel(_txt(x_label), fontsize=9.2, fontweight="bold", color=PALETTE["charcoal"], labelpad=6)
    ax.set_ylabel(_txt(y_label), fontsize=9.2, fontweight="bold", color=PALETTE["charcoal"], labelpad=6)
    ax.tick_params(labelsize=8.4, colors=PALETTE["muted"])
    _strip_spines(ax, keep_bottom=True, keep_left=True)

    return _save_fig(fig, out_path)


def save_diverging_bar(
    out_path: str | Path,
    labels: Sequence[str],
    values: Sequence[float],
    display_labels: Sequence[str] | None = None,
    unit: str = "",
    fmt: str = "{:+.1f}",
    pos_color: str | None = None,
    neg_color: str | None = None,
    sort_by_abs: bool = True,
    width: float = 7.9,
    height: float = 4.3,
    note: str | None = None,
) -> Path:
    """Save a diverging sensitivity / tornado / shock horizontal bar chart."""
    _configure_style()
    n = len(labels)
    if n == 0 or n != len(values):
        raise ValueError("labels and values must be non-empty and equal length")
    if display_labels is not None and len(display_labels) != n:
        raise ValueError("display_labels length must match labels")

    disp = list(display_labels) if display_labels is not None else [
        _format_val(float(v), fmt, unit) for v in values
    ]
    rows = [(_txt(lbl), float(val), _txt(dlbl)) for lbl, val, dlbl in zip(labels, values, disp)]
    if sort_by_abs:
        rows.sort(key=lambda r: abs(r[1]), reverse=True)
    rows = list(reversed(rows))  # Largest magnitude at top

    y = np.arange(n)
    y_labels = [r[0] for r in rows]
    vals = [r[1] for r in rows]
    d_labels = [r[2] for r in rows]

    p_col = pos_color or PALETTE["blue"]
    n_col = neg_color or PALETTE["red"]
    colors = [p_col if v >= 0 else n_col for v in vals]

    v_max = max(max(vals), 0.0)
    v_min = min(min(vals), 0.0)
    span = max(v_max - v_min, 1e-6)

    fig, ax = plt.subplots(figsize=(width, height))
    ax.barh(y, vals, height=0.56, color=colors, edgecolor="none", zorder=3)
    ax.axvline(0.0, color=PALETTE["navy"], linewidth=1.0, zorder=4)

    offset = span * 0.025
    for yi, v, dl in zip(y, vals, d_labels):
        is_pos = v >= 0
        x_pos = v + offset if is_pos else v - offset
        ha = "left" if is_pos else "right"
        t_col = PALETTE["navy"] if is_pos else n_col
        ax.text(
            x_pos,
            yi,
            dl,
            va="center",
            ha=ha,
            fontsize=9.0,
            fontweight="bold",
            color=t_col,
            zorder=5,
        )

    left_pad = span * 0.28 if v_min < 0 else span * 0.06
    right_pad = span * 0.28 if v_max > 0 else span * 0.06
    x_lo = v_min - left_pad
    x_hi = v_max + right_pad

    if note:
        # Place note in the lower-right open region when bars lean positive, else lower-left
        place_right = abs(v_max) >= abs(v_min)
        nx = x_hi - (x_hi - x_lo) * 0.02 if place_right else x_lo + (x_hi - x_lo) * 0.02
        nha = "right" if place_right else "left"
        ax.text(
            nx,
            -0.38,
            _txt(note),
            va="bottom",
            ha=nha,
            fontsize=8.5,
            color=PALETTE["navy"],
            bbox=dict(
                boxstyle="round,pad=0.30",
                facecolor=PALETTE["surface"],
                edgecolor=PALETTE["gray_bar"],
                linewidth=0.75,
            ),
            zorder=5,
        )

    ax.set_yticks(y)
    ax.set_yticklabels(y_labels, fontsize=9.2, color=PALETTE["charcoal"])
    ax.tick_params(axis="y", length=0, pad=6)
    ax.set_xticks([])
    _strip_spines(ax, keep_bottom=False, keep_left=False)
    ax.set_xlim(x_lo, x_hi)
    ax.set_ylim(-0.65, n - 0.25)

    return _save_fig(fig, out_path)


def save_dot_ci(
    out_path: str | Path,
    labels: Sequence[str],
    estimates: Sequence[float],
    ci_low: Sequence[float],
    ci_high: Sequence[float],
    target: float | None = None,
    band: tuple[float, float] | None = None,
    comparison_estimates: Sequence[float] | None = None,
    comparison_label: str | None = None,
    estimate_label: str = "Estimate (±95% CI)",
    ylabel: str = "",
    fmt: str = "{:.2f}",
    width: float = 7.9,
    height: float = 4.3,
) -> Path:
    """Save a clean dot + 95% confidence-interval calibration or scenario chart."""
    _configure_style()
    n = len(labels)
    if n == 0 or not (len(estimates) == len(ci_low) == len(ci_high) == n):
        raise ValueError("labels, estimates, ci_low, and ci_high must be non-empty and equal length")
    if comparison_estimates is not None and len(comparison_estimates) != n:
        raise ValueError("comparison_estimates length must match labels")

    est = np.asarray(estimates, dtype=float)
    lo = np.asarray(ci_low, dtype=float)
    hi = np.asarray(ci_high, dtype=float)
    yerr = np.vstack([np.maximum(est - lo, 0.0), np.maximum(hi - est, 0.0)])
    x = np.arange(n)

    fig, ax = plt.subplots(figsize=(width, height))
    all_vals = list(lo) + list(hi) + list(est)

    if band is not None:
        b_lo, b_hi = float(band[0]), float(band[1])
        ax.axhspan(b_lo, b_hi, color=PALETTE["surface"], zorder=0, label="Tolerance band")
        all_vals.extend([b_lo, b_hi])
    if target is not None:
        ax.axhline(float(target), color=PALETTE["navy"], linestyle="--", linewidth=1.0, zorder=1, label=f"Target ({fmt.format(float(target))})")
        all_vals.append(float(target))

    x_est = x - 0.12 if comparison_estimates is not None else x
    ax.errorbar(
        x_est,
        est,
        yerr=yerr,
        fmt="o",
        color=PALETTE["blue"],
        ecolor=PALETTE["ice"],
        elinewidth=2.2,
        capsize=4.0,
        markersize=6.0,
        zorder=4,
        label=_txt(estimate_label),
    )

    if comparison_estimates is not None:
        comp = np.asarray(comparison_estimates, dtype=float)
        all_vals.extend(comp.tolist())
        ax.plot(
            x + 0.14,
            comp,
            marker="^",
            linestyle="none",
            markersize=5.6,
            color=PALETTE["gray_line"],
            zorder=3,
            label=_txt(comparison_label or "Baseline"),
        )

    v_min = min(all_vals)
    v_max = max(all_vals)
    span = max(v_max - v_min, 1e-6)

    for xi, val_est, yi_hi in zip(x_est, est, hi):
        ax.text(
            xi,
            yi_hi + span * 0.03,
            fmt.format(val_est),
            ha="center",
            va="bottom",
            fontsize=8.2,
            fontweight="bold",
            color=PALETTE["navy"],
            zorder=5,
        )

    ax.yaxis.grid(True, color=PALETTE["grid"], linewidth=0.7, zorder=0)
    ax.set_axisbelow(True)
    ax.set_xticks(x)
    ax.set_xticklabels([_txt(lbl) for lbl in labels], fontsize=9.0, color=PALETTE["charcoal"])
    ax.tick_params(axis="x", length=0, pad=6)
    ax.tick_params(axis="y", length=0, labelsize=8.6, colors=PALETTE["muted"])
    if ylabel:
        ax.set_ylabel(_txt(ylabel), fontsize=9.2, fontweight="bold", color=PALETTE["charcoal"], labelpad=6)
    _strip_spines(ax, keep_bottom=True, keep_left=False)
    ax.set_ylim(v_min - span * 0.14, v_max + span * 0.22)
    ax.set_xlim(-0.55, n - 0.45)
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, 1.11),
        ncol=4,
        frameon=False,
        fontsize=8.4,
        handlelength=1.2,
        columnspacing=1.1,
    )

    return _save_fig(fig, out_path)


def save_dumbbell(
    out_path: str | Path,
    labels: Sequence[str],
    start_values: Sequence[float],
    end_values: Sequence[float],
    start_label: str = "Current",
    end_label: str = "Proposed",
    unit: str = "",
    fmt: str = "{:.1f}",
    show_delta: bool = True,
    delta_fmt: str = "{:+.1f}",
    width: float = 7.9,
    height: float = 4.3,
) -> Path:
    """Save a before-vs-after or option-gap horizontal dumbbell chart."""
    _configure_style()
    n = len(labels)
    if n == 0 or not (len(start_values) == len(end_values) == n):
        raise ValueError("labels, start_values, and end_values must be non-empty and equal length")

    items = [(_txt(lbl), float(s), float(e)) for lbl, s, e in zip(labels, start_values, end_values)]
    items = list(reversed(items))
    y = np.arange(n)
    y_labels = [it[0] for it in items]
    starts = [it[1] for it in items]
    ends = [it[2] for it in items]

    all_vals = starts + ends
    v_min = min(all_vals)
    v_max = max(all_vals)
    span = max(v_max - v_min, 1e-6)

    fig, ax = plt.subplots(figsize=(width, height))
    for yi, s_val, e_val in zip(y, starts, ends):
        ax.plot([s_val, e_val], [yi, yi], color=PALETTE["gray_bar"], linewidth=3.0, zorder=2)

    ax.scatter(starts, y, s=75, color=PALETTE["gray_line"], zorder=3, label=_txt(start_label))
    ax.scatter(ends, y, s=90, color=PALETTE["blue"], zorder=4, label=_txt(end_label))

    for yi, s_val, e_val in zip(y, starts, ends):
        if abs(e_val - s_val) < span * 0.18:
            hi_val = max(s_val, e_val)
            txt = f"{_format_val(s_val, fmt, unit)} → {_format_val(e_val, fmt, unit)}"
            if show_delta:
                diff = e_val - s_val
                txt = f"{txt} ({_format_val(diff, delta_fmt, unit)})"
            ax.text(
                hi_val + span * 0.03,
                yi,
                txt,
                va="center",
                ha="left",
                fontsize=8.6,
                fontweight="bold",
                color=PALETTE["navy"],
                zorder=5,
            )
        else:
            ax.text(
                s_val,
                yi + 0.16,
                _format_val(s_val, fmt, unit),
                va="bottom",
                ha="center",
                fontsize=8.4,
                color=PALETTE["muted"],
                zorder=5,
            )
            ax.text(
                e_val,
                yi + 0.16,
                _format_val(e_val, fmt, unit),
                va="bottom",
                ha="center",
                fontsize=8.6,
                fontweight="bold",
                color=PALETTE["blue"],
                zorder=5,
            )
            if show_delta:
                diff = e_val - s_val
                ax.text(
                    max(s_val, e_val) + span * 0.03,
                    yi,
                    f"({_format_val(diff, delta_fmt, unit)})",
                    va="center",
                    ha="left",
                    fontsize=8.5,
                    fontweight="bold",
                    color=PALETTE["navy"],
                    zorder=5,
                )

    ax.xaxis.grid(True, color=PALETTE["grid"], linewidth=0.7, zorder=0)
    ax.set_axisbelow(True)
    ax.set_yticks(y)
    ax.set_yticklabels(y_labels, fontsize=9.2, color=PALETTE["charcoal"])
    ax.tick_params(axis="y", length=0, pad=6)
    ax.set_xticks([])
    _strip_spines(ax, keep_bottom=False, keep_left=True)
    ax.set_xlim(v_min - span * 0.09, v_max + span * 0.38)
    ax.set_ylim(-0.55, n - 0.15)
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.48, 1.09),
        ncol=2,
        frameon=False,
        fontsize=8.8,
        handlelength=1.2,
        columnspacing=1.5,
    )

    return _save_fig(fig, out_path)
