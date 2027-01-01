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
import socket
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


def shared_daemon_summary() -> str | None:
    """Return a short status summary if a shared Julia MCP daemon is listening."""
    raw_dir = os.environ.get("JULIA_MCP_DAEMON_DIR", "").strip()
    daemon_dir = Path(raw_dir).expanduser() if raw_dir else (Path.home() / ".cache" / "julia-mcp")
    if not daemon_dir.is_dir():
        return None
    socks = sorted(daemon_dir.glob("d-*.sock"))
    if not socks:
        return None
    alive = 0
    sessions: list[dict] = []
    for sock_path in socks:
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                client.settimeout(0.3)
                client.connect(str(sock_path))
                client.sendall(b'{"action":"list"}\n')
                with client.makefile("r", encoding="utf-8", errors="replace") as fh:
                    raw = fh.readline()
            if not raw:
                continue
            resp = json.loads(raw)
            if resp.get("ok"):
                alive += 1
                items = resp.get("sessions")
                if isinstance(items, list):
                    sessions.extend(items)
        except (OSError, ValueError, json.JSONDecodeError):
            continue
    if alive == 0:
        return None
    if not sessions:
        return "running (0 warm sessions)"
    total_rss = sum(float(s.get("rss_mib") or 0.0) for s in sessions)
    names = [Path(str(s.get("env_path", ""))).name or "temp" for s in sessions[:3]]
    suffix = f" (+{len(sessions) - 3} more)" if len(sessions) > 3 else ""
    noun = "session" if len(sessions) == 1 else "sessions"
    rss_txt = f"{total_rss:.0f} MiB: " if total_rss > 0 else ""
    return f"{len(sessions)} warm {noun} ({rss_txt}{', '.join(names)}{suffix})"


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
    daemon_info = shared_daemon_summary()
    if daemon_info:
        msg += f"\n[julia-sciml] Shared daemon: {daemon_info}"
    if agent == "agy":
        print(json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": msg}}]}))
    else:
        print(json.dumps({
            "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": msg}
        }))


if __name__ == "__main__":
    main()
