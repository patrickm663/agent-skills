---
name: sciml-termux-workbench
description: >-
  Run and optimize Julia SciML modeling workflows (ODEs, stiff ODEs, SDEs, DAEs,
  Universal Differential Equations, PINNs, SINDy) on Termux/Android within mobile
  RAM and CPU budgets. Use when setting up Julia SciML projects, picking modular
  solvers or AD backends, avoiding precompilation OOM kills, or debugging SciML
  performance on this phone.
---

# SciML Termux Workbench

Run Julia Scientific Machine Learning workflows cleanly on Termux (`aarch64`, ~7.5 GiB RAM). Always invoke Julia through `$HOME/.local/bin/julia` (or the wrapper script) and keep workspaces under `~/research/<topic>/` (with optional markdown notes exported to `~/storage/shared/Ams_vault/`).

## Mobile RAM & Precompilation Rules

1. **Never install the full `DifferentialEquations.jl` meta-package** on Termux—precompilation often exhausts memory. Use modular sub-packages instead:
   - Non-stiff ODEs: `OrdinaryDiffEqTsit5`, `OrdinaryDiffEqVerner`
   - Stiff ODEs / DAEs: `OrdinaryDiffEqRosenbrock`, `OrdinaryDiffEqBDF`, `OrdinaryDiffEqSDIRK`
   - SDEs: `StochasticDiffEq`
   - Symbolic / Acausal: `ModelingToolkit`
   - Neural / UDEs: `Lux`, `ComponentArrays`, `SciMLSensitivity`, `Optimization`, `OptimizationOptimisers`, `OptimizationOptimJL`, `Random`
   - SINDy / Equation Discovery: `DataDrivenDiffEq`
   - Automatic Differentiation: `ForwardDiff`, `Zygote`, `Enzyme` (see [references/sciml-solver-matrix.md](./references/sciml-solver-matrix.md))
2. **Use per-project environments** (`--project=.`) rather than bloating `~/.julia/environments/v1.13`.
3. **Run via [scripts/julia-sciml-run.sh](./scripts/julia-sciml-run.sh)** so `JULIA_NUM_PRECOMPILE_TASKS=1`, `JULIA_NUM_THREADS=2`, `OPENBLAS_NUM_THREADS=1`, `JULIA_IMAGE_THREADS=2`, `MALLOC_ARENA_MAX=2`, `--gcthreads=2,0`, and `--heap-size-hint=1500M` are enforced automatically (matching `~/.local/bin/julia`). Use `--big-cores` for 2-thread latency-sensitive jobs (pins to the two 2.2 GHz cores), `--cpus <mask>` for explicit affinity, or `--compile-min` for one-shot `Pkg`/orchestration scripts. Warm MCP sessions share one per-project daemon across conversations and subagents on Termux (`JULIA_MCP_SHARED_DAEMON=1`; inspect/stop with `julia_mcp_server.py --daemon-status` / `--daemon-stop`), pin 1–2 thread workers to big cores (`JULIA_MCP_BIG_CORES`), shrink idle RSS via `GC.gc(true)` + glibc `malloc_trim(0)`, and use a tighter `1200M` heap hint.
4. **Android `LuxLib` (`uv_cpu_info` EACCES) workaround**:
   - Upstream `LuxLib/src/traits.jl` calls `Sys.cpu_info()` at module load time, which throws `IOError: uv_cpu_info: permission denied (EACCES)` under Android SELinux.
   - Use `python3 ~/research/JuliaTermux/luxlib/apply_luxlib.py <cached-luxlib-dir> --versioned` to create standalone patched copies at `~/.julia/dev/LuxLib-<version>` (with `Sys.cpu_info()` wrapped in `try ... catch; "unknown"; end` and the upstream monorepo `[sources]` block removed), alongside the legacy `~/.julia/dev/LuxLib` path.
   - If a project requires `Lux`, run `Pkg.offline(true)` then `Pkg.develop(path=expanduser("~/.julia/dev/LuxLib-<version>"))` (or `~/.julia/dev/LuxLib` for existing projects) **before** `Pkg.add("Lux")` to reuse cached precompiles.
   - For compact UDEs (`< ~100` params), prefer a pure-Julia `ComponentArray` MLP (`W2 * tanh.(W1 * x .+ b1) .+ b2`) to skip `LuxLib` overhead entirely and keep `ForwardDiff` fast.
   - For pooled multi-trajectory `Lux.jl` UDEs (~200–350 shared params) without `Zygote`, use a vectorized fixed-step RK4 unroll differentiated with `ForwardDiff` and verify trajectory agreement against adaptive `OrdinaryDiffEqTsit5` (`< 1e-4`).
   - **Block-separable pooled-UDE gradient pattern:** When a pooled model couples a small shared neural field ($p_{\text{shared}} \lesssim 40$) with $C$ independent unit-level scalar blocks ($p_{\text{unit}} \approx 4$), precompute the shared field once on all fixed-step RK4 stage grid nodes (e.g., quarter-year nodes for `n_sub = 2`, $\Delta t = 0.50$), differentiate shared weights in one chunked `ForwardDiff` pass, and accumulate unit gradients in $C$ tiny isolated passes with zero redundant MLP evaluations. Verify the factored gradient against full finite differences (`< 1e-6`).
