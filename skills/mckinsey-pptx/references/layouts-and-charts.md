# Layouts, Coordinates, Graphs & LaTeX Guide

Use this reference when selecting one of the 13 `McKinseyDeck` slide archetypes, sizing `chart_kit.py` graphs, placing rendered LaTeX equations via `latex_kit.py` / `deck.add_latex()`, and staying within strict word budgets.

---

## 1. Canvas Geometry (16:9 Widescreen)

- **Slide dimensions**: `13.333" × 7.500"`
- **Side margins**: `0.55"` left and right → `12.233"` usable body width (`x = 0.55"` to `12.783"`).
- **Zone 1 — Header (`0.22"` to `1.24"`)**:
  - Kicker (optional): `y = 0.22"`, `h = 0.22"`, `8.5 pt` bold uppercase `#005EB8`.
  - Action Title: `y = 0.44"` (or `0.30"` without kicker), `h = 0.74"`, `18.5 pt` bold `#051C2C`, max 2 lines.
  - Header divider rule: thin `#CBD5E1` bar at `y = 1.24"`.
- **Zone 2 — Body (`1.38"` to `6.82"`, or `1.38"` to `6.06"` when optional Takeaway Bar is used)**:
  - Keep `0.16"–0.24"` breathing room between adjacent panels, charts, and cards.
- **Zone 3 — Optional Takeaway Strip (`6.18"` to `6.76"`)**:
  - `#F4F6F9` tint box with `0.07"` `#005EB8` left bar. **Omit this strip** whenever the Action Title already states the full conclusion—keeping more white space.
- **Zone 4 — Footer (`6.96"` to `7.26"`)**:
  - Left: formal `Source: ...` (`8 pt` `#64748B`, `w = 11.3"`).
  - Right: slide number (`8 pt` bold `#64748B`, right-aligned at `x = 12.783"`).

---

## 2. Thirteen Slide Archetypes (`scripts/deck_kit.py`)

Favor **graph-first** and **decision-oriented** archetypes (`add_hero_chart`, `add_chart_insights`, `add_two_charts`, `add_model_spec`, `add_decision_slide`). At least **60–65% of content slides** must contain a data graph, and never stack 3 non-graph content slides in a row.

| Method | Best Used For | Key Parameters & Word Cap |
|---|---|---|
| `add_cover` | Deck opening | `title` (≤ 12 words), `subtitle` (≤ 20 words), `metadata_lines` (2–3 lines), optional `tag` |
| `add_section_divider` | Major chapter breaks | `number` (`"01"`), `title` (≤ 8 words), optional `subtitle` (≤ 15 words) |
| `add_executive_summary` | Slide 2 Decision & Pyramid anchor | `governing_message` (≤ 40 words), `banner_label="DECISION & RECOMMENDATION"`, `pillars` (2–4 dicts: `title`, `metric?`, `bullets` ≤ 3, ≤ 15w/bullet). **≤ 105 words** |
| `add_hero_chart` | **Primary "less is more" graph slide** | `chart_path`, `chart_title?`, `chart_subtitle?`, `callouts?` (1–3 dicts: `label`, `metric`, `detail?` or `latex?`, `accent?`), `latex_note?`. **≤ 75 words** |
| `add_chart_insights` | 65% graph + 32% synthesis bullets | `chart_path`, `chart_title`, `chart_subtitle`, `insights_title`, `insights` (3–4 bullets ≤ 16w), `chart_side="left"\|"right"`, optional `latex_formula`. **≤ 75 words** |
| `add_two_charts` | Before/after or paired comparisons | `left_chart` & `right_chart` dicts (`path`, `title`, `subtitle?`, `caption?`), optional `takeaway`. **≤ 75 words** |
| `add_model_spec` | Formal LaTeX equations + business meaning | `equations` (1–3 dicts: `title`, `latex`, `note?`), `implications_title`, `implications` (3–4 bullets), optional `parameter_footer`. **≤ 105 words** |
| `add_decision_slide` | **Closing Leadership Decision & Governance** | `decision_ask`, `options` (2–3 dicts: `name`, `impact`, `risk?`, `bullets` ≤ 3, `recommended?`), optional `next_steps` (1–3 `(gate, action)` tuples). **≤ 105 words** |
| `add_kpi_table` | Compact financial KPI strip + table | `kpis` (2–4 dicts: `label`, `value`, `delta?`), `table_title`, `headers`, `rows` (≤ 7 rows), `total_row=True\|False`. **≤ 105 words** |
| `add_columns` | 2–4 structured pillars or workstreams | `columns` (2–4 dicts: `title`, `subtitle?`, `metric?`, `bullets` ≤ 3, `accent?`). **≤ 105 words** |
| `add_matrix` | Option/capability scorecard | `headers`, `rows` (≤ 7 rows); supports `[FULL]`..`[EMPTY]` Harvey balls and `[HIGH]`/`[MED]`/`[LOW]`/`[ON TRACK]`/`[AT RISK]`/`[DELAYED]`. **≤ 105 words** |
| `add_roadmap` | Phased execution timeline (Gantt) | `phases` (2–5 dicts: `name`, `dates?`), `workstreams` (1–6 dicts: `name`, `owner`, `bars=[{start, end, label, color?}]`). **≤ 105 words** |
| `add_issue_tree` | Root-cause / value-driver MECE tree | `root` (string), `branches` (2–4 dicts: `label`, `sub_items` 2–3 strings ≤ 10w each). **≤ 105 words** |

