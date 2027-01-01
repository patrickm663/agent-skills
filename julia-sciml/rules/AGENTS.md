# Julia & SciML Engineering Rules

## Execution & Warm Session Discipline
- Use the persistent `julia_eval` MCP tool (`mcp__julia__julia_eval` in Claude Code; `env_path` set to the repo root, or `<repo>/test` for `TestEnv`) for iterative execution, symbol inspection, and targeted test runs. Pass the same `julia_cmd` on every call: changing it restarts the session.
- Reserve the shell tool (Bash in Claude Code, `run_command` in Antigravity) with `julia` strictly for **cold pre-finish verification** (`# cold-gate`) or `~/.agents/julia-sciml/scripts/quiet_pkg.jl`.
- On struct layout changes (`invalid redefinition of constant`), call `julia_restart` instead of fighting stale `Revise` state.
- On Termux, always hold `termux-wake-lock` around any `julia_eval` call and release `termux-wake-unlock` afterwards (including on failure or timeout); Android throttles background JIT compilation even on short runs. The bundled `julia_mcp_server.py` acquires and releases this automatically when `termux-wake-lock` is on `PATH`; if using an external MCP server, invoke `termux-wake-lock` / `termux-wake-unlock` explicitly. For runs exceeding ~10 minutes, also redirect verbose output to a log file (the MCP server sends keep-alive heartbeats, so the call itself does not time out).
- On Termux, `julia_mcp_server.py` runs a shared per-config warm daemon across conversations and subagents (`JULIA_MCP_SHARED_DAEMON=1`, global 2-session LRU cap, 120 s idle `GC.gc(true)` + `malloc_trim(0)`, and `JULIA_MCP_TRIM_RSS_MIB=900` high-watermark auto-trim). Keep `env_path` consistent to reuse warm workers, and use `--daemon-status` / `--daemon-stop` to inspect or stop it. Arch Linux defaults remain neutral.
- Structure tests as isolated `@testitem` blocks (`ReTestItems.jl`) so individual tests can run without global state leakage.

## Output & Context Hygiene
- Terminate all non-diagnostic assignments in `julia_eval` with `;`.
- Never dump raw `ODESolution`, `MCMCChains`, `DataFrame`, `ComponentArray`, or large arrays to stdout. Inspect with `summary(x)`, `size(x)`, `extrema(x)`, `sol.retcode`, or `first(df, 5)`.
- Always pass `progress=false` to `Turing.sample`, `Optimization.solve`, and batch loops.
- Never stream raw `Pkg` output to stdout. Use `QuietPkg` (`~/.agents/julia-sciml/scripts/quiet_pkg.jl`) or redirect `Pkg` `io=` to `$JULIA_SCIML_LOG_DIR/pkg.log` (default `<tempdir>/julia-sciml-logs`).
- Save diagnostic plots (`CairoMakie`) as headless PNGs under `.scratch/plots/` instead of terminal graphics.

## Performance & SciML Invariants
- Use concrete struct field types; avoid abstract containers and captured mutable variables (`Core.Box`) in hot closures.
- Pass explicit `AbstractRNG` objects in stochastic code and tests for determinism.
- Always assert `SciMLBase.successful_retcode(sol)` and check for `NaN`/`Inf` before interpreting solver output.
- Prefer `DifferentiationInterface.jl` over hardcoding an AD backend; avoid in-place mutation on reverse-mode AD paths unless explicitly supported.
- Before finishing changes to `src/`, run the `julia-cold-gate` skill (fresh cold `julia --project=.` tests + `Aqua.test_all`) to catch `Revise` drift or missing imports.
