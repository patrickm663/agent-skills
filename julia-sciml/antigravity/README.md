> **Note:** this copy is the Claude Code port of the harness. It is wired up by `sync-skills.sh` and the configuration described in the [top-level README](../README.md#julia--sciml-harness); the Antigravity install steps below apply to the original plugin.

# julia-sciml (Antigravity Plugin)

Persistent `Revise`-backed Julia & SciML development harness for Antigravity CLI (`agy`), packaged for Arch Linux and native Android Termux with strict noise suppression.

## Included Components
- **MCP Server (`mcp_config.json`)**: Bundled zero-dependency Python 3 stdlib stdio server (`scripts/julia_mcp_server.py`, no `uv`/`uvx`/Rust required) exposing `julia_eval`, `julia_restart`, and `julia_list_sessions` with `CI=true`, `NO_COLOR=1`, `TERM=dumb`, `JULIA_PKG_PRECOMPILE_AUTO=0`, `JULIA_NUM_PRECOMPILE_TASKS=1`.
- **Hooks (`hooks.json`)**:
  - `SessionStart` (`scripts/session_context.py`): 3-line Julia/deps/log-dir summary (silent outside Julia repos).
  - `PreToolUse` (`scripts/guard_bash.py`): Blocks noisy unredirected `Pkg` stdout dumps and cold-loop `julia -e` calls (escape hatch: `# cold-gate`).
  - `PostToolUse` (`scripts/prune_julia_output.py`): Strips ANSI/`\r` progress spam, prunes SciML/AD stacktraces while preserving repo frames, and spills full logs to `${AGY_LOG_DIR:-${TMPDIR:-/tmp}}/agy-logs/`.
- **Rules (`rules/AGENTS.md`)**: Compact execution, output-hygiene, and SciML invariants.
- **Skills**:
  - `/julia-perf-audit` (`JET` + warmup-excluded `@allocated` + `Chairmarks`)
  - `/sciml-verify` (`DifferentiationInterface` vs `FiniteDifferences` gradient checks, retcode/convergence checks)
  - `/julia-cold-gate` (fresh cold `ReTestItems` / `Pkg.test` + optional `Aqua.test_all`)
- **Subagent (`agents/julia-reviewer.md`)**: Read-only isolated reviewer to keep verbose compiler diagnostics out of the main context window.

## Install

### Arch Linux
```bash
sudo pacman -S --needed python unzip
unzip julia-sciml-agy-plugin-v3.zip -d ~/.local/share/agy-plugins
cd ~/.local/share/agy-plugins/julia-sciml
./install.sh --install-julia-dev
```

### Android Termux (native Julia)
```bash
pkg install -y python unzip
unzip julia-sciml-agy-plugin-v3.zip -d ~/.local/share/agy-plugins
cd ~/.local/share/agy-plugins/julia-sciml
./install.sh --install-julia-dev
```
- **Log path portability:** Every script resolves `${AGY_LOG_DIR:-${TMPDIR:-/tmp}}/agy-logs` (`/tmp/agy-logs` on Arch, `$PREFIX/tmp/agy-logs` on Termux).
- **Termux tuning:** `mcp_config.json` defaults to `--threads=2` (and `JULIA_NUM_PRECOMPILE_TASKS=1`) to keep big.LITTLE RAM and thermals in check; raise to `--threads=4` or `--threads=auto` on desktop.
- **Non-interactive `PATH`:** Verify `bash -c 'command -v julia python3'` resolves cleanly before starting `agy`. If `--install-julia-dev` fails on a single package or JLL, inspect `global-dev.log` and install core tools (`Revise`, `TestEnv`, `ReTestItems`, `Aqua`) separately from heavier deps.

## Global `PostToolUse` Hook Compatibility
If you already run a global 40-line tail truncator in `~/.gemini/config/hooks.json`, add this early exit at the top of that script so it never overwrites Julia output already handled by this plugin:
```python
if "[full trace:" in raw or "COLD_GATE [" in raw:
    print("{}"); sys.exit(0)
```
