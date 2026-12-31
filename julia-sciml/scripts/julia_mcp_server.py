#!/data/data/com.termux/files/usr/bin/env python3
"""Zero-dependency stdio MCP server for persistent Revise-backed Julia sessions.

Exposes the same tools as aplavin/julia-mcp (`julia_eval`, `julia_restart`,
`julia_list_sessions`) using only the Python 3 standard library so it runs
cleanly on both Android Termux (aarch64) and Arch Linux without Rust/pydantic.
"""

from __future__ import annotations

import asyncio
import atexit
import contextlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from io import TextIOWrapper
from pathlib import Path
from typing import Any

DEFAULT_TIMEOUT = 60.0
# Longer outputs keep the first 1500 and last 4500 characters; the full text is in the session log.
MAX_OUTPUT_CHARS = 6000
DEFAULT_JULIA_ARGS = ("--threads=2", "--startup-file=no")
PKG_PATTERN = re.compile(r"\bPkg\.")
TEMP_SESSION_KEY = "__temp__"
SERVER_NAME = "julia"
SERVER_VERSION = "0.2.0"
# Seconds between keep-alive notifications while a tool call runs (<= 0 disables).
# Clients such as Claude Code abort calls that stay silent too long (~30 min);
# a periodic progress/log notification keeps long Julia runs alive.
HEARTBEAT_SECONDS = float(os.environ.get("JULIA_MCP_HEARTBEAT_SECONDS", "30"))
DEFAULT_PROTOCOL_VERSION = "2024-11-05"


def get_log_dir() -> Path:
    """Session logs live under JULIA_SCIML_LOG_DIR (AGY_LOG_DIR still honoured)."""
    override = os.environ.get("JULIA_SCIML_LOG_DIR") or os.environ.get("AGY_LOG_DIR")
    if override:
        return Path(override) / "julia-mcp"
    return Path(tempfile.gettempdir()) / "julia-sciml-logs" / "julia-mcp"


_WAKE_LOCK_COUNT = 0


def _wake_lock_dir() -> Path:
    return Path(os.environ.get("TMPDIR") or tempfile.gettempdir()) / "termux-wake-lock.pids"


def _pid_is_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except (ProcessLookupError, ValueError, OSError):
        return False