---

## 3. Graph Selection & Exact Slot Dimensions (`scripts/chart_kit.py`)

Match the exported PNG `width` and `height` to the PowerPoint image slot so labels render at crisp `9.5–10.5 pt` true scale. **One image slot = one clean graph** (never pack multiple subplots into a half-slide slot).

| Analytical Question | Chart Function | Recommended Slot (`width × height`) |
|---|---|---|
| How do positive/negative drivers bridge Start to End? | `save_waterfall` | `hero_chart` (no callouts): `11.8 × 4.6` · `hero_chart` (with callouts): `8.5 × 4.6` · `chart_insights`: `7.9 × 4.3` |
| Which sensitivity shocks / variances dominate? | `save_diverging_bar` | `hero_chart`: `8.5 × 4.6` · `chart_insights`: `7.9 × 4.3` · `two_charts`: `5.9 × 3.9` |
| How do estimates compare with 95% confidence bounds? | `save_dot_ci` | `hero_chart`: `8.5 × 4.6` · `chart_insights`: `7.9 × 4.3` · `two_charts`: `5.9 × 3.9` |
| How did metrics shift from Current to Proposed? | `save_dumbbell` | `hero_chart`: `8.5 × 4.6` · `chart_insights`: `7.9 × 4.3` · `two_charts`: `5.9 × 3.9` |
| Which items rank highest/lowest against a benchmark? | `save_horizontal_bar` | `chart_insights`: `7.9 × 4.3` · `two_charts`: `5.9 × 3.9` |
| How do mix and total scale over time? | `save_stacked_bar` | `chart_insights`: `7.9 × 4.3` · `two_charts`: `5.9 × 3.9` |
| How do trends diverge against a target or band? | `save_line_chart` | `chart_insights`: `7.9 × 4.3` · `two_charts`: `5.9 × 3.9` |
| How do 2–3 groups compare across categories? | `save_grouped_bar` | `chart_insights`: `7.9 × 4.3` · `two_charts`: `5.9 × 3.9` |
| How do options score on two trade-off dimensions? | `save_quadrant_scatter` | `chart_insights`: `7.9 × 4.3` · `two_charts`: `5.9 × 3.9` |

**Graph Hygiene Rules**:
- Never use 3D effects, pie charts, or rainbow palettes.
- Keep gridlines off or ultra-faint (`#E2E8F0`); remove top and right spines.
- Place values directly on bars, dots, dumbbell ends, waterfall steps, and line endpoints; omit redundant Y-axis ticks on directly-labeled bar charts.
- `chart_kit.py` configures Computer Modern (`cm`) mathtext globally and normalizes `$...$` spans inside labels, titles, and notes automatically.

---

## 4. Rendered LaTeX Equations (`scripts/latex_kit.py` & `deck.add_latex()`)

LaTeX equations render offline via Matplotlib's bundled Computer Modern (`cm`) fontset as **400-DPI transparent RGBA PNGs**—no `pdflatex` or `tectonic` required.

- **Built-in equation slots**:
  - `deck.add_model_spec(..., equations=[{"title": "...", "latex": r"...", "note": "..."}], parameter_footer=r"...")`
  - `deck.add_chart_insights(..., latex_formula=r"...")`
  - `deck.add_hero_chart(..., latex_note=r"...", callouts=[{"label": "...", "metric": "...", "latex": r"..."}])`
- **Custom placement**:
  ```python
  deck.add_latex(slide, r"\mathrm{NPV} = -I_0 + \sum_{t=1}^T \frac{\mathrm{FCF}_t}{(1+r)^t}", x=1.0, y=2.0, max_w=6.0, max_h=1.0, font_pt=16.5)
  ```
- **Automatic macro normalization**: `latex_kit.normalize_latex()` automatically accepts `$$...$$`, `\[...\]`, `\text{...}`, `\textbf{...}`, `\operatorname*{...}`, `\ge`, `\le`, `\ne`, `\tfrac`, `\lvert`/`\rvert`, `\lVert`/`\rVert`, `\|`, `\implies`, `\iff`, `\to`, `\colon`, and `\mid`.
- **Supported vs. unsupported LaTeX**: Stick to standard single-line math, fractions (`\frac`, `\dfrac`), integrals/sums/products, roots, Greek symbols, `\mathbb`, `\mathcal`, `\mathrm`, `\mathbf`, and `\left(...\right)`. Multi-line `\begin{aligned}...\end{aligned}` environments are not supported by Matplotlib mathtext—instead pass each equation as its own card inside `add_model_spec`.

---

## 5. Table & Scorecard Standards

- **No vertical gridlines**, no heavy outer boxes, no PowerPoint alternating rainbow row banding.
- **Horizontal rules only**: `1.5 pt` `#051C2C` beneath the header row (and above/below any `Total` row); `0.5 pt` `#CBD5E1` between data rows.
- **Alignment**: Left-align text labels; right-align numbers and percentages; center-align Harvey balls (`[FULL]` `●`, `[3/4]` `◕`, `[HALF]` `◑`, `[1/4]` `◔`, `[EMPTY]` `○`) and semantic status tokens (`[HIGH]`, `[MED]`, `[LOW]`, `[ON TRACK]`, `[AT RISK]`, `[DELAYED]`).
