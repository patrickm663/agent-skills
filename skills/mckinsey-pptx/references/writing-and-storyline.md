# Writing, Executive Framing & Formal Style Guide

Consult this guide when structuring a decision deck, tightening slide copy to meet strict word budgets, translating technical/model artifacts into formal executive English, or deciding when to use rendered LaTeX.

---

## 1. Executive Decision Framing (Pyramid Principle & SCQA)

Executives review decks to **make a decision**, not to read a technical lab notebook. Structure every presentation around the decision required:

1. **Decision Ask & Governing Answer (Slide 2 — `add_executive_summary`)**:
   - State the exact decision required (`Approve`, `Allocate`, `Reprice`, `Cutover`), quantified financial/risk impact, and 2–4 MECE pillars.
   - Use **SCQA** to frame the opening:
     - **Situation**: Undisputed baseline facts with numbers and dates.
     - **Complication**: Quantified gap, margin erosion, or risk exposure creating urgency.
     - **Question**: The specific resource or policy choice leadership must approve now.
     - **Answer**: Recommended action, quantified impact, timeline, and trade-off.
2. **Quantified Evidence (Slides 3..N-2)**:
   - Let **graphs** prove each pillar (`add_hero_chart`, `add_chart_insights`, `add_two_charts`).
   - Keep **one clear claim per slide**; if a slide argues two unrelated conclusions, split it.
3. **Formal Mechanism / Model Rigor (Only Where Necessary)**:
   - If leadership or Risk/Actuarial Governance must sign off on a quantitative rule or pricing law, dedicate **at most 1 concise slide** (`add_model_spec`) with 1–3 crisp rendered LaTeX equations alongside plain-English business implications.
4. **Options & Sign-Off (Final Content Slide — `add_decision_slide`)**:
   - Compare 2–3 concrete options side-by-side (`Impact`, `Risk / Trade-off`, `RECOMMENDED` tag) and close with 2–3 dated governance gates and named owners.

### Horizontal & Vertical Logic
- **Horizontal Logic**: Reading Slide 2 through the final slide titles in order must form a complete executive memo.
- **Vertical Logic**: Every graph, equation, table, and bullet on a slide exists solely to prove that slide's action title.

---

## 2. "Less Is More" — Strict Word Budgets

Busy slides lose the room. `scripts/audit_deck.py --strict` enforces slide-level and panel-level word caps:

| Slide Type | Target Word Count | Audit Warning | Audit Error | Panel & Bullet Rule |
|---|---|---|---|---|
| **Graph Slide** (`add_hero_chart`, `add_chart_insights`, `add_two_charts`) | **≤ 75 words** | `> 85` words | `> 120` words | Max **3–4 bullets**, **≤ 15–18 words** each |
| **Structured Slide** (`add_executive_summary`, `add_model_spec`, `add_decision_slide`, `add_kpi_table`, `add_columns`, `add_matrix`, `add_roadmap`, `add_issue_tree`) | **≤ 105 words** | `> 115` words | `> 150` words | Max **3 bullets per card**, **≤ 15 words** each |

**Practical trimming rules**:
- **Drop redundant takeaway bars**: If the Action Title already delivers the "so what," leave `takeaway=None` so the graph breathes.
- **Cut filler prepositions & adjectives**: Write *"Mental health adds +14.7 biological years"* instead of *"It is important to note that a mental health diagnosis contributes an additional 14.7 equivalent biological age-years to member risk."*
- **Never duplicate chart labels in bullets**: Put exact bar numbers inside the graph and use the 3 bullets beside it for *why it happens* and *what decision follows*.

---

## 3. Formal Executive Language vs. Technical/Code Jargon

Slides for CFOs, Boards, and Risk Committees must never leak code filenames, `snake_case` database columns, raw ASCII formulas, or float notation.

### Formal Translation Table

| Never Put on an Executive Slide | Write Instead (Formal Executive Prose or Rendered LaTeX) |
|---|---|
| `model_v1.json`, `score_members.jl`, `final_vs_glm_metrics.json` | `Source: Actuarial Pricing Technical Report (2026); 100,000-Life Bordereaux Audit` |
| `Service_Years`, `Claim_12M`, `Occ_Class` | `Employee tenure`, `12-month claim incidence`, `Occupation risk class` |
| `beta_40 = 0.00879/yr, gamma = 0.0314/yr` (ASCII) | Render via `deck.add_latex(...)` / `add_model_spec(...)`, or write plain English: *"Baseline hazard doubles every 22.1 years"* |
| `S_W(W) = 1 / (1 + rho * W / 365)` (ASCII) | Render `r"$S_W(W_i) = \frac{1}{1 + \rho\,(W_i/365)}$"` via `deck.add_latex(...)` |
| `A_mod >= Age`, `<=90d`, `->` (ASCII) | Use Unicode (`≥`, `≤`, `→`) in prose, or render formal math via `add_latex()` |
| `4.97e-12`, `lambda_cat = 5e-5` | `matches numerical integration within 5 parts per trillion`; *"credibility shrinkage"* |
| `5-fold OOF LL 0.12830 vs MLP 0.12874` (when decision-irrelevant) | *"Beats neural network and boosted-tree benchmarks across all 5 validation folds"* |

