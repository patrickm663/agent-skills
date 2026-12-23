---
name: julia-cold-gate
description: Run fresh cold-process Julia verification (ReTestItems or Pkg.test plus optional Aqua.test_all) with failure-only compact output before committing or finishing a task.
---

# Julia Cold Pre-Finish Verification Gate

Warm `Revise` sessions can hide missing `using` statements, stale struct redefinitions, or load-order bugs. Run this skill via your shell command tool (`run_command` / Bash) before declaring work complete on any `src/` or `Project.toml` edit.

## Command
```bash
julia --startup-file=no --project=. <skill_dir>/scripts/cold_gate.jl --aqua # cold-gate
```

### Options
- `--filter=<substring>`: Filter `@testitem` names when iterating on a cold subset.
- `--aqua`: Also run `Aqua.test_all(PkgModule)` (skips gracefully if `Aqua` is not installed).
- `--no-retest`: Force `Pkg.test()` even when `ReTestItems` is available.

## Output Contract
- Passing runs emit a 1-line `COLD_GATE [PASS]` summary and spill full logs to `${AGY_LOG_DIR:-${TMPDIR:-/tmp}}/agy-logs/cold-gate-*.log`.
- Failing runs print only the failure summary + last 25 relevant lines + the full log path.
- Note: `ReTestItems.runtests(@__DIR__)` scans `*_test.jl` / `*_tests.jl` files, not `runtests.jl` itself; place `@testitem` blocks in `test/*_test.jl` files (which must contain **only** `@testitem` and `@testsetup` calls—no top-level `using ReTestItems`), or omit a trailing `runtests(@__DIR__)` inside `test/runtests.jl`. Avoid naming standalone non-test scripts under `scripts/` with `*_test.jl` / `*_tests.jl`—or target `ReTestItems.runtests("test")` rather than `runtests(PkgModule)`—so `ReTestItems` does not scan unrelated scripts. Wrap stateful top-level loops in `let ... end` blocks during interactive `julia_eval` checks to avoid soft-scope `UndefVarError`.
