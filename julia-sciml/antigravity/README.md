# julia-sciml (Antigravity Plugin)

Persistent `Revise`-backed Julia & SciML development harness for Antigravity CLI (`agy`), packaged for Arch Linux and native Android Termux with strict noise suppression.

This folder is the plugin's manifest and configuration only. Its `scripts/`, `rules/`, `agents/` and `skills/` entries are links to the shared copies elsewhere in this repository, which Claude Code and Codex use as well, so a fix made once reaches every agent. See [../README.md](../README.md) for the layout.

## Included Components
- **MCP Server (`mcp_config.json`)**: Bundled zero-dependency Python 3 stdlib stdio server (`scripts/julia_mcp_server.py`, no `uv`/`uvx`/Rust required) exposing `julia_eval`, `julia_restart`, and `julia_list_sessions` with `CI=true`, `NO_COLOR=1`, `TERM=dumb`, `JULIA_PKG_PRECOMPILE_AUTO=0`, `JULIA_NUM_PRECOMPILE_TASKS=1`. Long calls send a keep-alive notification every `JULIA_MCP_HEARTBEAT_SECONDS` (default 30).
- **Hooks (`hooks.json`)**:
  - `SessionStart` (`scripts/session_context.py --agent agy`): 3-line Julia/deps/log-dir summary (silent outside Julia repos).
  - `PreToolUse` (`scripts/guard_bash.py --agent agy`): Blocks noisy unredirected `Pkg` stdout dumps and cold-loop `julia -e` calls (escape hatch: `# cold-gate`).
  - `PostToolUse` (`scripts/prune_julia_output.py`): Strips ANSI/`\r` progress spam, prunes SciML/AD stacktraces while preserving repo frames, and spills full logs to `$JULIA_SCIML_LOG_DIR`.
- **Rules (`rules/AGENTS.md`)**: Compact execution, output-hygiene, and SciML invariants.
- **Skills**:
  - `/julia-perf-audit` (`JET` + warmup-excluded `@allocated` + `Chairmarks`)
  - `/sciml-verify` (`DifferentiationInterface` vs `FiniteDifferences` gradient checks, retcode/convergence checks)
  - `/julia-cold-gate` (fresh cold `ReTestItems` / `Pkg.test` + optional `Aqua.test_all`)
- **Subagent (`agents/julia-reviewer.md`)**: Read-only isolated reviewer to keep verbose compiler diagnostics out of the main context window.

## Install

Clone the repository and let the sync script link the plugin into Antigravity's config. It makes `~/.gemini/config/plugins/julia-sciml` a folder of links to this one, and moves any previously copied plugin to `~/.gemini/config/plugin-backups/` rather than deleting it.

```bash
# Arch Linux: sudo pacman -S --needed python git    Termux: pkg install -y python git
git clone git@github.com:patrickm663/agent-skills.git ~/.agents
bash ~/.agents/sync-skills.sh --agents agy
agy plugin validate --strict ~/.gemini/config/plugins/julia-sciml
```

`./install.sh --install-julia-dev` (run from this folder) still checks dependencies and can quietly install the global Julia dev toolchain; skip its `agy plugin install` step when the sync script has already linked the plugin.

- **Log path portability:** Every script resolves `$JULIA_SCIML_LOG_DIR`, then `$AGY_LOG_DIR` for older setups, and otherwise the system temporary folder's `julia-sciml-logs` (`/tmp/julia-sciml-logs` on Arch, `$PREFIX/tmp/julia-sciml-logs` on Termux).
- **Termux tuning:** `mcp_config.json` defaults to `--threads=2` (and `JULIA_NUM_PRECOMPILE_TASKS=1`) to keep big.LITTLE RAM and thermals in check; raise to `--threads=4` or `--threads=auto` on desktop.
- **Non-interactive `PATH`:** Verify `bash -c 'command -v julia python3'` resolves cleanly before starting `agy`. If `--install-julia-dev` fails on a single package or JLL, inspect `global-dev.log` and install core tools (`Revise`, `TestEnv`, `ReTestItems`, `Aqua`) separately from heavier deps.

## Global `PostToolUse` Hook Compatibility
If you already run a global 40-line tail truncator in `~/.gemini/config/hooks.json`, add this early exit at the top of that script so it never overwrites Julia output already handled by this plugin:
```python
if "[full trace:" in raw or "COLD_GATE [" in raw:
    print("{}"); sys.exit(0)
```
