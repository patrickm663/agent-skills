---
name: julia-cold-gate
description: Run a fresh Julia package test process to check source, dependency or precompilation changes. Use for cold tests, ReTestItems, Pkg.test, Aqua, and issues that a warm Revise session can hide.
---

# Cold Julia package verification

From the package root, resolve [scripts/cold_gate.jl](scripts/cold_gate.jl) beside this skill and run it in a fresh Julia process. Prefer the repository's documented test entry point when it differs from the helper. If the project or Julia runtime is unavailable, provide the command and say which checks are pending.

```sh
julia --startup-file=no --project=. /absolute/path/to/cold_gate.jl  # cold-gate
```

The trailing `# cold-gate` marks the run as a deliberate cold process for the harness's shell guard.

- Add `--aqua` when Aqua checks are wanted and Aqua is available.
- Add `--filter=<substring>` to iterate on matching ReTestItems. Use an unfiltered run for a full package check.
- Add `--no-retest` to use `Pkg.test()` when the package uses its standard test runner.
- When `--aqua` fails `Compat bounds` on stdlibs, note that `Aqua.jl` checks `[compat]` entries for standard libraries listed in `[deps]` and `[extras]` (not only registered packages); add matching lower bounds (e.g., `"1.10"` alongside `julia = "1.10"`).
- `TestEnv.activate()` requires a named package (`name` and `uuid` in `Project.toml`) and fails with `TestEnvError("trying to activate test environment of an unnamed project")` on unnamed workspaces or when called inside `test/runtests.jl` under `Pkg.test()` (which activates a temporary unnamed environment). Never call `TestEnv.activate()` inside `test/runtests.jl`.

Use the exit status and `COLD_GATE` summary. A passing run prints one `COLD_GATE [PASS]` line; a failing run prints the failure summary, the last relevant lines and the full log path, under `$JULIA_SCIML_LOG_DIR` (default `julia-sciml-logs` in the system temporary folder). Report which suite ran and whether Aqua was run or skipped.

For ReTestItems, place `@testitem` declarations in files matching the project's test discovery convention, such as `test/*_test.jl`. Those files should contain only `@testitem` and `@testsetup` blocks, with no top-level `using ReTestItems`, and `test/runtests.jl` should not call `runtests(@__DIR__)` again. Keep standalone experiment scripts outside the scan: do not name scripts under `scripts/` `*_test.jl` or `*_tests.jl`. When checking stateful top-level loops in a warm `julia_eval` session, wrap them in `let ... end` to avoid soft-scope `UndefVarError`s.
