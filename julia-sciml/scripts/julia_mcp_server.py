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
import fcntl
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from io import TextIOWrapper
from pathlib import Path
from typing import Any, Mapping

_UNSET: Any = object()


def _is_termux(env: Mapping[str, str] | None = None) -> bool:
    """Detect Android Termux environment without requiring Termux-only packages."""
    src = os.environ if env is None else env
    return bool(src.get("TERMUX_VERSION")) or "/com.termux/" in src.get("PREFIX", "")


def _parse_cpu_list(spec: str) -> set[int]:
    """Parse a Linux cpulist string such as '0-7' or '0,2-3'."""
    cpus: set[int] = set()
    for part in spec.strip().split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start_s, end_s = part.split("-", 1)
            start, end = int(start_s), int(end_s)
            if end >= start:
                cpus.update(range(start, end + 1))
        else:
            cpus.add(int(part))
    return cpus


def _detect_big_cores(
    cpu_root: Path = Path("/sys/devices/system/cpu"),
    status_path: Path = Path("/proc/self/status"),
) -> list[int]:
    """Return sorted big-core IDs on heterogeneous CPUs, or [] if uniform/unavailable."""
    freqs: dict[int, int] = {}
    if not cpu_root.is_dir():
        return []
    for entry in cpu_root.iterdir():
        match = re.fullmatch(r"cpu(\d+)", entry.name)
        if not match:
            continue
        freq_file = entry / "cpufreq" / "cpuinfo_max_freq"
        try:
            freqs[int(match.group(1))] = int(freq_file.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            continue
    if len(freqs) < 2 or len(set(freqs.values())) <= 1:
        return []
    peak = max(freqs.values())
    big = {cpu for cpu, freq in freqs.items() if freq == peak}
    try:
        status = status_path.read_text(encoding="utf-8")
        allowed_match = re.search(r"^Cpus_allowed_list:\s*(\S+)", status, re.MULTILINE)
        if allowed_match:
            allowed = _parse_cpu_list(allowed_match.group(1))
            big &= allowed
    except (OSError, ValueError):
        pass
    return sorted(big)


def _parse_thread_spec(spec: str) -> int:
    cleaned = spec.strip().lower()
    if not cleaned:
        return 2
    if "auto" in cleaned:
        return 999
    total = 0
    for part in cleaned.split(","):
        try:
            total += int(part.strip())
        except ValueError:
            return 2
    return total if total > 0 else 2


def _requested_threads(args: tuple[str, ...], env: Mapping[str, str]) -> int:
    spec: str | None = None
    i = 0
    while i < len(args):
        arg = args[i]
        if arg.startswith("--threads="):
            spec = arg.split("=", 1)[1]
        elif arg in ("--threads", "-t") and i + 1 < len(args):
            spec = args[i + 1]
            i += 1
        elif arg.startswith("-t") and len(arg) > 2:
            spec = arg[2:]
        i += 1
    if spec is None:
        spec = env.get("JULIA_NUM_THREADS", "")
    return _parse_thread_spec(spec)


def resolve_runtime_config(
    env: Mapping[str, str] | None = None,
    is_termux: bool | None = None,
) -> dict[str, Any]:
    """Resolve Termux-safe defaults with Arch-neutral behaviour elsewhere."""
    src = os.environ if env is None else env
    termux = _is_termux(src) if is_termux is None else is_termux

    raw_timeout = src.get("JULIA_MCP_DEFAULT_TIMEOUT", "").strip()
    if raw_timeout:
        parsed_timeout = float(raw_timeout)
        default_timeout: float | None = parsed_timeout if parsed_timeout > 0 else None
    else:
        default_timeout = 180.0 if termux else 60.0

    raw_max = src.get("JULIA_MCP_MAX_SESSIONS", "").strip()
    max_sessions = int(raw_max) if raw_max else (2 if termux else 0)

    raw_idle = src.get("JULIA_MCP_IDLE_TTL", "").strip()
    idle_ttl = float(raw_idle) if raw_idle else (900.0 if termux else 0.0)

    raw_trim = src.get("JULIA_MCP_IDLE_TRIM_TTL", "").strip()
    idle_trim_ttl = float(raw_trim) if raw_trim else (120.0 if termux else 0.0)

    raw_trim_rss = src.get("JULIA_MCP_TRIM_RSS_MIB", "").strip()
    trim_rss_mib = float(raw_trim_rss) if raw_trim_rss else (900.0 if termux else 0.0)

    raw_trim_frag = src.get("JULIA_MCP_TRIM_FRAG_MIB", "").strip()
    trim_frag_mib = float(raw_trim_frag) if raw_trim_frag else (64.0 if termux else 0.0)

    raw_grace = src.get("JULIA_MCP_SIGINT_GRACE", "").strip()
    sigint_grace = float(raw_grace) if raw_grace else 3.0

    if "JULIA_MCP_HEAP_SIZE_HINT" in src:
        raw_heap = src["JULIA_MCP_HEAP_SIZE_HINT"].strip()
        heap_size_hint: str | None = (
            None if raw_heap.lower() in ("", "off", "none", "default") else raw_heap
        )
    else:
        heap_size_hint = "1200M" if termux else None

    if "JULIA_MCP_OPT_LEVEL" in src:
        raw_opt = src["JULIA_MCP_OPT_LEVEL"].strip()
        lowered = raw_opt.lower()
        if lowered in ("", "off", "none", "default"):
            opt_level: str | None = None
        else:
            cleaned = raw_opt[2:] if raw_opt.startswith("-O") else raw_opt
            if cleaned not in ("0", "1", "2", "3"):
                raise ValueError(
                    f"Invalid JULIA_MCP_OPT_LEVEL={raw_opt!r} (expected 0-3, off, or empty)"
                )
            opt_level = cleaned
    else:
        opt_level = "1" if termux else None

    if "JULIA_MCP_BIG_CORES" in src:
        raw_big = src["JULIA_MCP_BIG_CORES"].strip().lower()
        big_cores = raw_big in ("1", "true", "yes", "on")
    else:
        big_cores = termux

    if "JULIA_MCP_SHARED_DAEMON" in src:
        raw_shared = src["JULIA_MCP_SHARED_DAEMON"].strip().lower()
        shared_daemon = raw_shared in ("1", "true", "yes", "on")
    else:
        shared_daemon = termux

    raw_daemon_dir = src.get("JULIA_MCP_DAEMON_DIR", "").strip()
    daemon_dir = Path(raw_daemon_dir).expanduser() if raw_daemon_dir else (Path.home() / ".cache" / "julia-mcp")

    raw_daemon_idle = src.get("JULIA_MCP_DAEMON_IDLE_TTL", "").strip()
    daemon_idle_ttl = float(raw_daemon_idle) if raw_daemon_idle else 60.0

    return {
        "is_termux": termux,
        "default_timeout": default_timeout,
        "max_sessions": max_sessions,
        "idle_ttl": idle_ttl,
        "idle_trim_ttl": idle_trim_ttl,
        "trim_rss_mib": trim_rss_mib,
        "trim_frag_mib": trim_frag_mib,
        "sigint_grace": sigint_grace,
        "heap_size_hint": heap_size_hint,
        "opt_level": opt_level,
        "big_cores": big_cores,
        "shared_daemon": shared_daemon,
        "daemon_dir": daemon_dir,
        "daemon_idle_ttl": daemon_idle_ttl,
    }


DEFAULT_TIMEOUT = resolve_runtime_config()["default_timeout"]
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
        opt_level: str | None = None,
        heap_size_hint: str | None = None,
        trim_rss_mib: float = 0.0,
        trim_frag_mib: float = 0.0,
        sigint_grace: float = 3.0,
        big_cores: bool | None = None,
        is_termux: bool | None = None,
    ) -> None:
        self.env_dir = env_dir
        self.sentinel = sentinel
        self.is_temp = is_temp
        self.is_test = is_test
        self.julia_args = julia_args
        self.julia_cmd = julia_cmd
        self.opt_level = opt_level
        self.heap_size_hint = heap_size_hint
        self.trim_rss_mib = trim_rss_mib
        self.trim_frag_mib = trim_frag_mib
        self.sigint_grace = sigint_grace
        self.is_termux = _is_termux() if is_termux is None else is_termux
        self.big_cores = self.is_termux if big_cores is None else big_cores
        self.process: asyncio.subprocess.Process | None = None
        self.lock = asyncio.Lock()
        self.last_used = time.monotonic()
        self._trimmed_since_use = False
        self._log_file = log_file

    def is_busy(self) -> bool:
        return self.lock.locked()

    def rss_mib(self) -> float | None:
        if self.process is None or self.process.returncode is not None:
            return None
        try:
            status = Path(f"/proc/{self.process.pid}/status").read_text(encoding="utf-8")
        except OSError:
            return None
        match = re.search(r"^VmRSS:\s*(\d+)\s*kB", status, flags=re.MULTILINE)
        if not match:
            return None
        return round(int(match.group(1)) / 1024.0, 1)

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

        has_opt_flag = any(
            a.startswith("-O") or a.startswith("--optimize")
            for a in (*self.julia_args, *extra_flags)
        )
        opt_args = (
            [f"-O{self.opt_level}"]
            if self.opt_level is not None and not has_opt_flag
            else []
        )

        has_heap_flag = any(
            a.startswith("--heap-size-hint")
            for a in (*self.julia_args, *extra_flags)
        )
        heap_args = (
            [f"--heap-size-hint={self.heap_size_hint}"]
            if self.heap_size_hint is not None and not has_heap_flag
            else []
        )

        cmd = [
            executable,
            *channel_args,
            *self.julia_args,
            *extra_flags,
            *opt_args,
            *heap_args,
            f"--project={self.project_path}",
        ]

        child_env = os.environ.copy()
        child_env.setdefault("NO_COLOR", "1")
        child_env.setdefault("TERM", "dumb")
        if self.is_termux:
            child_env.setdefault("OPENBLAS_NUM_THREADS", "1")
            child_env.setdefault("JULIA_IMAGE_THREADS", "1")
            child_env.setdefault("MALLOC_ARENA_MAX", "2")

        if self.big_cores and shutil.which("taskset"):
            cores = _detect_big_cores()
            nthreads = _requested_threads((*self.julia_args, *extra_flags), child_env)
            if cores and nthreads <= len(cores):
                cmd = ["taskset", "-c", ",".join(map(str, cores)), *cmd]

        self.process = await asyncio.create_subprocess_exec(
            *cmd,
            cwd=self.env_dir,
            env=child_env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            limit=64 * 1024 * 1024,
        )

        # Wait for Julia startup readiness
        await self._execute_raw("", timeout=120.0)

        # Keep SIGINT recoverable for soft timeouts and auto-load Revise
        await self._execute_raw(
            "try; Base.exit_on_sigint(false); catch; end; try; using Revise; catch; end",
            timeout=120.0,
        )
        self.last_used = time.monotonic()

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
            self.last_used = time.monotonic()
            self._trimmed_since_use = False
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
            try:
                output = await self._execute_raw(wrapped, timeout, soft_interrupt=True)
            finally:
                self.last_used = time.monotonic()
            if self._log_file and output:
                self._log_file.write(f"{output}\n\n")
                self._log_file.flush()
            if self.trim_rss_mib > 0 and self.is_alive():
                rss_before = self.rss_mib()
                if rss_before is not None and rss_before >= self.trim_rss_mib:
                    mem_so = Path.home() / ".local" / "lib" / "libtermux_mem.so"
                    arena_only_trimmed = False
                    if self.trim_frag_mib > 0 and mem_so.is_file():
                        frag_bytes = int(round(self.trim_frag_mib * 1024.0 * 1024.0))
                        frag_code = (
                            "using Libdl; "
                            f'let _h = dlopen("{mem_so}"); '
                            "try; _b = Ref{UInt64}(0); _a = Ref{UInt64}(0); "
                            f"ccall(dlsym(_h, :termux_trim_if_fragmented), Int32, (UInt64, Ptr{{UInt64}}, Ptr{{UInt64}}), UInt64({frag_bytes}), _b, _a); "
                            "finally; dlclose(_h); end; end; nothing"
                        )
                        try:
                            await self._execute_raw(frag_code, timeout=15.0, soft_interrupt=True)
                            rss_mid = self.rss_mib()
                            if rss_mid is not None and rss_mid < self.trim_rss_mib:
                                arena_only_trimmed = True
                                self._trimmed_since_use = True
                                print(
                                    f"Julia MCP: arena-only trim {self.env_dir} "
                                    f"(RSS {rss_before:.1f} -> {rss_mid:.1f} MiB, "
                                    f"frag_threshold={self.trim_frag_mib:.0f} MiB)",
                                    file=sys.stderr,
                                    flush=True,
                                )
                        except RuntimeError:
                            pass
                    if not arena_only_trimmed:
                        trim_code = (
                            "GC.gc(true); "
                            "try; ccall(:malloc_trim, Cint, (Csize_t,), 0); catch; end; "
                            "nothing"
                        )
                        try:
                            await self._execute_raw(trim_code, timeout=30.0, soft_interrupt=True)
                            self._trimmed_since_use = True
                            rss_after = self.rss_mib()
                            if rss_after is not None:
                                print(
                                    f"Julia MCP: high-watermark trim {self.env_dir} "
                                    f"(RSS {rss_before:.1f} -> {rss_after:.1f} MiB, "
                                    f"threshold={self.trim_rss_mib:.0f} MiB)",
                                    file=sys.stderr,
                                    flush=True,
                                )
                        except RuntimeError:
                            pass
            return output

    async def _execute_raw(
        self, code: str, timeout: float | None, *, soft_interrupt: bool = False
    ) -> str:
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
                    with contextlib.suppress(asyncio.TimeoutError):
                        await asyncio.wait_for(self.process.wait(), timeout=2.0)
                    rc = self.process.returncode
                    collected = "\n".join(lines)
                    if rc in (-9, 137):
                        reason = (
                            f"Julia process killed by SIGKILL (returncode={rc}) — "
                            "likely Android LMK / out-of-memory (OOM)."
                        )
                    else:
                        reason = (
                            f"Julia process died during execution (returncode={rc})."
                        )
                    raise RuntimeError(f"{reason}\nOutput before death:\n{collected}")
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
                if soft_interrupt and self.sigint_grace > 0 and self.is_alive():
                    try:
                        self.process.send_signal(signal.SIGINT)
                        recovered = await asyncio.wait_for(
                            read_until_sentinel(), timeout=self.sigint_grace
                        )
                        msg = (
                            f"Execution timed out after {timeout}s and was interrupted "
                            "via SIGINT (warm session preserved)."
                        )
                        if recovered:
                            msg += f"\n\nOutput before timeout:\n{recovered}"
                        return msg
                    except (asyncio.TimeoutError, ProcessLookupError, RuntimeError):
                        pass
                    if self.is_alive():
                        self.process.kill()
                        await self.process.wait()
                    partial = "\n".join(lines)
                    msg = (
                        f"Execution timed out after {timeout}s; SIGINT did not recover "
                        f"within {self.sigint_grace}s. Session killed; it will restart "
                        "on next call."
                    )
                    if partial:
                        msg += f"\n\nOutput before timeout:\n{partial}"
                    raise RuntimeError(msg)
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

    async def trim_memory(self) -> tuple[float | None, float | None]:
        """Run GC.gc(true) and glibc malloc_trim(0) without resetting idle_ttl."""
        if not self.is_alive() or self.is_busy():
            return (None, None)
        async with self.lock:
            if not self.is_alive():
                return (None, None)
            rss_before = self.rss_mib()
            code = (
                "GC.gc(true); "
                "try; ccall(:malloc_trim, Cint, (Csize_t,), 0); catch; end; "
                "nothing"
            )
            try:
                await self._execute_raw(code, timeout=30.0, soft_interrupt=True)
            except RuntimeError:
                return (rss_before, self.rss_mib())
            self._trimmed_since_use = True
            return (rss_before, self.rss_mib())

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
    def __init__(
        self,
        julia_args: tuple[str, ...] = DEFAULT_JULIA_ARGS,
        *,
        max_sessions: int | None = None,
        idle_ttl: float | None = None,
        idle_trim_ttl: float | None = None,
        trim_rss_mib: float | None = None,
        trim_frag_mib: float | None = None,
        default_timeout: Any = _UNSET,
        sigint_grace: float | None = None,
        heap_size_hint: Any = _UNSET,
        opt_level: Any = _UNSET,
        big_cores: bool | None = None,
        is_termux: bool | None = None,
    ) -> None:
        cfg = resolve_runtime_config(is_termux=is_termux)
        self.julia_args = julia_args
        self.is_termux: bool = cfg["is_termux"]
        self.max_sessions: int = (
            cfg["max_sessions"] if max_sessions is None else max_sessions
        )
        self.idle_ttl: float = cfg["idle_ttl"] if idle_ttl is None else idle_ttl
        self.idle_trim_ttl: float = (
            cfg["idle_trim_ttl"] if idle_trim_ttl is None else idle_trim_ttl
        )
        self.trim_rss_mib: float = (
            cfg["trim_rss_mib"] if trim_rss_mib is None else trim_rss_mib
        )
        self.trim_frag_mib: float = (
            cfg["trim_frag_mib"] if trim_frag_mib is None else trim_frag_mib
        )
        self.default_timeout: float | None = (
            cfg["default_timeout"] if default_timeout is _UNSET else default_timeout
        )
        self.sigint_grace: float = (
            cfg["sigint_grace"] if sigint_grace is None else sigint_grace
        )
        self.heap_size_hint: str | None = (
            cfg["heap_size_hint"] if heap_size_hint is _UNSET else heap_size_hint
        )
        self.opt_level: str | None = (
            cfg["opt_level"] if opt_level is _UNSET else opt_level
        )
        self.big_cores: bool = cfg["big_cores"] if big_cores is None else big_cores
        self._sessions: dict[str, JuliaSession] = {}
        self._create_locks: dict[str, asyncio.Lock] = {}
        self._global_lock = asyncio.Lock()
        self._log_dir = get_log_dir()
        self._log_dir.mkdir(parents=True, exist_ok=True)
        self._log_files: dict[str, TextIOWrapper] = {}
        atexit.register(self._close_logs)

    async def reap_idle(self) -> list[str]:
        now = time.monotonic()
        evicted: list[str] = []
        for key, session in list(self._sessions.items()):
            if not session.is_alive():
                await session.kill()
                self._sessions.pop(key, None)
                evicted.append(key)
                continue
            if (
                self.idle_ttl > 0
                and not session.is_busy()
                and (now - session.last_used) >= self.idle_ttl
            ):
                idle_s = now - session.last_used
                print(
                    f"Julia MCP: evicting idle session {session.env_dir} "
                    f"(idle {idle_s:.0f}s >= {self.idle_ttl:.0f}s)",
                    file=sys.stderr,
                    flush=True,
                )
                await session.kill()
                self._sessions.pop(key, None)
                evicted.append(key)
                continue
            if (
                self.idle_trim_ttl > 0
                and not session.is_busy()
                and not session._trimmed_since_use
                and (now - session.last_used) >= self.idle_trim_ttl
            ):
                rss_before, rss_after = await session.trim_memory()
                if rss_before is not None and rss_after is not None:
                    print(
                        f"Julia MCP: trimmed idle session {session.env_dir} "
                        f"(RSS {rss_before:.1f} -> {rss_after:.1f} MiB)",
                        file=sys.stderr,
                        flush=True,
                    )
        return evicted

    async def _evict_lru_if_needed(self, incoming_key: str) -> list[str]:
        if self.max_sessions <= 0:
            return []
        evicted: list[str] = []
        while True:
            live_others = [
                (key, session)
                for key, session in self._sessions.items()
                if key != incoming_key and session.is_alive()
            ]
            if len(live_others) < self.max_sessions:
                break
            candidates = [
                (key, session)
                for key, session in live_others
                if not session.is_busy()
            ]
            if not candidates:
                break
            victim_key, victim = min(candidates, key=lambda item: item[1].last_used)
            print(
                f"Julia MCP: evicting LRU session {victim.env_dir} "
                f"(cap={self.max_sessions})",
                file=sys.stderr,
                flush=True,
            )
            await victim.kill()
            self._sessions.pop(victim_key, None)
            evicted.append(victim_key)
        return evicted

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

            await self.reap_idle()
            await self._evict_lru_if_needed(key)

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
                opt_level=self.opt_level,
                heap_size_hint=self.heap_size_hint,
                trim_rss_mib=self.trim_rss_mib,
                trim_frag_mib=self.trim_frag_mib,
                sigint_grace=self.sigint_grace,
                big_cores=self.big_cores,
                is_termux=self.is_termux,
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
        now = time.monotonic()
        result: list[dict[str, Any]] = []
        for key, session in self._sessions.items():
            info: dict[str, Any] = {
                "env_path": session.env_dir,
                "alive": session.is_alive(),
                "temp": session.is_temp,
                "idle_s": round(max(0.0, now - session.last_used), 1),
            }
            rss = session.rss_mib()
            if rss is not None:
                info["rss_mib"] = rss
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
                    "description": "Timeout in seconds (default: 180 on Termux, 60 elsewhere; or JULIA_MCP_DEFAULT_TIMEOUT). Auto-disabled for Pkg operations or <= 0.",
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
            None if PKG_PATTERN.search(code) else manager.default_timeout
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