def _run_termux_cmd(cmd_name: str) -> None:
    path = shutil.which(cmd_name)
    if not path:
        return
    try:
        subprocess.run(
            [path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=5,
        )
    except Exception:
        pass


def _acquire_shared_wake_lock() -> None:
    lock_dir = _wake_lock_dir()
    try:
        lock_dir.mkdir(parents=True, exist_ok=True)
        (lock_dir / str(os.getpid())).write_text("")
    except OSError:
        pass
    _run_termux_cmd("termux-wake-lock")


def _release_shared_wake_lock() -> None:
    lock_dir = _wake_lock_dir()
    live = 0
    try:
        (lock_dir / str(os.getpid())).unlink(missing_ok=True)
        if lock_dir.is_dir():
            for entry in list(lock_dir.iterdir()):
                try:
                    pid = int(entry.name)
                except ValueError:
                    entry.unlink(missing_ok=True)
                    continue
                if _pid_is_alive(pid):
                    live += 1
                else:
                    entry.unlink(missing_ok=True)
    except OSError:
        pass
    if live == 0:
        _run_termux_cmd("termux-wake-unlock")


def _release_termux_wake_lock_if_held() -> None:
    global _WAKE_LOCK_COUNT
    if _WAKE_LOCK_COUNT > 0:
        _WAKE_LOCK_COUNT = 0
        _release_shared_wake_lock()


atexit.register(_release_termux_wake_lock_if_held)


@contextlib.contextmanager
def _termux_wake_lock():
    """Ref-counted Termux wake-lock around julia_eval calls (cross-process PID dir)."""
    global _WAKE_LOCK_COUNT
    if not (shutil.which("termux-wake-lock") and shutil.which("termux-wake-unlock")):
        yield
        return
    if _WAKE_LOCK_COUNT == 0:
        _acquire_shared_wake_lock()
    _WAKE_LOCK_COUNT += 1
    try:
        yield
    finally:
        _WAKE_LOCK_COUNT -= 1
        if _WAKE_LOCK_COUNT == 0:
            _release_shared_wake_lock()


class JuliaSession:
    def __init__(
        self,
        env_dir: str,
        sentinel: str,
        *,
        is_temp: bool = False,
        is_test: bool = False,
        julia_args: tuple[str, ...] = DEFAULT_JULIA_ARGS,
        julia_cmd: str | None = None,
        log_file: TextIOWrapper | None = None,
    ) -> None:
        self.env_dir = env_dir
        self.sentinel = sentinel
        self.is_temp = is_temp
        self.is_test = is_test
        self.julia_args = julia_args
        self.julia_cmd = julia_cmd
        self.process: asyncio.subprocess.Process | None = None
        self.lock = asyncio.Lock()
        self._log_file = log_file

    @property
    def project_path(self) -> str:
        if self.is_test:
            return str(Path(self.env_dir).parent)
        return self.env_dir

    @property
    def init_code(self) -> str | None:
        if self.is_test:
            return "using TestEnv; TestEnv.activate()"
        return None

    async def start(self) -> None:
        parts = shlex.split(self.julia_cmd) if self.julia_cmd else ["julia"]
        executable = parts[0]
        remaining = parts[1:]
        if remaining and remaining[0].startswith("+"):
            channel_args = [remaining[0]]
            extra_flags = remaining[1:]
        else:
            channel_args = []
            extra_flags = remaining

        if not os.path.isabs(executable):
            resolved = shutil.which(executable)
            if resolved is None:
                raise RuntimeError(
                    f"'{executable}' not found in PATH. Install Julia from https://julialang.org/downloads/"
                )
            executable = resolved

        cmd = [
            executable,
            *channel_args,
            *self.julia_args,
            *extra_flags,
            f"--project={self.project_path}",
        ]

        self.process = await asyncio.create_subprocess_exec(
            *cmd,
            cwd=self.env_dir,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            limit=64 * 1024 * 1024,
        )

        # Wait for Julia startup readiness
        await self._execute_raw("", timeout=120.0)

        # Auto-load Revise so source edits are picked up automatically
        await self._execute_raw("try; using Revise; catch; end", timeout=120.0)

        if self.init_code:
            marker = "__JULIA_MCP_INIT_ERROR__"
            wrapped = (
                f'try; {self.init_code}; catch __e; print("{marker}"); '
                f"showerror(stdout, __e); end"
            )
            out = await self._execute_raw(wrapped, timeout=None)
            if marker in out:
                await self.kill()
                raise RuntimeError(
                    f"Failed to initialize environment {self.env_dir!r} "
                    f"(init code {self.init_code!r}):\n{out.replace(marker, '').strip()}"
                )

    def is_alive(self) -> bool:
        return self.process is not None and self.process.returncode is None

    async def execute(self, code: str, timeout: float | None) -> str:
        async with self.lock:
            if not self.is_alive():
                raise RuntimeError("Julia session has died unexpectedly")
            hex_encoded = code.encode("utf-8").hex()
            wrapped = (
                "try; Revise.revise(); catch; end;"
                f'try; include_string(Main, String(hex2bytes("{hex_encoded}"))); '
                "catch __mcp_err; Base.display_error(stderr, __mcp_err, Base.catch_backtrace()); end;"
                "nothing"
            )
            if self._log_file:
                ts = time.strftime("%H:%M:%S")
                self._log_file.write(f"[{ts}] julia> {code}\n")
                self._log_file.flush()
            output = await self._execute_raw(wrapped, timeout)
            if self._log_file and output:
                self._log_file.write(f"{output}\n\n")
                self._log_file.flush()
            return output

    async def _execute_raw(self, code: str, timeout: float | None) -> str:
        assert self.process is not None
        assert self.process.stdin is not None
        assert self.process.stdout is not None

        sentinel_cmd = (
            f'flush(stderr); write(stdout, "\\n"); println(stdout, "{self.sentinel}"); flush(stdout)'
        )
        payload = code + "\n" + sentinel_cmd + "\n"
        self.process.stdin.write(payload.encode("utf-8"))
        await self.process.stdin.drain()

        lines: list[str] = []

        async def read_until_sentinel() -> str:
            assert self.process is not None and self.process.stdout is not None
            while True:
                raw = await self.process.stdout.readline()
                if not raw:
                    collected = "\n".join(lines)
                    raise RuntimeError(
                        "Julia process died during execution.\n"
                        f"Output before death:\n{collected}"
                    )
                line = raw.decode("utf-8", errors="replace").rstrip("\n").rstrip("\r")
                if line == self.sentinel:
                    break
                lines.append(line)
            if lines and lines[-1] == "":
                lines.pop()
            return "\n".join(lines)

        if timeout is not None:
            try:
                return await asyncio.wait_for(read_until_sentinel(), timeout=timeout)
            except asyncio.TimeoutError:
                self.process.kill()
                await self.process.wait()
                partial = "\n".join(lines)
                msg = (
                    f"Execution timed out after {timeout}s. "
                    "Session killed; it will restart on next call."
                )
                if partial:
                    msg += f"\n\nOutput before timeout:\n{partial}"
                raise RuntimeError(msg)
        return await read_until_sentinel()

    async def kill(self) -> None:
        if self.process is not None and self.process.returncode is None:
            try:
                self.process.kill()
                await self.process.wait()
            except ProcessLookupError:
                pass
        if self.is_temp and os.path.isdir(self.env_dir):
            shutil.rmtree(self.env_dir, ignore_errors=True)


class SessionManager:
    def __init__(self, julia_args: tuple[str, ...] = DEFAULT_JULIA_ARGS) -> None:
        self.julia_args = julia_args
        self._sessions: dict[str, JuliaSession] = {}
        self._create_locks: dict[str, asyncio.Lock] = {}
        self._global_lock = asyncio.Lock()
        self._log_dir = get_log_dir()
        self._log_dir.mkdir(parents=True, exist_ok=True)
        self._log_files: dict[str, TextIOWrapper] = {}
        atexit.register(self._close_logs)

    def _get_log_file(self, key: str) -> TextIOWrapper:
        if key not in self._log_files:
            safe_name = key.replace("/", "_").replace("\\", "_").strip("_") or "temp"
            path = self._log_dir / f"{safe_name}-{os.getpid()}.log"
            self._log_files[key] = open(path, "a", encoding="utf-8")
        return self._log_files[key]

    def _close_logs(self) -> None:
        for fh in self._log_files.values():
            try:
                fh.close()
            except Exception:
                pass
        self._log_files.clear()

    def _key(self, env_path: str | None) -> str:
        if env_path is None:
            return TEMP_SESSION_KEY
        return str(Path(env_path).expanduser().resolve())

    async def get_or_create(
        self, env_path: str | None, julia_cmd: str | None = None
    ) -> JuliaSession:
        key = self._key(env_path)

        if key in self._sessions and self._sessions[key].is_alive():
            if self._sessions[key].julia_cmd == julia_cmd:
                return self._sessions[key]
            await self._sessions[key].kill()
            del self._sessions[key]

        async with self._global_lock:
            if key not in self._create_locks:
                self._create_locks[key] = asyncio.Lock()
            create_lock = self._create_locks[key]

        async with create_lock:
            if key in self._sessions and self._sessions[key].is_alive():
                if self._sessions[key].julia_cmd == julia_cmd:
                    return self._sessions[key]
                await self._sessions[key].kill()
                del self._sessions[key]

            if key in self._sessions:
                await self._sessions[key].kill()
                del self._sessions[key]

            sentinel = f"__JULIA_MCP_{uuid.uuid4().hex}__"
            is_temp = env_path is None
            if is_temp:
                env_dir = tempfile.mkdtemp(prefix="julia-mcp-")
                is_test = False
            else:
                resolved = Path(key)
                env_dir = str(resolved)
                is_test = resolved.name == "test"

            session = JuliaSession(
                env_dir,
                sentinel,
                is_temp=is_temp,
                is_test=is_test,
                julia_args=self.julia_args,
                julia_cmd=julia_cmd,
                log_file=self._get_log_file(key),
            )
            try:
                await session.start()
            except BaseException:
                await session.kill()
                raise
            self._sessions[key] = session
            return session

    async def restart(self, env_path: str | None) -> bool:
        key = self._key(env_path)
        if key in self._sessions:
            await self._sessions[key].kill()
            del self._sessions[key]
            return True
        return False

    def list_sessions(self) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for key, session in self._sessions.items():
            info: dict[str, Any] = {
                "env_path": session.env_dir,
                "alive": session.is_alive(),
                "temp": session.is_temp,
            }
            if session.julia_cmd is not None:
                info["julia_cmd"] = session.julia_cmd
            if key in self._log_files:
                info["log_file"] = self._log_files[key].name
            result.append(info)
        return result

    async def shutdown(self) -> None:
        for session in list(self._sessions.values()):
            await session.kill()
        self._sessions.clear()
        self._close_logs()


TOOLS_SPEC: list[dict[str, Any]] = [
    {
        "name": "julia_eval",
        "description": (
            "Run Julia code in a persistent Revise-backed REPL session with state preserved "
            "between calls. Each env_path gets its own lazy session. Use env_path instead of "
            "calling Pkg.activate(), and use println/display to view values."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "code": {
                    "type": "string",
                    "description": "Julia code to evaluate. Use display(...)/println(...) to see output.",
                },
                "env_path": {
                    "type": ["string", "null"],
                    "description": "Julia project directory path (or <repo>/test for TestEnv). Omit for a temporary environment.",
                },
                "timeout": {
                    "type": ["number", "null"],
                    "description": "Timeout in seconds (default: 60). Auto-disabled for Pkg operations or <= 0.",
                },
                "julia_cmd": {
                    "type": ["string", "null"],
                    "description": "Optional custom Julia command (rarely needed).",
                },
            },
            "required": ["code"],
        },
    },
    {
        "name": "julia_restart",
        "description": (
            "Restart a Julia session, clearing all state. Rarely needed since Revise.jl is "
            "auto-loaded; use on struct layout changes or broken sessions."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "env_path": {
                    "type": ["string", "null"],
                    "description": "Environment path to restart. Omit to restart the temporary session.",
                }
            },
        },
    },
    {
        "name": "julia_list_sessions",
        "description": "List all active Julia sessions and their environments.",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
]


