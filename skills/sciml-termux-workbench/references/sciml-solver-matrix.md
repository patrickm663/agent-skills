# SciML Modular Package & Solver Reference (Termux Mobile)

## Lean Package Selection (Avoid Full `DifferentialEquations.jl`)

| Goal | Recommended Lean Packages | Avoid on Mobile |
| :--- | :--- | :--- |
| Non-stiff ODEs | `OrdinaryDiffEqTsit5`, `OrdinaryDiffEqVerner` | `DifferentialEquations` |
| Stiff ODEs / DAEs | `OrdinaryDiffEqRosenbrock`, `OrdinaryDiffEqBDF`, `OrdinaryDiffEqSDIRK` | `DifferentialEquations` |
| SDEs (Finance / Noise) | `StochasticDiffEq` | `DifferentialEquations` |
| Symbolic / Acausal | `ModelingToolkit` | Heavy full-ecosystem bundles |
| Neural ODE / UDE | `Lux`, `ComponentArrays`, `SciMLSensitivity`, `Optimization`, `OptimizationOptimisers`, `OptimizationOptimJL` | `Flux` (implicit global params) |
| Equation Discovery | `DataDrivenDiffEq`, `DataDrivenSparse` | — |

## Solver Selection Matrix

| Problem Type | Characteristics | Recommended Solver(s) | Notes |
| :--- | :--- | :--- | :--- |
| Non-stiff ODE | Smooth, moderate tolerances (`1e-6`) | `Tsit5()` | Default first choice |
| High-accuracy ODE | Tight tolerances (`1e-9`–`1e-12`) | `Vern7()`, `Vern9()` | Pair with `Float64` |
| Mildly / moderately stiff | Small-to-medium systems (`< 50` states) | `Rodas5P()`, `TRBDF2()` | `Rodas5P` handles `autodiff=true` well |
| Very stiff / large | Larger Jacobians or DAE index-1 | `FBDF()`, `QNDF()`, `KenCarp47()` | Supply sparsity/Jacobian if large |
| Mass-matrix DAE | `M * du = f(u, p, t)` | `Rodas5P()`, `FBDF()` | Define `ODEFunction(f!; mass_matrix=M)` |
| Non-stiff SDE (Ito) | Diagonal or scalar noise | `SRIW1()`, `SOSRI()` | Use `EM()` only for quick validation |
| General / non-diag SDE | Correlated noise (e.g. Heston) | `EM(false)` or `LambaEM()` | `dt` must be small enough for stability |

## Automatic Differentiation (AD) Backend Guide

| Parameter Count | Structure | Best Backend / Sensealg |
| :--- | :--- | :--- |
| `<= 50–100` | Forward-mode friendly | `ForwardDiff` (`Optimization.AutoForwardDiff()` or `ForwardDiffSensitivity()`) |
| `> 100` (UDEs / NNs) | Pure Julia + `Lux` + `ComponentArrays` | `Zygote` (`AutoZygote()`) + `InterpolatingAdjoint(autojacvec=ReverseDiffVJP(true))` or `GaussAdjoint` |
| High-perf / mutation | Tight loops, in-place kernels | `Enzyme` (`AutoEnzyme()`), verify Termux `aarch64` compatibility on a small test first |

### Bayesian (`Turing` / `AdvancedHMC` / `AdvancedVI`) & `Lux` BNN AD Matrix

| Backend | `AdvHMC` / `Turing` NUTS | `AdvancedVI` / `Turing.vi` | `Lux` Architectures Verified | Notes |
| :--- | :---: | :---: | :--- | :--- |
| `ForwardDiff` | Small `D` (`≲ 100`) | Small `D` (`≲ 100`) | MLP, CNN, LSTM | Ground-truth grad check; skip iterative NUTS/VI when raw grad `> 10 ms/grad` |
| `ReverseDiff (compiled)` | Fastest (static flow) | Unsupported (`ArgumentError`) | MLP, CNN, LSTM | Compiled tapes freeze `Ref(aux)` in `AdvancedVI` v0.7 |
| `ReverseDiff (tape)` | Supported | Supported | MLP, CNN, LSTM | Reliable fallback for VI and NUTS |
| `Mooncake` | MLP, LSTM | MLP, LSTM | MLP, LSTM (not CNN) | `Mooncake@0.5.82` fails on `Lux.Conv` (`No rrule!!` for `NNlib.conv` `foreigncall`) |
| `Zygote` | Fast on CNN/LSTM/MLP | Unsupported (`Mutating arrays`) | MLP, CNN, LSTM | Strong NUTS option; cannot run `AdvancedVI` v0.7 |
| `PatchedAutoTracker` | Supported | Fast on CNN/MLP | MLP, CNN, LSTM | Via `patrickm663/TrackerTuringPatch`; matches/beats `ReverseDiff (tape)` on BNN VI |

## Mobile RAM & Precompilation Troubleshooting

- **OOM kill (exit 137) during `Pkg.precompile()`**:
  - Run with `JULIA_NUM_PRECOMPILE_TASKS=1` and `--heap-size-hint=1200M`.
  - Split `Pkg.add` into 2–3 smaller batches rather than resolving 15 packages at once.
- **Slow first plot / TTFX**:
  - Prefer `CairoMakie` or `Plots` (GR) only when exporting figures; keep pure numerical benchmark scripts plot-free and pass `--plot` only when needed.
- **SSL certificate errors in Julia `Pkg`**:
  - Always use `$HOME/.local/bin/julia`, which sets `JULIA_SSL_CA_ROOTS_PATH=/data/data/com.termux/files/usr/etc/tls/cert.pem` and unsets `LD_PRELOAD` / `LD_LIBRARY_PATH`.