def _code_hash() -> str:
    try:
        return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:12]
    except OSError:
        return "unknown"


def _daemon_paths(
    daemon_dir: Path, julia_args: tuple[str, ...]
) -> tuple[Path, Path, Path, Path]:
    key = hashlib.sha256("\0".join(julia_args).encode("utf-8")).hexdigest()[:8]
    return (
        daemon_dir / f"d-{key}.sock",
        daemon_dir / f"d-{key}.start.lock",
        daemon_dir / f"d-{key}.run.lock",
        daemon_dir / f"d-{key}.log",
    )


def _format_sessions(sessions: list[dict[str, Any]], *, shared: bool = False) -> list[str]:
    lines: list[str] = []
    for s in sessions:
        status = "alive" if s["alive"] else "dead"
        tags = []
        if s.get("temp"):
            tags.append("temp")
        if shared:
            tags.append("shared")
        suffix = f" ({', '.join(tags)})" if tags else ""
        rss = f" rss={s['rss_mib']:.1f}MiB" if s.get("rss_mib") is not None else ""
        idle = f" idle={s['idle_s']:.0f}s" if s.get("idle_s") is not None else ""
        julia = f" julia_cmd={s['julia_cmd']}" if "julia_cmd" in s else ""
        log = f" log={s['log_file']}" if "log_file" in s else ""
        lines.append(f"  {s['env_path']}{suffix}: {status}{rss}{idle}{julia}{log}")
    return lines


