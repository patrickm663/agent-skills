---
name: mckinsey-pptx
description: >-
  Create formal, executive-ready PowerPoint (.pptx) decision decks following the
  McKinsey consulting standard (Pyramid Principle, SCQA, MECE, action titles,
  graph-first exhibits, strict word budgets, and rendered LaTeX equations where
  necessary) with plain, formal executive prose and zero AI buzzwords. Use
  whenever the user asks to build, draft, redesign, or polish an executive deck,
  decision briefing, board slides, McKinsey or Mckinsley slides, strategy
  presentation, quantitative/actuarial briefing, pitch deck, business case, or
  any .pptx file — even if they do not explicitly mention McKinsey.
---

# McKinsey-Standard Executive Decision Slides (`mckinsey-pptx`)

Build formal, graph-first, executive-ready `.pptx` decision decks using the bundled Python toolkit (`scripts/chart_kit.py`, `scripts/latex_kit.py`, `scripts/deck_kit.py`, `scripts/audit_deck.py`). Every slide exists to help leadership make a concrete decision—through clear quantified graphs, generous white space, formal executive prose, and crisp LaTeX math only where mathematical rigor is genuinely required.

## Core Operating Principles

1. **Built for Executive Decisions (Answer & Ask First)**
   - Every deck drives a specific leadership choice (Approve, Reprice, Allocate, Cutover).
   - **Slide 2 (`add_executive_summary`)** opens with `DECISION & RECOMMENDATION`: the exact decision ask, dollar/risk stakes, and 2–4 MECE supporting pillars.
   - Close with **`add_decision_slide`**: 2–3 comparable options (financial/risk impact, trade-offs, `RECOMMENDED` badge) and explicit governance gates with owners and dates.
   - **Zero engineering leakage**: never put internal filenames (`.py`, `.jl`, `.json`, `.csv`, `.md`), `snake_case` variable names (`Service_Yrs`), or raw float literals (`4.97e-12`) on slides. Translate everything into formal business terms.

2. **Less Is More (Strict Word Budgets & Generous White Space)**
   - Slides are visual decision aids, not written reports. Preserve **35–45% open white space** on every slide.
   - **Graph slides**: target **≤ 75 words** (audit warns `> 85`, errors `> 120`).
   - **Structured slides** (Executive Summary, Tables, Columns, Decision): target **≤ 105 words** (audit warns `> 115`, errors `> 150`).
   - **Panel discipline**: max **3–4 bullets per panel**, **≤ 15–18 words per bullet**. Omit the bottom `takeaway` strip when the Action Title already states the conclusion cleanly.

3. **Graph-First Proof (≥ 65% Graph Slides, One Graph per Slot)**
   - Show evidence as directly-labeled **graphs** (`chart_kit.py`), not prose blocks or text-heavy tables. At least **65% of content slides** should center on a data graph (`add_hero_chart`, `add_chart_insights`, `add_two_charts`).
   - **One graph per image slot**: never cram multi-panel subplots into a half-slide box. If two comparisons matter, use `add_two_charts` with one focused chart per side.
   - Highlight only 1–2 focus items in Insight Blue (`#005EB8`) or Navy (`#051C2C`); keep baseline/peer data in muted gray (`#CBD5E1` / `#94A3B8`).

4. **Use LaTeX Where Necessary — Never ASCII Math, Never Gratuitous Algebra**
   - Default to plain executive English (*"claim hazard doubles every 22.1 years"*) when words suffice.
   - Whenever equations, pricing laws, survival formulas, optimization constraints, or Greek parameters *are* essential for executive or actuarial sign-off, render them as crisp **400-DPI transparent Computer Modern LaTeX** via:
     - `deck.add_model_spec(...)` (1–3 formal equation cards paired with plain-English business implications),
     - `deck.add_latex(...)` (inline/callout placement anywhere on a slide),
     - `latex_formula=...` on `add_chart_insights` or `latex_note=...` on `add_hero_chart`,
     - `$...$` math spans inside `chart_kit.py` titles, labels, and notes.
   - **Never** type raw ASCII math (`beta_40`, `e^gamma`, `S_W(W)`, `<=90d`) or unrendered `$...$` TeX syntax in PowerPoint text boxes.

5. **Zero AI Buzzword Slop & Formal Data Honesty**
   - Use concrete verbs, exact figures, and formal institutional `Source:` citations (never code paths).
   - Never use emojis, triple-adjective stacking, *"not just X — it's Y"* antithesis clichés, or banned fluff (*delve, leverage, unlock, unleash, seamless, transformative, holistic, synergy, landscape, empower, robust, best-in-class, streamline, ecosystem, paradigm shift, game-changing, pivotal, north star*). Mark illustrative figures `[Illustrative]` or `[TBD]`.

## End-to-End 5-Step Workflow

