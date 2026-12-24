# Julia and SciML for Codex and ChatGPT

This workbench is built from the agent-skills repository: `scripts/` and the skills under `.agents/skills/` are links to the copies that Claude Code and Antigravity use too, so a fix made once reaches every agent. Link it into place with `bash ~/.agents/sync-skills.sh --codex-workbench ~/julia-sciml-codex`.

## Termux

Open this workbench with `codex -C ~/julia-sciml-codex` and point your request at the Julia package you want to work on. The three local skills are `$julia-perf-audit`, `$sciml-verify` and `$julia-cold-gate`. To delegate a review, ask Codex to use the `julia-reviewer` agent.

In the trusted workbench, `/mcp` shows the Julia runner. It starts Julia on demand and keeps a session per project. The optional session summary is available from `/hooks` after reviewing it. The project config and the hook reference this Termux directory by absolute path. Update those paths if you move the workbench.

Julia and its dependencies must be available in the selected runtime and project. When the MCP runner is unavailable, the skill instructions include ordinary Julia commands. The runner keeps full output under `JULIA_SCIML_LOG_DIR` or the system temporary directory's `julia-sciml-logs` folder. The workbench instructions and Julia helpers handle log hygiene that previously lived in Antigravity command hooks.

## ChatGPT

In an eligible workspace, open **Plugins → Skills → Add → Upload from your computer** and upload the ZIPs in [chatgpt](chatgpt/) individually. Build them from the repository's current skills first with `python3 build-chatgpt-zips.py`; they are generated, so they are not tracked. The ZIPs supply the workflows and their scripts. Running the checks requires access to a Julia runtime, the target project and its dependencies. The reviewer, local Julia MCP server and session hook are part of the Termux setup.

[OpenAI skill upload instructions](https://help.openai.com/en/articles/20001066-skills-in-chatgpt)
