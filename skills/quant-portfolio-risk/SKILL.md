---
name: quant-portfolio-risk
description: >-
  Analyze portfolio performance, drawdowns, tail risk (VaR/CVaR), benchmark
  exposure, asset allocation, backtest validity, and Julia financial SDE Monte
  Carlo models. Use when evaluating holdings or return CSVs, sizing positions,
  checking backtest biases, or simulating GBM/Heston/jump-diffusion paths.
---

# Quantitative Portfolio, Risk & Financial SDEs

Evaluate portfolios, detect fragile backtests, and bridge quantitative risk analytics with Julia SciML stochastic models on Termux.

## Portfolio & Risk Analytics

Use [scripts/portfolio-metrics.py](./scripts/portfolio-metrics.py) on price or return CSVs (e.g. exported by `quant-market-research/scripts/fetch-market-data.py`):

- Single price series or weighted multi-asset portfolio:
  ```bash
  ~/.agents/skills/quant-portfolio-risk/scripts/portfolio-metrics.py \
    --prices ~/research/data/portfolio_prices.csv \
    --weights SPY=0.6,TLT=0.3,GLD=0.1 --benchmark SPY --rf 0.04
  ```
- Direct return series:
  ```bash
  ~/.agents/skills/quant-portfolio-risk/scripts/portfolio-metrics.py \
    --returns ~/research/data/strategy_returns.csv --rf 0.04 --json
  ```
- Quick offline sanity check:
  ```bash
  ~/.agents/skills/quant-portfolio-risk/scripts/portfolio-metrics.py --demo
  ```

Reported metrics include: CAGR, annualized volatility, Sharpe, Sortino, Calmar, max drawdown (with peak/trough/recovery dates), Historical VaR/CVaR (95% & 99%), Cornish-Fisher VaR(95%), skewness, excess kurtosis, win rate, and benchmark beta/alpha/correlation/information ratio.

## Allocation & Sizing Frameworks

1. **Equal-Weight / Inverse-Volatility**: Robust baseline when expected-return estimates are noisy.
2. **Minimum-Variance / Risk Parity (ERC)**: Equalize marginal risk contribution; shrink sample covariance before inverting (`Ledoit-Wolf` style shrinkage) to prevent extreme weights.
3. **Fractional Kelly Sizing**: Never run full Kelly on estimated mean/variance—use `0.25x`–`0.5x` Kelly and cap single-position weight.
4. **Rebalancing Hygiene**: Model turnover, bid-ask spread, and tax/fee drag before adopting frequent rebalance rules.

## Backtest & SDE Modeling Checklist

- Before trusting any strategy backtest, audit against [references/quant-pitfalls.md](./references/quant-pitfalls.md) (look-ahead bias, survivorship bias, overfitting/multiple-testing, transaction costs, walk-forward OOS validation).
- For path-dependent risk, option/payoff distributions, or stochastic volatility (GBM, Heston, Merton jump-diffusion), use the Julia SDE templates in [references/quant-pitfalls.md](./references/quant-pitfalls.md) and execute via `sciml-termux-workbench`'s `julia-sciml-run.sh`.

## Verification

- Verify CSV column alignment, date sorting, missing-data handling, and annualization factor (`252` daily, `52` weekly, `12` monthly).
- For Monte Carlo / SDE runs, verify martingale/expectation convergence (`E[S_T] ≈ S_0 * exp(r*T)`) before drawing risk conclusions.
