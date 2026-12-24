# julia-sciml harness

A persistent `Revise`-backed Julia & SciML harness: an MCP server for warm Julia sessions, hooks that keep package and compiler noise out of the conversation, shared engineering rules, and three skills (`julia-perf-audit`, `sciml-verify`, `julia-cold-gate`). This folder is the single source of truth for every agent that uses it. Agents receive links to these files, not copies, so a fix made here reaches all of them at once.

## Layout

| Path | What it is | Used by |
|---|---|---|
| `scripts/` | The MCP server, hooks and Julia helpers | all agents |
| `rules/AGENTS.md` | Engineering rules, written to read correctly in any agent | all agents |
| `antigravity/` | Antigravity plugin manifest, `hooks.json` and `mcp_config.json`; its `scripts/`, `rules/`, `agents/` and `skills/` link back to the shared copies | Antigravity |
| `codex/` | Codex workbench: `AGENTS.md`, `.codex/` config, hook and reviewer agent, and a ZIP builder for ChatGPT skills; its `scripts/` and `.agents/skills/` link back to the shared copies | Codex, ChatGPT |
| `../skills/` | The three skills, shared with the rest of the library | all agents |
| `../agents/julia-reviewer.md` | Read-only reviewer subagent (Codex has its own TOML version in `codex/.codex/agents/`) | Claude Code, Antigravity |

`sync-skills.sh` at the repository root wires everything up: it links this folder to `~/.claude/julia-sciml` for Claude Code, makes `~/.gemini/config/plugins/julia-sciml` a folder of links to `antigravity/`, and, with `--codex-workbench ~/julia-sciml-codex`, links the Codex workbench to `codex/`. Folders that were copies are moved to a dated backup, never deleted.

## One script, several hook protocols

Agents expect different JSON from hooks, so the two hook scripts take an `--agent` option (or read `JULIA_SCIML_AGENT`) and answer in that agent's format:

```bash
python3 scripts/guard_bash.py --agent claude        # Claude Code (default); Codex uses the same format
python3 scripts/session_context.py --agent agy      # Antigravity
```

`prune_julia_output.py`, `quiet_pkg.jl` and the MCP server behave identically for every agent.

## Logs

Every script writes verbose output under `$JULIA_SCIML_LOG_DIR`, falling back to `$AGY_LOG_DIR` for older setups and otherwise to `julia-sciml-logs` in the system temporary folder (`$PREFIX/tmp/julia-sciml-logs` on Termux). The MCP server keeps one session log per project in its `julia-mcp/` subfolder.

## Long runs

The MCP server sends a keep-alive notification every `JULIA_MCP_HEARTBEAT_SECONDS` (default 30, `0` disables) while a call runs, so clients that abort silent tool calls, such as Claude Code after about 30 minutes, keep waiting for long benchmarks. Outputs longer than 6000 characters are shortened to their first 1500 and last 4500 characters, with a pointer to the full session log.
