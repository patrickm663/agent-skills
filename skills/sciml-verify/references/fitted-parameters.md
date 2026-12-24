# Fitted-parameter audit

- Compare fitted values with their starting values, bounds and regularisation centres. For each affected parameter and individual unit, evaluate a one-dimensional profile loss by fixing that parameter at each grid point and refitting the remaining parameters. Report the evaluated grid or bounds, per-unit minimum locations and the exact shares of interior, boundary and monotone profiles. Use these checks to assess whether the fit supports local identification over the evaluated range.
- For L2-shrunk subgroup parameters, compare estimates for sparse cohorts with the common baseline and mature cohorts. Decompose signed bias by maturity or exposure bucket.
- If a rollout applies a positivity or monotonicity projection, report the number and fraction of binding cells and trajectories, including any downstream effects from a prior projection.
- Run pairwise parameter correlations and two-dimensional profile-likelihood (or conditional refit) checks on the flagship pooled model itself, not only on single-unit constant baselines, to catch collinear mechanisms such as horizontal advection trading off against constant vertical drift.
- Log exact binding counts and shares for every hard parameter or state clamp (`min`, `max`, `clamp`), so that intrinsic behaviour can be told apart from clamping.