async def call_julia_eval(manager: SessionManager, args: dict[str, Any]) -> str:
    code = args.get("code")
    if not isinstance(code, str):
        raise ValueError("'code' must be a string")
    env_path = args.get("env_path")
    if env_path is not None and not isinstance(env_path, str):
        raise ValueError("'env_path' must be a string or null")
    timeout = args.get("timeout")
    if timeout is not None and not isinstance(timeout, (int, float)):
        raise ValueError("'timeout' must be a number or null")
    julia_cmd = args.get("julia_cmd")
    if julia_cmd is not None and not isinstance(julia_cmd, str):
        raise ValueError("'julia_cmd' must be a string or null")

    if timeout is None:
        effective_timeout: float | None = (
            None if PKG_PATTERN.search(code) else DEFAULT_TIMEOUT
        )
    else:
        effective_timeout = float(timeout) if timeout > 0 else None

    try:
        session = await manager.get_or_create(env_path, julia_cmd=julia_cmd)
        output = await session.execute(code, timeout=effective_timeout)
        if len(output) > MAX_OUTPUT_CHARS:
            log_name = session._log_file.name if session._log_file else "session log"
            return (
                f"{output[:1500]}\n"
                f"… (output shortened, full log: {log_name})\n"
                f"{output[-4500:]}"
            )
        return output if output else "(no output)"
    except RuntimeError as exc:
        key = manager._key(env_path)
        if key in manager._sessions and not manager._sessions[key].is_alive():
            del manager._sessions[key]
        return f"Error: {exc}"


