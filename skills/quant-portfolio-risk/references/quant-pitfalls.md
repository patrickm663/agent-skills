# Quant Backtest Pitfalls & Julia Financial SDE Templates

## Backtest Bias Audit Checklist

1. **Look-ahead bias**: Signals at time `t` must only use data available at or before `t` (lag fundamentals by filing date, not fiscal period end; execute trades at `t+1` open/close).
2. **Survivorship bias**: Historical universes that exclude delisted or bankrupt tickers artificially inflate returns and understate tail drawdowns.
3. **Data snooping / multiple testing**: Tuning thresholds over dozens of indicators without an untouched out-of-sample (OOS) window or walk-forward split fits noise.
4. **Transaction costs & slippage**: Always test sensitivity to realistic round-trip bps (commission + spread + impact), especially for high-turnover strategies.
5. **Corporate actions**: Use dividend- and split-adjusted prices (`adjclose`) for total-return calculations.

---

## Julia Financial SDE Templates (Use with `StochasticDiffEq`)

### 1. Geometric Brownian Motion (GBM)

```julia
using StochasticDiffEq

# dS = mu * S * dt + sigma * S * dW
f_gbm(u, p, t) = p.mu * u
g_gbm(u, p, t) = p.sigma * u

p = (mu = 0.08, sigma = 0.20)
prob = SDEProblem(f_gbm, g_gbm, 100.0, (0.0, 1.0), p)
sol = solve(prob, SRIW1(); dt = 1 / 252)
```

### 2. Heston Stochastic Volatility (Correlated 2D SDE)

```julia
using StochasticDiffEq

function heston_drift!(du, u, p, t)
    S, v = u
    v_pos = max(v, 0.0) # Full truncation safeguard
    du[1] = p.r * S
    du[2] = p.kappa * (p.theta - v_pos)
end

function heston_diff!(du, u, p, t)
    S, v = u
    sqv = sqrt(max(v, 0.0))
    # 2x2 noise matrix with correlation rho
    du[1, 1] = sqv * S
    du[1, 2] = 0.0
    du[2, 1] = p.xi * p.rho * sqv
    du[2, 2] = p.xi * sqrt(1.0 - p.rho^2) * sqv
end

p = (r = 0.04, kappa = 2.0, theta = 0.04, xi = 0.4, rho = -0.7)
prob = SDEProblem(heston_drift!, heston_diff!, [100.0, 0.04], (0.0, 1.0), p;
                  noise_rate_prototype = zeros(2, 2))
sol = solve(prob, EM(); dt = 1 / 252)
```