5. **Avoid surprise 20+ min precompiles**:
   - Before running online `Pkg.add`, check `~/.julia/compiled/v1.13/` and existing sibling `Manifest.toml` files under `~/research/`. Prefer copying a compatible `Manifest.toml` or using `Pkg.offline(true)` when bootstrapping a new project.
   - Prefer pure-Julia CSV parsing + `python3`/`matplotlib` headless PNGs (`matplotlib.use("Agg")`) over adding `CSV`, `DataFrames`, or `CairoMakie` unless explicitly needed. For CAS/actuarial datasets, see [references/actuarial-datasets.md](./references/actuarial-datasets.md).
   - To speed up repeated cold-gate and MCP cold starts on Julia 1.13, prefer a small `PrecompileTools.jl` `@compile_workload` in project packages (producing native package images) over `PackageCompiler.jl`, which is slow and fragile under Termux glibc. Periodically run `julia --compile=min --startup-file=no ~/.agents/julia-sciml/scripts/quiet_pkg.jl gc` and check depot size (`python3 -B ~/research/JuliaTermux/scripts/doctor.py --check-depot`) to keep flash usage lean.
6. **Two-repo boundary & `JuliaTermux` helpers (`~/research/JuliaTermux`):**
   - `~/research/JuliaTermux` holds Termux host defaults, canonical diffs (`patches/agent-skills/01..05`), and verification scripts; keep `~/.agents` patches gated behind env vars or Termux checks so Arch Linux stays neutral.
   - Scaffold new projects offline-first via `python3 -B ~/research/JuliaTermux/scripts/new_project.py <dir> --deps <...>` (`PrecompileTools` + `ReTestItems` + local manifest reuse) instead of running slow online `Pkg.add`.
   - Run `python3 -B ~/research/JuliaTermux/scripts/doctor.py --probe-julia --check-depot` to verify launcher defaults, patches, `LuxLib`, RAM, depot breakdown, and reusable local manifests.
   - For non-`LuxLib` `Sys.cpu_info()` `EACCES` errors, zero-TTFX CSV/NumPy I/O (`FastCSV.jl`, `FastNPY.jl`), `libtermux_mem.so`, or `aarch64-linux-gnu` C/C++ compilation (`zig-glibc-cc`/`c++`), see [references/termux-zig-and-shims.md](./references/termux-zig-and-shims.md).

## Standard Workflow

1. **Initialize project**:
   - Create `~/research/<topic>/` and add only the modular packages needed for the model.
   - Precompile in a bounded shell with `./scripts/julia-sciml-run.sh --project ~/research/<topic> --wake-lock --eval 'using Pkg; Pkg.precompile()'`.