async def call_julia_restart(manager: SessionManager, args: dict[str, Any]) -> str:
    env_path = args.get("env_path")
    if env_path is not None and not isinstance(env_path, str):
        raise ValueError("'env_path' must be a string or null")
    restarted = await manager.restart(env_path)
    label = env_path if env_path is not None else "temp"
    if restarted:
        return f"Restarted Julia session for env_path={label}. Next julia_eval will start a fresh process."
    sessions = manager.list_sessions()
    if sessions:
        active = ", ".join(s["env_path"] for s in sessions)
        return (
            f"No active session for env_path={label} — nothing to restart. "
            f"Active sessions: {active}"
        )
    return f"No active session for env_path={label} — nothing to restart."


async def call_julia_list_sessions(manager: SessionManager) -> str:
    sessions = manager.list_sessions()
    if not sessions:
        return "No active Julia sessions."
    lines = []
    for s in sessions:
        status = "alive" if s["alive"] else "dead"
        label = f"{s['env_path']} (temp)" if s["temp"] else s["env_path"]
        julia = f" julia_cmd={s['julia_cmd']}" if "julia_cmd" in s else ""
        log = f" log={s['log_file']}" if "log_file" in s else ""
        lines.append(f"  {label}: {status}{julia}{log}")
    return "Active Julia sessions:\n" + "\n".join(lines)


