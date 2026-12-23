---
name: arxiv-latex-paper
description: >-
  Draft and compile neat, self-contained arXiv-style LaTeX preprints to PDF on Termux
  using the locally cached tectonic engine. Use whenever the user asks to write, format,
  or compile a research paper, technical note, or preprint in LaTeX.
---

# arXiv LaTeX Paper Workflow (Termux + `tectonic`)

Produce clean, publication-grade arXiv preprints that compile with zero external `.sty` dependencies using the locally installed `tectonic` engine (`~/.cache/Tectonic/`).

## Template Standards

Use `\documentclass[11pt,letterpaper]{article}` with standard arXiv TeX Live packages only:
- **Typography & Layout:** `geometry` (`margin=1in, headheight=14pt`), `mathpazo` (Palatino text + math), `helvet` (`scaled=0.92`), `microtype`, `\linespread{1.08}`.
- **Title Block:** Rule-framed arXiv preprint header (`2.0pt` navy top rule, bold title, subtle `A Preprint` tag, `0.75pt` bottom rule, centered author/affiliation placeholder, indented `quote` Abstract with **Keywords** directly beneath).
- **Headers & Links:** `fancyhdr` running header (short title left, `A Preprint` right, `0.4pt` rule, `plain` on page 1); muted navy (`#1D3557`) `hyperref` with `colorlinks=true`; `titlesec` colored section headings.
- **Tables & Figures:** `booktabs`, `array`, `multirow`, `caption` (`labelfont=bf, font=small`), `graphicx` with verified relative paths (`../plots/...`).
- **Bibliography:** Embedded `\begin{thebibliography}` (with `natbib` `numbers, sort&compress`) so a single file uploads cleanly to arXiv or Overleaf without a separate `.bib` file.

## Author Voice & Prose Standards

Match Patrick Moehrke's academic writing style (calibrated from his Stellenbosch University MCom thesis and `patrickm663` repositories):
- **Default author & spelling:** Use **Patrick Moehrke** as the default author (unless drafting for another author) and consistent **South African / British English** (`modelling`, `normalised`, `regularisation`, `factorised`, `parameterised`, `minimises`, `utilises`, `summarises`, `behaviour`, `generalising`, `optimisation`, `judgement`, `labelled`) throughout prose, while keeping exact code identifiers and official U.S. proper nouns intact.
- **Unhurried, discursive prose:** Avoid terse, telegraphic paragraphs, dense stacked parentheticals, or bullet-fragment compression. Open every section and subsection with clear contextual framing and signposting, and connect paragraphs with natural transitions (*"As such,"*, *"In practice,"*, *"More specifically,"*, *"Furthermore,"*, *"In contrast,"*, *"Taken together,"*).
- **Equation & empirical exposition:** Explain *why* each mathematical component is introduced and its domain meaning (e.g., mechanistic structure as an inductive bias / structural prior) before and after key equations; in Results, discuss both *what* each table/figure shows and *why* methods behave as they do, calmly distinguishing relative vs. absolute performance caveats.
- **Closing structure & lint:** Organise the final section into clear subsections (`Practical Implications and Recommendations`, `Study Limitations`, and `Directions for Future Research`), and check for stray U.S. spellings during the pre-compile Python lint.

## Pre-Submission Empirical & Consistency Audit

