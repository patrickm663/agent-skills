---
name: quant-sciml-experiments
description: >-
  Track SciML training runs and quantitative backtests in a lightweight local
  JSONL log, maintain structured investment watchlists and thesis triggers, and
  generate mobile-friendly research digests. Use when logging/comparing model
  runs, updating a ticker watchlist, or generating periodic research summaries.
---

# Quant & SciML Experiments and Watchlists

Zero-bloat experiment tracking, investment watchlist management, and research digest generation tailored for Termux (`~/research/` or `~/storage/shared/Ams_vault/`).

## 1. Local Experiment Tracking

Use [scripts/exp-log.py](./scripts/exp-log.py) to keep a reproducible ledger (`runs.jsonl`) of SciML models (ODE/UDE/PINN losses, solvers, seeds, wall time) and quant backtests (Sharpe, CAGR, max drawdown, turnover):

- **Initialize**:
  ```bash
  ~/.agents/skills/quant-sciml-experiments/scripts/exp-log.py --dir ~/research/experiments init
  ```
- **Log a run**:
  ```bash
  ~/.agents/skills/quant-sciml-experiments/scripts/exp-log.py --dir ~/research/experiments log \
    --name ude-lotka-adam-bfgs --kind sciml --seed 42 \
    --params solver=Tsit5 lr=0.01 hidden=16 --metrics loss=1.4e-4 runtime_s=12.3 \
    --tags ude,baseline --notes "Stage-2 BFGS converged cleanly"
  ```
- **Compare & pick best**:
  ```bash
  ~/.agents/skills/quant-sciml-experiments/scripts/exp-log.py --dir ~/research/experiments compare --kind sciml --sort loss --asc
  ~/.agents/skills/quant-sciml-experiments/scripts/exp-log.py --dir ~/research/experiments best --metric sharpe --kind quant --desc
  ~/.agents/skills/quant-sciml-experiments/scripts/exp-log.py --dir ~/research/experiments export-csv --out ~/research/experiments/summary.csv
  ```

## 2. Investment Watchlist & Thesis Tracker

Keep watchlists in a concise markdown or JSON file (`~/research/watchlist.md` or `~/storage/shared/Ams_vault/watchlist.md`) tracking:
- **Ticker / Asset** & last verified price + UTC date
- **Core Thesis** (1–2 lines)
- **Actionable Triggers**: Entry price/multiple, trim level, and thesis-invalidation trigger
- **Next Checkpoint**: Upcoming earnings or macro release date

## 3. Research Digests & Optional Phone Automation

- Summarize recent experiment winners + watchlist movements into clean markdown digests suitable for reading in Obsidian (`Ams_vault`) or terminal.
- When the user wants scheduled updates or 1-tap triggers:
  - Suggest `/schedule` for recurring in-session checks, or
  - Help set up a `Termux:Widget` script in `~/.shortcuts/` (only when explicitly requested) that runs a digest or `exp-log.py compare` inside Termux.

## Verification

- After logging runs, check `exp-log.py compare` or `export-csv` to confirm numeric metrics parsed cleanly and git commit hash (if inside a repo) was captured.