### Step 1: Decision Storyline First (Ghost Deck)
Before writing slide code, outline the decision narrative:
- **Cover**: formal title, concrete scope subtitle, audience & snapshot metadata.
- **Slide 2 (`add_executive_summary`)**: `DECISION & RECOMMENDATION` banner + 3 MECE pillars with big hero metrics.
- **Evidence & Mechanism Slides (Slides 3..N-1)**: state each **Action Title** (1–2 line quantified takeaway sentence), choose the primary **graph** (`chart_kit.py`), and mark where formal **LaTeX** is genuinely needed (`add_model_spec` or `latex_formula`).
- **Closing Slide (`add_decision_slide`)**: options, quantified impacts, trade-offs, recommended choice, and governance next steps.
- Run the **Action-Title Test**: reading titles 2..N in order must read like a crisp Board memo. Read [references/writing-and-storyline.md](./references/writing-and-storyline.md) when framing decisions or scrubbing technical jargon.

### Step 2: Build High-Clarity Graphs & LaTeX Exhibits (`scripts/chart_kit.py`, `scripts/latex_kit.py`)
Generate 300-DPI Matplotlib PNGs matched to exact PowerPoint slot widths/heights across all 9 built-in chart types (`save_waterfall`, `save_horizontal_bar`, `save_stacked_bar`, `save_line_chart`, `save_grouped_bar`, `save_quadrant_scatter`, `save_diverging_bar`, `save_dot_ci`, `save_dumbbell`). Any `$...$` span inside chart text is automatically normalized and rendered in Computer Modern mathtext. Read [references/layouts-and-charts.md](./references/layouts-and-charts.md) for chart selection and exact dimensions.

### Step 3: Assemble the 16:9 Deck (`scripts/deck_kit.py`)
Use `McKinseyDeck` (`13.333" × 7.5"`) across the 13 built-in archetypes—favoring `add_hero_chart`, `add_chart_insights`, `add_two_charts`, `add_model_spec`, and `add_decision_slide` so graphs and structured decisions dominate over walls of bullets.

### Step 4: Strict Audit & Visual Rendering (`scripts/audit_deck.py`)
Run the automated QA auditor and visual preview renderer from this skill's directory (or by absolute path):
```bash
python3 scripts/audit_deck.py output.pptx --render-dir ./previews --strict
```
It enforces OOXML integrity, bounds, overlaps, typography, banned AI buzzwords/emojis, **strict slide word-count & bullet limits**, **≥ 60% graph-slide ratio**, **unrendered/ASCII math detection**, and **code/filename leakage**, and writes `slide_XX.png` + `overview.png`.

### Step 5: Visual Inspection & Polish
Open `previews/overview.png` and key slide PNGs with `read_file`. Verify generous white space, crisp transparent LaTeX equations, unclipped chart labels, and zero overlaps. Fix any warning or error and re-run `audit_deck.py --strict` until it passes with **0 errors and 0 warnings**.

## Visual System Quick Reference

- **Canvas**: `13.333" × 7.5"` (16:9), `0.55"` side margins (`12.233"` body width).
- **Color Palette**: Canvas `#FFFFFF` | Deep Navy `#051C2C` | Insight Blue `#005EB8` | Slate Blue `#4A779D` | Body `#1F2937` | Muted `#64748B` | Borders `#CBD5E1` | Surface Tint `#F4F6F9` | Semantic Positive `#1B7A43` / Negative `#B42318` / Caution `#B45309`.
- **Typography**: `Arial` throughout PowerPoint shapes (Action Title `18.5 pt` bold, Kicker `8.5 pt`, Card/Panel Headers `12–13 pt` bold, Body `10.5–11 pt`, Footer `8 pt`), paired with Computer Modern (`cm`) at `14–16.5 pt` for LaTeX equations.

## Reference Files

- [references/writing-and-storyline.md](./references/writing-and-storyline.md) — Executive Decision Framing, strict word budgets, formal business translation table (including LaTeX vs. plain English), Action-Title discipline, and anti-buzzword guide.
- [references/layouts-and-charts.md](./references/layouts-and-charts.md) — All 13 `McKinseyDeck` archetypes, exact canvas coordinates, all 9 `chart_kit.py` graph builders, `latex_kit.py` / `add_latex()` API, and consulting table specs.

## Termux / Environment Setup

Verify dependencies once before running scripts:
```bash
python3 -c "import pptx, lxml, PIL, matplotlib" 2>/dev/null || (pkg install -y python-lxml python-pillow matplotlib && pip install python-pptx)
```
On Termux/Android without LibreOffice, `scripts/audit_deck.py --render-dir` automatically uses the native Pillow slide renderer (compositing RGBA charts and transparent LaTeX equations cleanly) to output `slide_XX.png` and `overview.png`.
