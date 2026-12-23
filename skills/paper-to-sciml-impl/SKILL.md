---
name: paper-to-sciml-impl
description: >-
  Extract mathematical formulations from arXiv papers or local PDFs using pypdf
  and turn them into structured research notes and minimal, verified SciML or
  quantitative prototypes. Use when the user supplies an arXiv ID/URL, a local
  PDF in Downloads/shared storage, or asks to implement equations from a paper.
---

# Paper to SciML Implementation

Distill academic papers (SciML, physics-informed ML, quant finance, econometrics) into clean equations and working Termux-sized code using [scripts/extract-pdf.py](./scripts/extract-pdf.py) (backed by your installed `pypdf`).

## 4-Stage Pipeline

### Stage 1: Targeted Extraction (Avoid Context Bloat)
1. For arXiv IDs/URLs, inspect metadata and abstract first:
   ```bash
   ~/.agents/skills/paper-to-sciml-impl/scripts/extract-pdf.py arxiv 2001.04385
   ```
   Download the PDF into `~/research/papers/` only when full equations/algorithms are needed (`--download-pdf --out ~/research/papers`).
2. For local PDFs (e.g., `~/storage/downloads/*.pdf`), inspect page count and outline first:
   ```bash
   ~/.agents/skills/paper-to-sciml-impl/scripts/extract-pdf.py info path/to/paper.pdf
   ```
3. Pull only relevant page ranges or search for keywords (`Algorithm`, `Theorem`, `Loss`, `Hyperparameter`, `Boundary`):
   ```bash
   ~/.agents/skills/paper-to-sciml-impl/scripts/extract-pdf.py search paper.pdf "Algorithm" --ignore-case
   ~/.agents/skills/paper-to-sciml-impl/scripts/extract-pdf.py pages paper.pdf --range 3-6 --max-chars 25000
   ```

### Stage 2: Mathematical Distillation
Write a structured summary (saved to `~/research/notes/<slug>.md` or `~/storage/shared/Ams_vault/` if requested):
- **Problem & Governing Equations**: State variable definitions, units/domains, ODE/PDE/SDE, boundary/initial conditions, and exact loss terms.
- **Assumptions & Limitations**: Regularity, data noise, conservation properties, scaling bottlenecks.
- **Algorithm Pseudocode & Hyperparameters**: Exact solver, discretization, network architecture, optimizer schedule, and seeds reported in the paper.

### Stage 3: Minimal Mobile Benchmark (`< 30s`)
- Build a **1D/2D synthetic sanity test** first (e.g., known analytic solution or Lotka-Volterra / Black-Scholes toy case) rather than reproducing a 10-GPU experiment verbatim.
- Verify:
  1. Forward model matches analytic or reference invariants (conservation, positivity, boundary residuals).
  2. AD gradients match finite differences on a tiny step/batch.
  3. Runtime and RAM fit mobile limits (use `sciml-termux-workbench`'s `julia-sciml-run.sh`).

### Stage 4: Escalate to Full Prototype or Pluto Notebook
- Once the toy benchmark passes, parameterize the full problem script under `~/research/<topic>/`, log runs via `quant-sciml-experiments`, or scaffold an interactive `Pluto.jl` notebook via `pluto-mobile-lab`.

## Verification

- Always verify extracted equations against the exact page numbers read from `extract-pdf.py` (never guess missing exponents or signs from broken PDF ligatures—call out unreadable math explicitly).
- Run the toy benchmark script end-to-end and report observed residuals/runtime.
