---
name: sciml-verify
description: Verify Julia SciML solver behaviour, tolerance sensitivity, loss gradients and mechanistic parameter fits. Use after changing differential equations, likelihoods, loss functions, pullbacks or solver settings.
---

# SciML numerical verification

Run in the target project. Resolve [scripts/verify_ad.jl](scripts/verify_ad.jl) beside this skill and include it using its absolute path. Use warm `julia_eval` with the absolute project directory when available, or run a standalone Julia driver in the project environment. If Julia or a required package is unavailable, provide the applicable checks as runnable code and mark their execution as pending.

- For a changed loss or AD path, compare the project's chosen backend with five-point central finite differences using representative finite parameter values. Hold seeds or noise realisations fixed for stochastic objectives, and probe more than one point if a flat or constrained region could mask errors. On large-magnitude losses ($|L| \gg 1$), small manual step sizes such as `1e-6` suffer floating-point cancellation; prefer `central_fdm(5, 1)` or a step near `1e-5`, and report the maximum absolute error alongside a relative error guarded by `max(abs(fd), 1e-3)`.
- Inspect successful solver return codes and finite states before interpreting trajectories. Compare solutions under tighter tolerances against an application-level error threshold and report the metric and tolerance. For stochastic or event-driven models, use comparable noise realisations and times or events. The helper's final-state comparison is a diagnostic. Compare intermediate states at common times when they matter.
- Export diagnostic plots with the project's headless plotting stack, such as CairoMakie. Save and inspect small PNGs.

```julia
include("/absolute/path/to/verify_ad.jl");
using DifferentiationInterface, FiniteDifferences, ForwardDiff
SciMLVerify.check_gradient(loss_fn, AutoForwardDiff(), theta0; rtol=1e-5, atol=1e-7)
SciMLVerify.check_sol(sol)
SciMLVerify.check_convergence(prob, Tsit5(); reltols=(1e-6, 1e-8))
```

Treat unsuccessful solves, nonfinite states or gradients, and failed gradient comparisons as failed checks. For new bounded or regularised mechanistic parameters, consult [the fitted-parameter audit](references/fitted-parameters.md).

When a learned neural or UDE term is distilled into a symbolic law (SINDy, STLSQ), verify both synthetic sparse-support recovery, confirming that irrelevant basis terms are zeroed out, and a closed-loop holdout refit with the distilled formula plugged back into the ODE or PDE, reporting its fidelity loss relative to the neural field.
