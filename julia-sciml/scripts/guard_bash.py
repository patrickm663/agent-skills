#!/data/data/com.termux/files/usr/bin/env python3
"""PreToolUse hook: block noisy Pkg shell commands and cold-loop Julia probing.

One script for every agent; pass the agent whose hook protocol to speak:

    python3 guard_bash.py --agent claude   # Claude Code (default); also Codex
    python3 guard_bash.py --agent agy      # Antigravity

JULIA_SCIML_AGENT may be set instead of --agent. Portable across Arch Linux
and Termux.
"""

import json
import os
import re
import sys
import tempfile
from pathlib import Path

AGENTS = ("claude", "codex", "agy")

COLD_GATE_ALLOW = re.compile(
    r"(#\s*cold-gate|quiet_pkg\.jl|cold_gate\.jl|Pkg\.test|ReTestItems|Aqua\.test_all|--version)",
    re.IGNORECASE,
)
NOISY_PKG = re.compile(
    r"\bjulia\b.*Pkg\.(add|up|update|resolve|instantiate|precompile|rm|develop|gc)\s*\(",
    re.IGNORECASE | re.DOTALL,
)
HAS_LOG_REDIRECT = re.compile(
    r"(\bio\s*=|redirect_stdio|(?:>|&>)\s*(?:/tmp/|\$TMPDIR|\$\{TMPDIR|\$JULIA_SCIML_LOG_DIR|\$AGY_LOG_DIR"
    r"|[^\s]*julia-sciml-logs|[^\s]*agy-logs|logs/))"
)
# A julia -e invocation at the start of any command, including after a newline.
COLD_JULIA_EVAL = re.compile(r"(^|[;&|\n]\s*)julia\b[^\n]*\s-e\s+")


def get_agent(argv: list[str]) -> str:
    agent = os.environ.get("JULIA_SCIML_AGENT", "claude")
    for i, arg in enumerate(argv):
        if arg == "--agent" and i + 1 < len(argv):
            agent = argv[i + 1]
        elif arg.startswith("--agent="):
            agent = arg.split("=", 1)[1]
    return agent if agent in AGENTS else "claude"


def get_log_dir() -> Path:
    override = os.environ.get("JULIA_SCIML_LOG_DIR") or os.environ.get("AGY_LOG_DIR")
    if override:
        return Path(override)
    return Path(tempfile.gettempdir()) / "julia-sciml-logs"


def shell_command(payload: dict, agent: str) -> str | None:
    """The shell command being run, or None if this tool call is not a shell command."""
    if agent == "agy":
        tool_call = payload.get("toolCall") or {}
        if tool_call.get("name") != "run_command":
            return None
        args = tool_call.get("args") or {}
        return args.get("CommandLine") or args.get("command") or ""
    if payload.get("tool_name") not in ("Bash", "shell"):
        return None
    return (payload.get("tool_input") or {}).get("command") or ""


def deny(reason: str, agent: str) -> None:
    if agent == "agy":
        print(json.dumps({"decision": "deny", "reason": reason}))
        return
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }))


def main() -> None:
    agent = get_agent(sys.argv[1:])
    try:
        payload = json.load(sys.stdin)
    except Exception:
        print("{}")
        return

    cmd = shell_command(payload, agent)
    if cmd is None:
        print("{}")
        return

    if NOISY_PKG.search(cmd) and not HAS_LOG_REDIRECT.search(cmd) and "quiet_pkg.jl" not in cmd:
        log_path = get_log_dir() / "pkg.log"
        quiet_pkg = Path(__file__).resolve().parent / "quiet_pkg.jl"
        deny(
            "Blocked unredirected Pkg stdout dump. Run "
            f"`julia --compile=min --startup-file=no --project=. {quiet_pkg} <action> [pkgs...]` "
            f"or pass `io=open(\"{log_path}\", \"w\")`.",
            agent,
        )
        return

    if COLD_JULIA_EVAL.search(cmd) and not COLD_GATE_ALLOW.search(cmd):
        tool = "`julia_eval` MCP tool (`mcp__julia__julia_eval`)" if agent == "claude" else "`julia_eval` MCP tool"
        deny(
            f"Use the persistent {tool} for iterative code execution to avoid cold TTFX. "
            "If you explicitly need a fresh cold process, append `# cold-gate` to the command.",
            agent,
        )
        return

    print("{}")


if __name__ == "__main__":
    main()