Before compiling the final draft, verify these empirical and reporting invariants:
- **Single-source-of-truth pipeline:** Generate all tables, ablations, subgroup breakdowns, holdouts, and figures from one canonical per-unit CSV so shared rows (e.g., flagship model vs. final ablation stage) match identically; never mix subset evaluations (e.g., $n=30$) with full-sample numbers in one comparison.
- **Parameter identifiability, shrinkage priors & regularisation artefacts:** Before interpreting a learned bounded parameter (e.g., a sigmoid weight) or regressing it on covariates, inspect its histogram against its initial value and regularisation centre, compute 1D refit profile loss $L(\theta_k)$ across **all individual units** (reporting exact per-unit minimum/monotonicity shares, not just sample examples or group averages, and interpreting boundary minima), and include group/line fixed effects in regressions to rule out between-group composition or regularisation-vs-gradient confounding. Whenever a model relies on $\ell_2$-shrunk subgroup/cohort parameters without measurement updates, audit the effective shrinkage prior against the shared baseline, mature cohorts, and classical priors.
- **Signed bias, maturity decomposition, naive benchmarks & fair constraint comparisons:** Always report signed bias (both mean per-unit ratio and exposure/volume-weighted aggregate bias $\sum(\hat{y}-y)/\sum y$, explicitly defined) alongside absolute errors (MAPE/MAE)—putting any material systematic bias in the **Abstract** and decomposing it by maturity/exposure bucket to identify its source. Whenever a model applies a post-hoc constraint or projection, report exact binding counts (cells and units, explaining cascading effects when bindings exceed raw violation counts) and add projected rows for competing baselines so coherence comparisons are fair. Benchmark calibration metrics against a simple naive predictor and include ground-truth reference rows on every holdout table.
- **Architecture-change cascade audit & assumption parity:** Whenever simplifying a flagship model (e.g., fixing a parameter to 0) or changing parameter-counting conventions, audit every downstream reference: (i) update technical terminology accurately (e.g., *state reset / re-anchoring* vs. *state-space filtering* if latent states receive no measurement update); (ii) align or explicitly document sibling/pooled models that retain the dropped parameter; (iii) re-verify raw parameter counts on **every** table row, not just the flagship; (iv) present assumption-free baseline metrics alongside any hindsight-tuned post-cutoff extrapolation overlay in the **Abstract**, repeating hindsight caveats in standalone paired-test sentences; and (v) acknowledge any training-objective "home advantage" when a model's loss directly targets an evaluation metric that baselines do not.
- **Uncertainty, tiny subgroups & complete table backing:** Pair headline medians/means with bootstrap 95% CIs (and cluster bootstrap when observations share entities/groups); for tiny subgroups ($n \le 10$), report min–max ranges or individual values rather than uninformative percentile-bootstrap CIs. Apply Holm–Bonferroni or Benjamini–Hochberg adjustment over the stated test family (disclosing any omitted metrics in the caption), and pair Wilcoxon tests with a Sign test or log-ratio test when errors are skewed. Every statistic quoted in the prose (sign-test $p$-values, subgroup metrics, hyperparameter grid winners) must appear in a table. Prefer direct outcome-sensitivity attribution (switching terms off) over arbitrary scaled parameter heuristics, and report raw parameter counts rather than uncomputed "effective degrees of freedom".
- **Baseline sanity, JIT timing & leakage checks:** Assert every learned baseline improves past initialisation (`best_step > 0`), guard against zero-variance/closed-tail division blow-ups, and never cite a broken baseline as evidence for your model—if a multi-head/joint baseline underperforms its classical counterpart on coherence or accuracy, audit its anchors and scaling first. Warm up JIT before timing comparisons. Split inductive holdouts by entity group (zero group overlap), distinguish transductive pooled fits from unseen-group zero-shot results, and report ground-truth violation/reference rates alongside model rates.
- **Standalone prose, exact domain terminology & verified citations:** Avoid promotional phrasing ("decisive breakthrough", "slashes", "every single", "clearly outperforming") and strip all referee-reply meta-commentary ("Fixing the X bug…", "Both fixed implementations", "the honest headline is", "we note candidly", "single unified evaluation pipeline…"), raw Markdown backticks, internal code identifiers, and `"Affiliation Placeholder"`. Keep abstracts concise (~200–250 words unless target venue guidelines specify otherwise). Separate post-cutoff extrapolation assumptions from learned in-sample parameters (never attribute an extrapolation gain to an in-sample term if $\tau=0$ hurts accuracy). Use precise domain terms (e.g., cells vs. lags; paid AvE vs. Merz–Wüthrich CDR; out-of-cohort vs. external validation) and verify exact citation venue/year/volume/series against primary publisher pages—never guess unconfirmed fields or attach external authors' names to custom model extensions.

## Build & Verification Steps

1. **Pre-compile syntax & prose lint:** Run the bundled linter:
   ```bash
   python3 ~/.agents/skills/arxiv-latex-paper/scripts/lint_tex.py --tex <paper>.tex --max-abstract-words 270
   ```
   Checks balanced `{}` braces (handling `\\{[`), matching `\begin`/`\end` environments, `\includegraphics` targets, `\ref`/`\cite` resolution, zero unescaped `\d%`, zero raw Markdown backticks (allowing LaTeX `` ``...'' ``), zero `"Affiliation Placeholder"` / referee-reply leftovers, zero stray U.S. spellings outside `\texttt`/bibliography, and abstract word count. Cross-check key table/text numbers against canonical source CSVs.
2. **Compile quietly with `tectonic`:**
   ```bash
   mkdir -p logs && (cd <paper_dir> && tectonic <paper>.tex) > logs/tectonic.log 2>&1 && echo "BUILD_OK" || { echo "BUILD_FAIL"; tail -n 40 logs/tectonic.log; exit 1; }
   ```
3. **Verify compiled PDF:** Re-run the linter with `--pdf <paper>.pdf` to check page count, file size, zero `??` unresolved references, zero raw backticks/placeholders, and clean paragraph endings via `pypdf`. Visually inspect any newly redesigned multi-panel figures (including print-legible axis labels and scale annotations) with `read_file`. Link both the `.tex` and `.pdf` in the final reply.
