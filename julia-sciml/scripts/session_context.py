#!/data/data/com.termux/files/usr/bin/env python3
"""SessionStart hook: inject compact Julia project context without noise.

One script for every agent; pass the agent whose hook protocol to speak:

    python3 session_context.py --agent claude   # Claude Code (default)
    python3 session_context.py --agent codex    # Codex (same JSON as Claude)
    python3 session_context.py --agent agy      # Antigravity

JULIA_SCIML_AGENT may be set instead of --agent. Portable across Arch Linux,
Android Termux and Python 3.9+.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import tomllib
except ImportError:
    tomllib = None


AGENTS = ("claude", "codex", "agy")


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


def detect_env_label() -> str:
    if os.environ.get("TERMUX_VERSION") or "com.termux" in os.environ.get("PREFIX", ""):
        return "termux"
    if Path("/etc/arch-release").is_file():
        return "arch"
    return sys.platform


def read_direct_deps(project_toml: Path) -> list[str]:
    if not project_toml.is_file():
        return []
    text = project_toml.read_text(encoding="utf-8", errors="replace")
    if tomllib is not None:
        try:
            data = tomllib.loads(text)
            return sorted(data.get("deps", {}).keys())
        except Exception:
            pass

    # Fallback parser for Python < 3.11
    deps: list[str] = []
    in_deps = False
    for raw_line in text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("["):
            in_deps = line == "[deps]"
            continue
        if in_deps and "=" in line:
            key = line.split("=", 1)[0].strip().strip('"').strip("'")
            if key and re.match(r"^[A-Za-z0-9_.-]+$", key):
                deps.append(key)
    return sorted(deps)


def julia_version() -> str:
    if not shutil.which("julia"):
        return "not found on PATH"
    try:
        out = subprocess.check_output(
            ["julia", "--version"], stderr=subprocess.STDOUT, text=True, timeout=2
        )
        return out.strip()
    except Exception:
        return "unknown"


def main() -> None:
    agent = get_agent(sys.argv[1:])
    try:
        payload = json.load(sys.stdin)
    except Exception:
        print("{}")
        return

    cwd = Path(payload.get("cwd") or os.getcwd())
    project_toml = cwd / "Project.toml"
    has_jl = (
        project_toml.is_file()
        or any(cwd.glob("*.jl"))
        or ((cwd / "src").is_dir() and any((cwd / "src").glob("*.jl")))
    )

    if not has_jl:
        print("{}")
        return

    deps = read_direct_deps(project_toml)
    dep_preview = ", ".join(deps[:15]) + (
        f" (+{len(deps) - 15} more)" if len(deps) > 15 else ""
    )
    plugin_root = Path(__file__).resolve().parent.parent
    quiet_pkg = plugin_root / "scripts" / "quiet_pkg.jl"
    mcp_status = "bundled" if (plugin_root / "scripts" / "julia_mcp_server.py").is_file() else "MISSING"
    env_label = detect_env_label()
    log_dir = get_log_dir()

    msg = (
        f"[julia-sciml | {env_label}] {julia_version()} | mcp: {mcp_status} | logs: {log_dir}\n"
        f"[julia-sciml] Project: {project_toml if project_toml.is_file() else 'none'} | "
        f"Deps ({len(deps)}): {dep_preview or 'none'}\n"
        f"[julia-sciml] Quiet Pkg helper: {quiet_pkg}"
    )
    if agent == "agy":
        print(json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": msg}}]}))
    else:
        print(json.dumps({
            "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": msg}
        }))


if __name__ == "__main__":
    main()