2. **Select solver & AD backend**:
   - Check [references/sciml-solver-matrix.md](./references/sciml-solver-matrix.md) for solver matching (`Tsit5` → `TRBDF2`/`Rodas5P` → `EM`/`SRI1W1`) and AD backend selection (`ForwardDiff` for `< ~100` params, `Zygote`/`Enzyme` + `ComponentArrays` for larger UDEs).
3. **Build UDEs / Neural ODEs with two-stage training**:
   - Use `Lux.jl` (explicit parameters `ps` + state `st`) wrapped in `ComponentArray(ps)` for clean `SciMLSensitivity` / `Optimization.jl` integration.
   - Stage 1: `OptimizationOptimisers.Adam(0.01)` to escape poor local minima.
   - Stage 2: `OptimizationOptimJL.BFGS()` / `LBFGS()` from Stage 1's solution for tight convergence.
4. **Profile & prevent allocations**:
   - Use in-place `f!(du, u, p, t)` forms for ODE/SDE RHS functions.
   - Check type stability (`@code_warntype`) and avoid global variables inside `solve` loops.
5. **Export headless plots for Android**:
   - Save figures as PNG/SVG (e.g., `CairoMakie` or `Plots` with `GR` headless `GKSwstype="100"`) into `~/research/<topic>/plots/` or `~/storage/shared/` and verify file creation.

### Common Pitfalls to Avoid

- **Holdout `tspan` anchoring:** Always start `tspan` at the timestamp of the initial state `u0` (e.g., `(0.0, Float64(saveat[end]))`), never `(saveat[1], saveat[end])`, or forecast rollouts will silently re-anchor `u0` to the start of the holdout window.
- **Synthetic-twin `reg_nn` calibration:** Always calibrate neural weight-decay penalties (`reg_nn`) on a noisy synthetic twin before fitting real data; excessive $\ell_2$ regularisation collapses UDE residuals to zero (constant baseline behaviour).
- **Termux temp paths & GitHub inspection:** Termux does not provide `/tmp`; always use `$TMPDIR`. To inspect remote GitHub repository trees without hitting REST API rate limits, use `git clone -q --depth=1 --filter=blob:none --no-checkout <url> "$TMPDIR/<repo>"` followed by `git ls-tree`.
- **`Optim.jl` v2.3+ gradients without `NLSolversBase`:** `Optim.only_fg!` is not exported in `Optim` v2.3; pass `(loss, g!, x0, Optim.LBFGS(), opts)` directly with `DifferentiationInterface.gradient!(loss, G, backend, x)` inside `g!(G, x)`.
- **`Literate.jl` + `Documenter.jl` v1.20 local builds:** `#src` lines are stripped *before* `execute=true` runs, so do not mark SVG/asset `write(...)` calls with `#src` (end the block with `nothing` instead). Declare every package imported directly by `docs/src/*.jl` in `docs/Project.toml`, pass `remotes = nothing` to `makedocs(...)` when building outside a git repository with a remote, and set `repolink = "https://github.com/<owner>/<repo>"` in `Documenter.HTML(...)` to silence the navbar URL warning. For GitHub Pages, set branch `gh-pages` to **`/ (root)`** (never `/docs`, which fails in Jekyll with `dir_chdir0 - /github/workspace/docs`).
- **`Turing` v0.49 / `AdvancedVI` v0.7 / AD backend traps:**
  - `Turing.sample` returns `FlexiChains.VNChain` by default; pass `chain_type=MCMCChains.Chains` when `MCMCChains` diagnostics or indexing are needed.
  - `Turing.vi` returns a `Turing.Variational.VIResult` struct (`res.q`, `res.info`, `res.state`, `res.ldf`), not a 3-tuple, and requires **both** `adtype=ad` and `algorithm=KLMinRepGradProxDescent(ad; ...)` (otherwise `adtype` silently defaults to `AutoForwardDiff()`).
  - `AdvancedVI` v0.7 rejects `AutoReverseDiff(; compile=true)` with `ArgumentError` because compiled tapes freeze `Ref(aux)` context values; use `compile=false` or `AutoMooncake()` for VI.
  - `DifferentiationInterface.prepare_gradient` with `DI.Constant(...)` can defeat `AutoReverseDiff(; compile=true)` tape reuse (use `LogDensityProblemsAD.ADgradient` directly when benchmarking compiled tapes), and unpatched `ADTypes.AutoTracker()` fails under `DI` (`TrackedMatrix` wrapping, `SubArray` backprop, 0-arg `getindex`, `diag`, `BernoulliLogit.(η)`); use `PatchedAutoTracker()` from `patrickm663/TrackerTuringPatch` if `Tracker` is required across `Turing` and `AdvancedVI`.