class StdioMCPServer:
    def __init__(self, manager: SessionManager) -> None:
        self.manager = manager
        self._write_lock = asyncio.Lock()
        self._reported_token_support = False

    async def send(self, payload: dict[str, Any]) -> None:
        encoded = (json.dumps(payload, separators=(",", ":")) + "\n").encode("utf-8")
        async with self._write_lock:
            sys.stdout.buffer.write(encoded)
            sys.stdout.buffer.flush()

    async def _heartbeat(self, label: str, progress_token: Any, started: float) -> None:
        """Send a keep-alive notification every HEARTBEAT_SECONDS until cancelled.

        Uses notifications/progress when the client supplied a progressToken
        (progress must increase, so it counts heartbeats); otherwise falls back to
        a notifications/message log entry, which is valid because the server
        declares the logging capability.
        """
        beats = 0
        while True:
            await asyncio.sleep(HEARTBEAT_SECONDS)
            beats += 1
            elapsed = int(time.monotonic() - started)
            text = f"{label} still running ({elapsed}s elapsed)"
            if progress_token is not None:
                note = {
                    "jsonrpc": "2.0",
                    "method": "notifications/progress",
                    "params": {"progressToken": progress_token, "progress": beats, "message": text},
                }
            else:
                note = {
                    "jsonrpc": "2.0",
                    "method": "notifications/message",
                    "params": {"level": "info", "logger": SERVER_NAME, "data": text},
                }
            await self.send(note)

    @contextlib.asynccontextmanager
    async def _keep_alive(self, label: str, progress_token: Any):
        if HEARTBEAT_SECONDS <= 0:
            yield
            return
        task = asyncio.create_task(self._heartbeat(label, progress_token, time.monotonic()))
        try:
            yield
        finally:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    async def handle_message(self, msg: dict[str, Any]) -> None:
        req_id = msg.get("id")
        method = msg.get("method")
        params = msg.get("params") or {}

        # Notifications have no id and expect no response
        if req_id is None:
            return

        try:
            if method == "initialize":
                client_ver = params.get("protocolVersion")
                proto_ver = (
                    client_ver
                    if isinstance(client_ver, str) and client_ver
                    else DEFAULT_PROTOCOL_VERSION
                )
                result: Any = {
                    "protocolVersion": proto_ver,
                    "capabilities": {"tools": {}, "logging": {}},
                    "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                }
            elif method in ("ping", "logging/setLevel"):
                result = {}
            elif method == "tools/list":
                result = {"tools": TOOLS_SPEC}
            elif method == "tools/call":
                tool_name = params.get("name")
                arguments = params.get("arguments") or {}
                if not isinstance(arguments, dict):
                    raise ValueError("'arguments' must be an object")
                meta = params.get("_meta")
                progress_token = meta.get("progressToken") if isinstance(meta, dict) else None
                if not self._reported_token_support:
                    self._reported_token_support = True
                    print(
                        "Julia MCP: client "
                        + ("sends" if progress_token is not None else "does not send")
                        + " progress tokens; heartbeat via "
                        + ("notifications/progress" if progress_token is not None else "notifications/message")
                        + f" every {HEARTBEAT_SECONDS:g}s",
                        file=sys.stderr,
                        flush=True,
                    )
                try:
                    if tool_name == "julia_eval":
                        with _termux_wake_lock():
                            async with self._keep_alive("julia_eval", progress_token):
                                text = await call_julia_eval(self.manager, arguments)
                    elif tool_name == "julia_restart":
                        async with self._keep_alive("julia_restart", progress_token):
                            text = await call_julia_restart(self.manager, arguments)
                    elif tool_name == "julia_list_sessions":
                        text = await call_julia_list_sessions(self.manager)
                    else:
                        await self.send(
                            {
                                "jsonrpc": "2.0",
                                "id": req_id,
                                "error": {
                                    "code": -32602,
                                    "message": f"Unknown tool: {tool_name}",
                                },
                            }
                        )
                        return
                    result = {
                        "content": [{"type": "text", "text": text}],
                        "isError": False,
                    }
                except Exception as exc:
                    result = {
                        "content": [{"type": "text", "text": f"Error: {exc}"}],
                        "isError": True,
                    }
            else:
                await self.send(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "error": {
                            "code": -32601,
                            "message": f"Method not found: {method}",
                        },
                    }
                )
                return

            await self.send({"jsonrpc": "2.0", "id": req_id, "result": result})
        except Exception as exc:
            await self.send(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32603, "message": str(exc)},
                }
            )

    async def serve(self) -> None:
        loop = asyncio.get_running_loop()
        while True:
            raw = await loop.run_in_executor(None, sys.stdin.buffer.readline)
            if not raw:
                break
            line = raw.decode("utf-8", errors="replace").strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError as exc:
                await self.send(
                    {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {"code": -32700, "message": f"Parse error: {exc}"},
                    }
                )
                continue
            if isinstance(msg, dict):
                await self.handle_message(msg)


async def _run(julia_args: tuple[str, ...]) -> None:
    manager = SessionManager(julia_args=julia_args)
    server = StdioMCPServer(manager)
    print(f"Julia MCP log directory: {manager._log_dir}", file=sys.stderr, flush=True)
    try:
        await server.serve()
    finally:
        await manager.shutdown()


def main() -> None:
    if any(arg in ("-h", "--help") for arg in sys.argv[1:]):
        print(
            "Usage: julia_mcp_server.py [julia_args...]\n"
            "Zero-dependency stdio MCP server for persistent Revise-backed Julia sessions.\n"
            "Extra arguments are forwarded to the julia binary (default: --threads=2 --startup-file=no)."
        )
        return

    julia_args = tuple(sys.argv[1:]) if len(sys.argv) > 1 else DEFAULT_JULIA_ARGS
    try:
        asyncio.run(_run(julia_args))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
