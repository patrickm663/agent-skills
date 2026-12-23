---
name: sciml-verify
description: Verify SciML models, AD gradients (DifferentiationInterface vs FiniteDifferences), solver retcode/tolerance convergence, and headless CairoMakie diagnostic PNG export.
---

# SciML Numerical & AD Verification

Use this skill after modifying ODE/SDE dynamics, likelihoods, loss functions, custom rrules/pullbacks, or solver configurations.

## Workflow
1. Load the verification helper in the warm `julia_eval` session:
   ```julia
   include("<skill_dir>/scripts/verify_ad.jl");
   ```
2. **Gradient verification (mandatory when touching loss/AD paths):**
   ```julia
   using DifferentiationInterface, FiniteDifferences, ForwardDiff # import at top level (Julia 1.12+ world-age requirement)
   SciMLVerify.check_gradient(loss_fn, AutoForwardDiff(), theta0; rtol=1e-5, atol=1e-7)
   ```
   On large-magnitude losses ($|L| \gg 1$), small manual step sizes (e.g., `1e-6`) can suffer float64 cancellation; prefer `FiniteDifferences.central_fdm(5, 1)` or `eps_h = 1e-5`, and report max absolute error alongside relative error guarded by `max(abs(fd), 1e-3)`.
3. **Solver health & tolerance convergence:**
   ```julia
   SciMLVerify.check_sol(sol)
   SciMLVerify.check_convergence(prob, Tsit5(); reltols=(1e-6, 1e-8))
   ```
4. **Visual sanity checks:** Save headless `CairoMakie` diagnostic plots to `.scratch/plots/<name>.png` (creating `.scratch/plots` if absent) and inspect the PNG directly rather than dumping arrays to stdout.
5. **Parameter identifiability, shrinkage-prior & post-hoc constraint audit:** When adding bounded or regularised mechanistic parameters, inspect fitted distributions against their initial value and regularisation centre and compute 1D refit profile loss $L(\theta_k)$ across **all individual units** (reporting exact per-unit minimum and monotonicity shares, not just sample examples or averages) to confirm genuine interior identifiability rather than a boundary minimum or regularisation-vs-gradient artefact. When relying on $\ell_2$-shrunk subgroup/cohort parameters, audit fitted sparse-cohort parameters against the shared baseline and mature cohorts, and decompose signed bias by maturity/exposure bucket. When applying any post-hoc positivity/monotonicity projection to discrete ODE rollouts, count and report exact binding rates (cells and trajectories, noting any forward cascading) to distinguish intrinsic dynamical invariance from post-hoc clamping. Always run pairwise correlation and 2D profile-likelihood (or conditional refit) checks directly on the **flagship pooled model**—not only on single-unit constant baselines—to catch collinear mechanisms (such as horizontal advection trading off against constant vertical drift). Log exact binding counts/shares for any hard parameter or state clamps (`min`, `max`, `clamp`).
6. **Closed-loop symbolic verification:** When distilling a learned neural/UDE term via SINDy/STLSQ, verify both synthetic sparse-support recovery (confirming irrelevant basis terms are zeroed out) and a closed-loop holdout refit with the distilled formula plugged back into the ODE/PDE to measure fidelity loss relative to the neural field.

## Hard Failure Conditions
- Non-successful `sol.retcode` (`!SciMLBase.successful_retcode(sol)`).
- Any `NaN` or `Inf` in state trajectories or gradients.
- Gradient `max_rel_err > rtol` (outside near-zero entries governed by `atol`).