- **`Lux.jl` + `ComponentArrays.jl` BNN & `Aqua` traps:**
  - Use `ComponentArray{Float64}(ps0)` (curly braces, not `ComponentArray(Float64, ps0)`), and store `dim::Int = length(ca0)` explicitly rather than calling `length(getaxes(ca0)[1])` (no `length` method on `ComponentArrays.Axis`).
  - For `Float64` `Lux.LSTMCell` BNNs, pass explicit `Float64` initialisers (`init_state=zeros64_init, init_memory=zeros64_init`) instead of the default `zeros32`.
  - When running `Turing.vi` on `tanh` BNNs, pass `scale=Diagonal(fill(0.2, dim))` so initial samples do not saturate activations (default unit scale can stall accuracy near chance).
  - When using the local `~/.julia/dev/LuxLib` Android patch in a package repo, still declare `LuxLib = "1.16.0"` under `[compat]` so `Aqua.test_deps_compat` passes.
  - `Mooncake@0.5.82` works on `Lux.Dense` MLPs and `Lux.Recurrence(LSTMCell)` but fails on `Lux.Conv` (`No rrule!! available for foreigncall` in `NNlib.conv`); see [references/sciml-solver-matrix.md](./references/sciml-solver-matrix.md) for the full `Turing`/`Lux` AD backend matrix.
- **Cost-gating & checkpointing long mobile benchmarks:** Measure raw gradient latency first and apply the same latency gate (e.g. skip `ForwardDiff` when `> 10 ms/grad`) consistently across **all** iterative workflows (both NUTS *and* VI, not just NUTS), while keeping `ForwardDiff` in 1-eval gradient verification and short raw `Chairmarks` timings. Flush CSV/Markdown outputs after each completed regime or architecture rather than only at script exit so a mid-run cancellation or crash never discards finished results.
- **`--compile=min` vs `llvmcall` packages:** `Pkg.instantiate()` / precompilation fails with `LoadError: llvmcall requires the compiler` on packages that use `llvmcall` (such as `CSV.jl 1.3.0`) when Julia runs with `--compile=min` (or `julia-sciml-run.sh --compile-min`). Omit `--compile=min` when instantiating or precompiling environments containing `llvmcall`-based dependencies.

## Verification

- Always execute scripts with `./scripts/julia-sciml-run.sh --project <dir> <script.jl>` and check reported wall time and exit code.
- Pass `--wake-lock` for any `julia-sciml-run.sh` run expected to take more than about 10 minutes (or any package install/AD compilation). Android's `termux-wake-lock` is a single global lock, so both `julia-sciml-run.sh` and the bundled `julia_mcp_server.py` share a PID lock directory (`$TMPDIR/termux-wake-lock.pids/`) and only run `termux-wake-unlock` when zero live PIDs remain (preventing one exiting job from throttling another). On Termux, always hold `termux-wake-lock` around any warm `julia_eval` MCP call (automatic in the bundled server, explicit otherwise).
- For sensitivity/UDE models, verify gradient finiteness against finite differences on a small toy horizon before running full training with `--wake-lock`.
