---
name: julia-gamedev-physics-lab
description: >-
  Use native Julia and SciML as an offline physics calibration workbench and
  single source of truth for 2D/3D games. Use this skill whenever tuning game
  feel, generating typed physics_tuning.json configs from pure-stdlib Julia
  scripts, fitting vehicle, Pacejka tire, suspension, crest, or ragdoll bracing
  ODE models with SciML (OrdinaryDiffEqTsit5, ForwardDiff, Optimization), or
  running calibration scripts within Termux/Android RAM limits.
---

# Julia & SciML Game Physics Lab

Separate fast, reproducible runtime tuning from heavy inverse modelling so
every mass, impulse, drag coefficient, and risk-reward threshold traces back to
a calibrated physical model instead of scattered magic numbers.

## 1. Single-Source-of-Truth Principle

* **No Hardcoded Physics in Runtime Code:** Avoid scattering bone masses, drag
  coefficients, fracture thresholds, tire slip curves, launch speeds, or
  scoring rates across TypeScript/JavaScript modules.
* **Generated Typed Config:** Export every constant from Julia into
  `src/config/physics_tuning.json` and consume it through a strictly typed
  wrapper (e.g. `src/config/tuning.ts`). When gameplay feels too floaty, too
  slow, or too punishing, adjust the model or target metrics in Julia and
  regenerate the JSON rather than hot-patching runtime numbers.

## 2. Two-Tier Calibration Architecture

Splitting calibration into two tiers keeps routine verification instant while
still letting you run full SciML ODE optimisation when designing physics feel:

### Tier 1 — Fast Pure-Stdlib Gate (`scripts/physics_lab.jl`)
* **Zero Third-Party Dependencies:** Use only the Julia standard library so the
  script executes in ~1–2 seconds on Android Termux and desktop alike.
* **Role:** Include `scripts/sciml_calibrated.jl`, run lightweight analytical or
  fixed-step forward sanity checks (terminal downhill speed, crest clearance,
  stopping time, jump arc, risk-reward payout curve), print a compact summary
  table, and write deterministic `src/config/physics_tuning.json`.
* **Contract:** Every pull request or milestone runs `julia scripts/physics_lab.jl`
  as part of the mandatory build gate.

### Tier 2 — Offline SciML Inverse Design (`scripts/sciml_lab.jl`)
* **Isolated Environment:** Keep SciML packages inside a separate
  `physics_lab/` project so they never slow down Tier 1 or bloat the game's
  runtime repo.
* **Modular Packages Only:** Install targeted packages (`OrdinaryDiffEqTsit5`,
  `ForwardDiff`, `Optimization`, `OptimizationOptimJL`, `SciMLBase`)—never the
  full `DifferentialEquations.jl` meta-package, which easily exhausts mobile RAM
  during precompilation.
* **Role:** Formulate interpretable ODE models (for example, Pacejka lateral
  tire slip and speed-wobble decay, crest unweighting, or biomechanical
  spine/neck bracing and asphalt slide stop time) and fit parameters via
  box-constrained BFGS / L-BFGS to match realistic target observables.
* **Pure-Julia Output:** Emit fitted scalar constants to
  `scripts/sciml_calibrated.jl` so Tier 1 stays dependency-free and reproducible.

## 3. Termux / Low-RAM Execution & Offline Bootstrap

* **Bound Threads, Precompile Tasks & Heap:**
  ```bash
  JULIA_NUM_PRECOMPILE_TASKS=1 JULIA_NUM_THREADS=2 \
    julia --project=physics_lab --heap-size-hint=1500M scripts/sciml_lab.jl
  ```
* **Quiet `Pkg` Hygiene:** Redirect package installation/precompilation output
  to a log file (`io=open("logs/pkg.log", "w")`) rather than streaming progress
  bars to stdout.
* **Reuse Precompiled Manifests:** On Termux, avoid surprise 20+ minute online
  precompiles by copying a compatible sibling `Manifest.toml` (when one exists)
  and calling `Pkg.offline(true)` before adding modular packages.

## 4. Calibration Diagnostics & Sanity Checks

* **Guard Solver Health:** Inside every optimisation objective, verify
  `SciMLBase.successful_retcode(sol)` and reject `NaN` or `Inf` values (return
  a clean high penalty or abort with context) before computing loss.
* **Inspect Box-Bound Pinning:** After fitting, check whether any parameter
  slammed directly onto its lower or upper bound. A pinned parameter usually
  means the target observable is physically inconsistent with the chosen model
  (for example, asking soft caster wheels for race-slick lateral grip). Refine
  the target feel metrics or model structure instead of blindly widening bounds
  to unphysical values.
* **Print Compact Verification Metrics:** Log initial vs final loss, key fitted
  parameters with units, and simulated observables (e.g. peak lateral velocity,
  wobble decay factor, slide stopping time) so you can judge physical realism
  at a glance.

## 5. Verification Gate

Whenever modifying either calibration tier or the generated JSON schema:

```bash
julia scripts/physics_lab.jl
npx tsc --noEmit
npm run build
```

Confirm Tier 1 finishes in ~1–2 seconds with exit code `0`, printed physics
numbers look plausible, and TypeScript accepts the updated `physics_tuning.json`
schema with zero errors.