async def call_julia_list_sessions(
    manager: SessionManager, daemon: SharedDaemonClient | None = None
) -> str:
    lines = _format_sessions(manager.list_sessions(), shared=False)
    if daemon is not None:
        info = await daemon.ping()
        if info is not None:
            remote = await daemon.list_sessions()
            lines.extend(_format_sessions(remote, shared=True))
    if not lines:
        return "No active Julia sessions."
    return "Active Julia sessions:\n" + "\n".join(lines)


class SharedDaemonClient:
    """Client talking to a per-config background daemon sharing warm Julia sessions."""

    def __init__(
        self,
        daemon_dir: Path,
        julia_args: tuple[str, ...],
        *,
        env_overrides: Mapping[str, str] | None = None,
    ) -> None:
        self.daemon_dir = daemon_dir
        self.julia_args = julia_args
        self.env_overrides = dict(env_overrides) if env_overrides else {}
        self.code_hash = _code_hash()
        self._daemon_proc: subprocess.Popen[Any] | None = None
        (
            self.sock_path,
            self.start_lock_path,
            self.run_lock_path,
            self.log_path,
        ) = _daemon_paths(daemon_dir, julia_args)

    async def _request(self, payload: dict[str, Any], *, timeout: float | None = 5.0) -> dict[str, Any]:
        reader, writer = await asyncio.wait_for(
            asyncio.open_unix_connection(str(self.sock_path), limit=8 * 1024 * 1024),
            timeout=5.0,
        )
        try:
            encoded = (json.dumps(payload, separators=(",", ":")) + "\n").encode("utf-8")
            writer.write(encoded)
            await writer.drain()
            raw = await (
                asyncio.wait_for(reader.readline(), timeout=timeout)
                if timeout is not None
                else reader.readline()
            )
            if not raw:
                raise RuntimeError("Shared Julia daemon closed connection unexpectedly.")
            resp = json.loads(raw.decode("utf-8", errors="replace"))
            if not isinstance(resp, dict):
                raise RuntimeError("Malformed response from shared Julia daemon.")
            return resp
        finally:
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()

    async def ping(self) -> dict[str, Any] | None:
        try:
            resp = await self._request({"action": "ping"}, timeout=2.0)
            return resp if resp.get("ok") else None
        except (FileNotFoundError, ConnectionRefusedError, OSError, asyncio.TimeoutError, RuntimeError):
            return None

    async def shutdown(self) -> bool:
        try:
            resp = await self._request({"action": "shutdown"}, timeout=5.0)
            ok = bool(resp.get("ok"))
        except (FileNotFoundError, ConnectionRefusedError, OSError, asyncio.TimeoutError, RuntimeError):
            return False
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            if await self.ping() is None:
                if self._daemon_proc is not None:
                    with contextlib.suppress(Exception):
                        self._daemon_proc.wait(timeout=5.0)
                    self._daemon_proc = None
                return ok
            await asyncio.sleep(0.1)
        if self._daemon_proc is not None:
            with contextlib.suppress(Exception):
                self._daemon_proc.wait(timeout=2.0)
            self._daemon_proc = None
        return ok

    async def ensure_started(self) -> dict[str, Any]:
        info = await self.ping()
        if info is not None:
            if (
                info.get("code_hash") == self.code_hash
                or info.get("sessions", 0) > 0
                or info.get("active_requests", 0) > 0
            ):
                return info
            await self.shutdown()

        self.daemon_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self.start_lock_path.open("a", encoding="utf-8") as lock_fh:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
            info = await self.ping()
            if info is not None:
                return info

            child_env = os.environ.copy()
            child_env.update(self.env_overrides)
            with self.log_path.open("ab") as log_fh:
                proc = subprocess.Popen(
                    [
                        sys.executable,
                        "-B",
                        str(Path(__file__).resolve()),
                        "--daemon",
                        "--daemon-dir",
                        str(self.daemon_dir),
                        "--",
                        *self.julia_args,
                    ],
                    env=child_env,
                    start_new_session=True,
                    stdin=subprocess.DEVNULL,
                    stdout=log_fh,
                    stderr=log_fh,
                )
            self._daemon_proc = proc

            deadline = time.monotonic() + 10.0
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    raise RuntimeError(
                        f"Shared Julia daemon exited early (rc={proc.returncode}). Check {self.log_path}"
                    )
                info = await self.ping()
                if info is not None:
                    return info
                await asyncio.sleep(0.1)
            raise RuntimeError(
                f"Timed out waiting for shared Julia daemon. Check {self.log_path}"
            )

    async def eval(self, args: dict[str, Any]) -> str:
        await self.ensure_started()
        resp = await self._request({"action": "eval", "args": args}, timeout=None)
        if not resp.get("ok"):
            raise RuntimeError(resp.get("error", "Shared daemon eval failed."))
        return str(resp.get("result", ""))

    async def restart(self, args: dict[str, Any]) -> str:
        info = await self.ping()
        if info is None:
            label = args.get("env_path") if args.get("env_path") is not None else "temp"
            return f"No active session for env_path={label} — nothing to restart."
        resp = await self._request({"action": "restart", "args": args}, timeout=30.0)
        if not resp.get("ok"):
            raise RuntimeError(resp.get("error", "Shared daemon restart failed."))
        return str(resp.get("result", ""))

    async def list_sessions(self) -> list[dict[str, Any]]:
        resp = await self._request({"action": "list"}, timeout=5.0)
        if not resp.get("ok"):
            return []
        sessions = resp.get("sessions", [])
        return sessions if isinstance(sessions, list) else []