### When to Use LaTeX vs. Plain English
- **Use Plain English** for directional trends, rankings, ROI multiples, and operational actions (*"Repricing tail accounts lifts EBITDA $14.2M"*).
- **Use Rendered LaTeX (`add_model_spec`, `add_latex`, `latex_formula`)** when presenting:
  1. The governing pricing, survival, valuation, or optimization law (`NPV`, `WACC`, `KKT`, hazard function),
  2. Structural constraints that guarantee regulatory/actuarial compliance (e.g., $\gamma > 0$, $\rho > 0$ eliminating rate inversions),
  3. Exact sensitivity or marginal-impact equations (`\partial p / \partial \mathrm{Age}`).
- **Never** leave raw `$...$` or `\frac` strings in PowerPoint text boxes—`audit_deck.py` flags unrendered LaTeX as an `ERROR`.

---

## 4. MECE Decomposition Patterns

Use one explicit organizing principle per slide so buckets neither overlap nor leave gaps:

| Pattern | When to Use | Example Buckets |
|---|---|---|
| **Algebraic / Value Tree** | Profit, ROIC, cash flow, hazard | `EBITDA = (Volume × Price − Variable Cost) − Fixed SG&A` |
| **Process / Value Chain** | Operational bottlenecks, cycle time | `Underwriting → Pricing → Binding → Renewal` |
| **Customer / Product Segment** | Revenue mix, churn, margin | `Enterprise (>$500k) \| Mid-Market ($50k–$500k) \| SMB (<$50k)` |
| **Strategic Options** | Build vs. buy, tariff cutover | `Option A: Status Quo \| Option B: Staged Cutover \| Option C: Full Cutover` |
| **Time Horizon** | Governance & rollout roadmap | `Days 1–30 (Shadow) \| Days 31–60 (Cutover) \| Days 61–90 (Scale)` |

---

## 5. Action-Title Discipline

Every content slide title is a **1–2 line quantified sentence (≤ 155 characters)** at `18.5 pt` bold stating **what the data proves** and **why it matters**.

| Bad (Topic Label / Vague) | Good (Quantified Decision/Evidence Action Title) |
|---|---|
| `Market Overview` | `North American cold-chain packaging grows 6.4% annually through 2029, doubling Tier-1 demand` |
| `Model Specification` | `A 26-parameter survival law guarantees monotonic pricing and cuts validation error below GLM` |
| `Sensitivity Analysis` | `One year of workforce aging adds R135M in claims—matching two extra prior sick days` |
| `Recommendations` | `Approve Option B staged cutover to capture $14.2M EBITDA within 120 days at capped risk` |

---

## 6. Anti-AI-Slop Style & Data Honesty Rules

### Banned Buzzwords & Plain-English Replacements

| Never Write | Write Instead (Concrete) |
|---|---|
| *Delve into / deep dive* | `Inspect`, `break down`, `analyze`, `examine` |
| *Leverage (as a vague verb)* | `Use`, `apply`, `reallocate`, `draw on` *(only use "leverage" for financial/operating leverage)* |
| *Unlock / unleash value* | `Capture $12M in savings`, `add 180 bps of margin`, `free $4M working capital` |
| *Seamless / seamlessly* | `Automated`, `single-step`, `without manual handoffs` |
| *Transformative / game-changing / revolutionize* | State the exact magnitude: `cuts cycle time from 14 days to 3 days`, `cuts unit cost 22%` |
| *Holistic / ecosystem* | `Company-wide`, `across underwriting, pricing, and claims`, `supply network` |
| *Synergy / synergies* | `Combined purchasing discount`, `shared SG&A savings`, `cross-sell revenue` |
| *Landscape* | `Market`, `competitor set`, `installed base`, `regulatory rules` |
| *Empower / enable* | `Allow`, `equip`, `grant branch managers pricing authority` |
| *Robust / best-in-class / world-class / cutting-edge* | State the benchmark: `top-quartile (94% OTIF)`, `ISO-certified`, `<20 ms latency` |
| *Elevate / streamline / optimize* | `Raise`, `cut 3 approval steps`, `shorten`, `reduce cost 15%` |
| *Spearhead / foster / harness* | `Lead`, `build`, `capture`, `enforce`, `assign` |
| *Pivotal / catalyst / beacon / tapestry / realm* | Name the specific driver, bottleneck, or sector |
| *Move the needle / low-hanging fruit / boil the ocean / north star* | `Material (>$2M impact)`, `90-day quick wins`, `scope creep`, `target metric` |

### Banned Structural Tics & Sourcing
- **No antithesis filler**: Never write *"This is not just a cost cut — it is a strategic reset."*
- **No emoji bullets**: Use clean text hierarchy, bold lead-ins `("Lead:", "proof.")`, or Harvey balls (`● ◕ ◑ ◔ ○`).
- **No adjective stacking**: Replace *"a robust, scalable, next-generation model"* with *"a 26-parameter survival tariff scoring 100k lives in under 4 seconds."*
- **Every data/equation slide needs a formal `Source:` footer**: e.g., `Source: Group Disability Bordereaux Audit (n=100,000, Jun 2026); Actuarial Validation Pack.`
- **Explicit uncertainty tags**: Mark simulated or placeholder figures `[Illustrative]` or `[TBD]`.
