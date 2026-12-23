#!/data/data/com.termux/files/usr/bin/env python3
"""Claude Code PreToolUse (Bash) hook: block noisy Pkg bash commands and cold-loop Julia probing.
Portable across Arch Linux and Termux.
"""

import json
import os
import re
import sys
from pathlib import Path

COLD_GATE_ALLOW = re.compile(
    r"(#\s*cold-gate|quiet_pkg\.jl|cold_gate\.jl|Pkg\.test|ReTestItems|Aqua\.test_all|--version)",
    re.IGNORECASE,
)
NOISY_PKG = re.compile(
    r"\bjulia\b.*Pkg\.(add|up|update|resolve|instantiate|precompile|rm|develop)\s*\(",
    re.IGNORECASE | re.DOTALL,
)
HAS_LOG_REDIRECT = re.compile(
    r"(\bio\s*=|redirect_stdio|(?:>|&>)\s*(?:/tmp/|\$TMPDIR|\$\{TMPDIR|\$AGY_LOG_DIR|[^\s]*agy-logs|logs/))"
)
COLD_JULIA_EVAL = re.compile(r"(^|[;&|]\s*)julia\b[^\n]*\s-e\s+")


def get_log_dir() -> Path:
    override = os.environ.get("AGY_LOG_DIR")
    if override:
        return Path(override)
    tmpdir = os.environ.get("TMPDIR") or "/tmp"
    return Path(tmpdir) / "agy-logs"


def deny(reason: str) -> None:
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }))


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        print("{}")
        return

    if payload.get("tool_name") != "Bash":
        print("{}")
        return

    cmd = (payload.get("tool_input") or {}).get("command") or ""

    if NOISY_PKG.search(cmd) and not HAS_LOG_REDIRECT.search(cmd) and "quiet_pkg.jl" not in cmd:
        log_path = get_log_dir() / "pkg.log"
        deny(
            "Blocked unredirected Pkg stdout dump. Run "
            f"`julia --project=. {Path(__file__).resolve().parent / 'quiet_pkg.jl'} <action> [pkgs...]` "
            f"or pass `io=open(\"{log_path}\", \"w\")`."
        )
        return

    if COLD_JULIA_EVAL.search(cmd) and not COLD_GATE_ALLOW.search(cmd):
        deny(
            "Use the persistent `julia_eval` MCP tool (`mcp__julia__julia_eval`) for iterative code execution to avoid cold TTFX. "
            "If you explicitly need a fresh cold process, append `# cold-gate` to the command."
        )
        return

    print("{}")


if __name__ == "__main__":
    main()