class SharedDaemonServer:
    """Background Unix-socket server hosting shared Revise-backed Julia sessions."""

    def __init__(self, daemon_dir: Path, julia_args: tuple[str, ...]) -> None:
        self.daemon_dir = daemon_dir
        self.julia_args = julia_args
        self.code_hash = _code_hash()
        (
            self.sock_path,
            self.start_lock_path,
            self.run_lock_path,
            self.log_path,
        ) = _daemon_paths(daemon_dir, julia_args)
        self.manager = SessionManager(julia_args=julia_args)
        cfg = resolve_runtime_config()
        self.idle_ttl: float = cfg["daemon_idle_ttl"]
        self.active_requests = 0
        self.last_activity = time.monotonic()
        self._stop_event = asyncio.Event()

    async def _send_json(self, writer: asyncio.StreamWriter, payload: dict[str, Any]) -> None:
        writer.write((json.dumps(payload, separators=(",", ":")) + "\n").encode("utf-8"))
        await writer.drain()

    async def _handle_client(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        try:
            raw = await reader.readline()
            if not raw:
                return
            req = json.loads(raw.decode("utf-8", errors="replace"))
            action = req.get("action")
            args = req.get("args") or {}
            if action == "ping":
                await self._send_json(
                    writer,
                    {
                        "ok": True,
                        "pid": os.getpid(),
                        "code_hash": self.code_hash,
                        "sessions": len(self.manager._sessions),
                        "active_requests": self.active_requests,
                    },
                )
                return
            if action == "list":
                await self._send_json(
                    writer,
                    {
                        "ok": True,
                        "pid": os.getpid(),
                        "sessions": self.manager.list_sessions(),
                    },
                )
                return
            if action == "shutdown":
                await self._send_json(writer, {"ok": True, "result": "stopping"})
                self._stop_event.set()
                return

            self.active_requests += 1
            self.last_activity = time.monotonic()
            try:
                if action == "eval":
                    result = await call_julia_eval(self.manager, args)
                    await self._send_json(writer, {"ok": True, "result": result})
                elif action == "restart":
                    result = await call_julia_restart(self.manager, args)
                    await self._send_json(writer, {"ok": True, "result": result})
                else:
                    await self._send_json(
                        writer, {"ok": False, "error": f"Unknown action: {action}"}
                    )
            finally:
                self.active_requests -= 1
                self.last_activity = time.monotonic()
        except Exception as exc:
            with contextlib.suppress(Exception):
                await self._send_json(writer, {"ok": False, "error": str(exc)})
        finally:
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()

    async def _sweeper(self) -> None:
        positive = [
            t
            for t in (self.manager.idle_ttl, self.manager.idle_trim_ttl, self.idle_ttl)
            if t > 0
        ]
        interval = max(1.0, min(30.0, (min(positive) / 2.0) if positive else 30.0))
        while not self._stop_event.is_set():
            await asyncio.sleep(interval)
            await self.manager.reap_idle()
            if (
                self.idle_ttl > 0
                and self.active_requests == 0
                and not self.manager._sessions
                and (time.monotonic() - self.last_activity) >= self.idle_ttl
            ):
                print(
                    f"Julia MCP daemon: idle with no sessions for {self.idle_ttl:.0f}s, exiting",
                    file=sys.stderr,
                    flush=True,
                )
                self._stop_event.set()

    async def run(self) -> None:
        self.daemon_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        run_lock = self.run_lock_path.open("a", encoding="utf-8")
        try:
            fcntl.flock(run_lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            run_lock.close()
            return

        self.sock_path.unlink(missing_ok=True)
        server = await asyncio.start_unix_server(
            self._handle_client, path=str(self.sock_path), limit=8 * 1024 * 1024
        )
        os.chmod(self.sock_path, 0o600)
        print(
            f"Julia MCP daemon started pid={os.getpid()} sock={self.sock_path} "
            f"log_dir={self.manager._log_dir}",
            file=sys.stderr,
            flush=True,
        )
        sweeper = asyncio.create_task(self._sweeper())
        try:
            await self._stop_event.wait()
        finally:
            sweeper.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await sweeper
            server.close()
            with contextlib.suppress(Exception):
                await server.wait_closed()
            self.sock_path.unlink(missing_ok=True)
            await self.manager.shutdown()
            run_lock.close()


class StdioMCPServer:
    def __init__(
        self,
        manager: SessionManager,
        *,
        daemon: SharedDaemonClient | None = None,
    ) -> None:
        self.manager = manager
        self.daemon = daemon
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
                                if self.daemon is not None and arguments.get("env_path") is not None:
                                    text = await self.daemon.eval(arguments)
                                else:
                                    text = await call_julia_eval(self.manager, arguments)
                    elif tool_name == "julia_restart":
                        async with self._keep_alive("julia_restart", progress_token):
                            if self.daemon is not None and arguments.get("env_path") is not None:
                                text = await self.daemon.restart(arguments)
                            else:
                                text = await call_julia_restart(self.manager, arguments)
                    elif tool_name == "julia_list_sessions":
                        text = await call_julia_list_sessions(self.manager, daemon=self.daemon)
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


async def _idle_sweeper(manager: SessionManager) -> None:
    positive = [t for t in (manager.idle_ttl, manager.idle_trim_ttl) if t > 0]
    interval = max(1.0, min(60.0, min(positive) / 2.0))
    while True:
        await asyncio.sleep(interval)
        await manager.reap_idle()


async def _run(julia_args: tuple[str, ...]) -> None:
    cfg = resolve_runtime_config()
    manager = SessionManager(julia_args=julia_args)
    daemon: SharedDaemonClient | None = (
        SharedDaemonClient(cfg["daemon_dir"], julia_args)
        if cfg["shared_daemon"]
        else None
    )
    server = StdioMCPServer(manager, daemon=daemon)
    mode = f"shared daemon ({daemon.sock_path})" if daemon is not None else "local"
    print(f"Julia MCP mode: {mode} | log directory: {manager._log_dir}", file=sys.stderr, flush=True)
    sweeper: asyncio.Task[None] | None = None
    if manager.idle_ttl > 0 or manager.idle_trim_ttl > 0:
        sweeper = asyncio.create_task(_idle_sweeper(manager))
    try:
        await server.serve()
    finally:
        if sweeper is not None:
            sweeper.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await sweeper
        await manager.shutdown()


def _parse_daemon_cli(argv: list[str]) -> tuple[str | None, Path, tuple[str, ...]]:
    cfg = resolve_runtime_config()
    mode: str | None = None
    daemon_dir: Path = cfg["daemon_dir"]
    rest: list[str] = []
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--":
            rest.extend(argv[i + 1 :])
            break
        if arg in ("--daemon", "--daemon-status", "--daemon-stop"):
            mode = arg[2:]
        elif arg == "--daemon-dir" and i + 1 < len(argv):
            daemon_dir = Path(argv[i + 1]).expanduser()
            i += 1
        else:
            rest.append(arg)
        i += 1
    julia_args = tuple(rest) if rest else DEFAULT_JULIA_ARGS
    return mode, daemon_dir, julia_args


def main() -> None:
    if any(arg in ("-h", "--help") for arg in sys.argv[1:]):
        print(
            "Usage: julia_mcp_server.py [julia_args...]\n"
            "       julia_mcp_server.py --daemon|--daemon-status|--daemon-stop [--daemon-dir DIR] [-- julia_args...]\n"
            "Zero-dependency stdio MCP server for persistent Revise-backed Julia sessions.\n"
            "Extra arguments are forwarded to the julia binary (default: --threads=2 --startup-file=no)."
        )
        return

    mode, daemon_dir, julia_args = _parse_daemon_cli(sys.argv[1:])
    try:
        if mode == "daemon":
            asyncio.run(SharedDaemonServer(daemon_dir, julia_args).run())
            return
        if mode == "daemon-status":
            client = SharedDaemonClient(daemon_dir, julia_args)
            info = asyncio.run(client.ping())
            if info is None:
                print(f"stopped ({client.sock_path})")
            else:
                print(
                    f"running pid={info.get('pid')} sessions={info.get('sessions')} "
                    f"active={info.get('active_requests')} sock={client.sock_path}"
                )
            return
        if mode == "daemon-stop":
            client = SharedDaemonClient(daemon_dir, julia_args)
            stopped = asyncio.run(client.shutdown())
            print("stopped" if stopped else "not running")
            return
        asyncio.run(_run(julia_args))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
