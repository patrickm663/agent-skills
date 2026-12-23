---
name: quant-market-research
description: >-
  Conduct fundamental equity, ETF, and macro investment research on Termux using
  public market/FRED/SEC EDGAR data, local 10-K/10-Q PDF parsing, valuation
  frameworks, and structured memo templates. Use when analyzing a stock, ETF,
  macro indicator, or building an investment thesis memo.
---

# Quant & Fundamental Market Research

Perform disciplined, source-backed equity, ETF, and macro research on Termux without paid APIs using [scripts/fetch-market-data.py](./scripts/fetch-market-data.py) and [references/investment-memo-template.md](./references/investment-memo-template.md).

## Epistemic & Data Hygiene Rules

- **Timestamp every figure**: State the exact UTC retrieval time and reporting period (e.g., `FY2025`, `TTM as of 2026-Q3`, `spot quote at 2026-11-27T20:00Z`).
- **Never fabricate numbers**: Separate **Reported Facts** (from SEC filings, FRED, or live quotes) from **Analyst Assumptions / Model Outputs** (WACC, terminal growth, forward multiples).
- **Flag data limits clearly**: If a public endpoint rate-limits or lacks fundamental breakdown, say so and cross-check via SEC EDGAR (`sec-facts`), downloaded 10-K/10-Q PDFs (via `pypdf`), or web search.

## Standard Research Workflow

1. **Pull baseline market & macro data**:
   - Spot & recent price action: `./scripts/fetch-market-data.py quote AAPL`
   - Historical OHLCV CSV (for `quant-portfolio-risk` or Julia scripts): `./scripts/fetch-market-data.py history AAPL --range 2y --out ~/research/data/AAPL.csv`
   - Macro series from FRED (e.g., `DGS10`, `FEDFUNDS`, `CPIAUCSL`, `UNRATE`): `./scripts/fetch-market-data.py fred DGS10 --tail 12`
   - SEC XBRL fundamentals (requires a real contact User-Agent per SEC policy): `./scripts/fetch-market-data.py sec-facts AAPL --user-agent "ResearchUser user@example.com" --out ~/research/data/AAPL_sec.json`
2. **Parse local filings / earnings decks**:
   - For downloaded 10-K/10-Q/investor PDFs in `~/storage/downloads`, use `paper-to-sciml-impl`'s `extract-pdf.py` (`info`, `search`, `pages`) to inspect exact revenue segments, debt maturities, share counts, and cash flow statements.
3. **Evaluate across 5 pillars**:
   - **Business & Moat**: Unit economics, pricing power, switching costs, customer concentration.
   - **Financial Quality**: Revenue growth, gross/operating/FCF margins, ROIC vs WACC, net debt/EBITDA, SBC & share dilution.
   - **Valuation Triad**:
     1. Relative multiples vs peers & own 5-year history.
     2. **Reverse DCF**: What FCF growth/margin is the current market price implying?
     3. **Bull / Base / Bear DCF** with a 2D sensitivity grid (WACC × terminal growth or exit multiple).
   - **Catalysts & Milestones**: Falsifiable operational checkpoints over 6–24 months.
   - **Bear-Case Pre-Mortem**: Concrete thesis-breaking failure modes.
4. **Write memo**:
   - Format using [references/investment-memo-template.md](./references/investment-memo-template.md) and save to `~/research/memos/<TICKER>-YYYY-MM-DD.md` (or `~/storage/shared/Ams_vault/` when asked for Obsidian-ready notes).

## Verification

- Verify generated CSV/JSON files exist and are non-empty, and verify every DCF/sensitivity table arithmetic check in Python before presenting conclusions.
