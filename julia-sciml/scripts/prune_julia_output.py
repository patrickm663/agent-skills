#!/data/data/com.termux/files/usr/bin/env python3
"""PostToolUse hook: strip ANSI/CR spam and prune Julia/SciML stacktraces.
Spills full logs to $JULIA_SCIML_LOG_DIR (default: <tempdir>/julia-sciml-logs; Arch & Termux safe).
"""

import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

MAX_LINES = 40
HEAD_LINES = 10
TAIL_LINES = 25

ANSI_RE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")
ERROR_MARKERS = re.compile(
    r"(^ERROR:|^Stacktrace:|LoadError:|MethodError:|DimensionMismatch:|BoundsError:|DomainError:|AssertionError:)",
    re.MULTILINE,
)
FRAME_START_RE = re.compile(r"^\s*\[\d+\]\s+")
ALREADY_PRUNED_MARKER = "[full trace:"
INTERNAL_FRAME_HINTS = (
    "/base/",
    "/stdlib/",
    "/.julia/packages/",
    "@ Base",
    "@ Core",
    "@ SciMLBase",
    "@ OrdinaryDiffEq",
    "@ DiffEqBase",
    "@ Zygote",
    "@ Mooncake",
    "@ Enzyme",
    "@ ForwardDiff",
    "@ ReverseDiff",
    "@ Turing",
    "@ DynamicPPL",
    "@ AbstractMCMC",
    "@ Pkg",
)


def get_log_dir() -> Path:
    override = os.environ.get("JULIA_SCIML_LOG_DIR") or os.environ.get("AGY_LOG_DIR")
    if override:
        return Path(override)
    return Path(tempfile.gettempdir()) / "julia-sciml-logs"


def is_julia_call(payload: dict) -> bool:
    tc = payload.get("toolCall") or {}
    name = tc.get("name") or ""
    args = tc.get("args") or {}

    if name.startswith("mcp_julia-sciml_julia_"):
        return True
    if name == "call_mcp_tool":
        server = str(args.get("ServerName") or "").lower()
        return "julia" in server
    if name == "run_command":
        cmd = str(args.get("CommandLine") or args.get("command") or "")
        return bool(re.search(r"(^|[;&|\s])julia(\s|$)", cmd))
    return False


def clean_terminal_noise(text: str) -> str:
    text = ANSI_RE.sub("", text)
    cleaned_lines = []
    for raw_line in text.split("\n"):
        if "\r" in raw_line:
            segments = [s for s in raw_line.split("\r") if s.strip()]
            raw_line = segments[-1] if segments else ""
        cleaned_lines.append(raw_line.rstrip())

    out = []
    blanks = 0
    for line in cleaned_lines:
        if not line:
            blanks += 1
            if blanks <= 2:
                out.append(line)
        else:
            blanks = 0
            out.append(line)
    return "\n".join(out).strip()


def spill_log(raw: str, prefix: str = "julia") -> Path:
    log_dir = get_log_dir()
    log_dir.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d-%H%M%S")
    path = log_dir / f"{prefix}-{ts}-{os.getpid()}.log"
    path.write_text(raw, encoding="utf-8", errors="replace")
    return path


def prune_stacktrace(text: str, cwd: str, log_path: Path) -> str:
    lines = text.splitlines()
    try:
        st_idx = next(i for i, l in enumerate(lines) if l.strip().startswith("Stacktrace:"))
    except StopIteration:
        if len(lines) <= MAX_LINES:
            return text
        kept = (
            lines[:28]
            + [f"[... {len(lines) - 38} lines omitted — full log: {log_path} ...]"]
            + lines[-10:]
        )
        return "\n".join(kept)

    header = lines[: min(st_idx, 12)]
    if st_idx > 12:
        header.append(f"[... {st_idx - 12} error-header lines omitted ...]")
    header.append(lines[st_idx])

    frames: list[list[str]] = []
    trailing: list[str] = []
    cur: list[str] = []
    in_frames = True
    for line in lines[st_idx + 1 :]:
        if in_frames and FRAME_START_RE.match(line):
            if cur:
                frames.append(cur)
            cur = [line]
        elif in_frames and cur and (
            line.startswith(" ") or line.startswith("\t") or line.strip().startswith("@")
        ):
            cur.append(line)
        else:
            if cur:
                frames.append(cur)
                cur = []
                in_frames = False
            trailing.append(line)
    if cur:
        frames.append(cur)

    cwd_norm = cwd.rstrip("/") if cwd else ""

    def is_repo_frame(frame_lines: list[str]) -> bool:
        joined = "\n".join(frame_lines)
        if cwd_norm and cwd_norm in joined:
            return True
        return not any(h in joined for h in INTERNAL_FRAME_HINTS)

    keep_idx: set[int] = set()
    for i, fr in enumerate(frames):
        if i < 2 or is_repo_frame(fr):
            keep_idx.add(i)
            if i > 0 and is_repo_frame(fr):
                keep_idx.add(i - 1)

    rendered = list(header)
    omitted = 0
    for i, fr in enumerate(frames):
        if i in keep_idx:
            if omitted:
                rendered.append(f"  [... {omitted} internal frames omitted ...]")
                omitted = 0
            rendered.extend(fr)
        else:
            omitted += 1
    if omitted:
        rendered.append(f"  [... {omitted} internal frames omitted ...]")

    if trailing:
        rendered.extend(trailing[:6])

    if len(rendered) > MAX_LINES:
        rendered = rendered[: MAX_LINES - 1]
    rendered.append(f"[full trace: {log_path}]")
    return "\n".join(rendered)


def extract_tool_output(payload: dict) -> str | None:
    """Extract tool output from payload or transcript_full.jsonl fallback."""
    for key in ("result", "toolResult", "output", "toolOutput", "toolResponse"):
        val = payload.get(key)
        if isinstance(val, str):
            return val
        if isinstance(val, dict):
            for subkey in ("content", "output", "result"):
                subval = val.get(subkey)
                if isinstance(subval, str):
                    return subval

    transcript_path = payload.get("transcriptPath")
    step_idx = payload.get("stepIdx")
    if not isinstance(transcript_path, str) or not transcript_path or step_idx is None:
        return None

    full_path = os.path.join(os.path.dirname(transcript_path), "transcript_full.jsonl")
    target_path = next((p for p in (full_path, transcript_path) if os.path.isfile(p)), None)
    if not target_path:
        return None

    matched_content = None
    with open(target_path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue
            idx = obj.get("step_index")
            if idx is None:
                idx = obj.get("stepIdx")
            if idx == step_idx:
                content = obj.get("content")
                if isinstance(content, str):
                    matched_content = content

    return matched_content


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        print("{}")
        return

    if not is_julia_call(payload):
        print("{}")
        return

    raw = extract_tool_output(payload)
    if not isinstance(raw, str) or not raw or ALREADY_PRUNED_MARKER in raw or "COLD_GATE [" in raw:
        print("{}")
        return

    cleaned = clean_terminal_noise(raw)
    lines = cleaned.splitlines()
    cwd = payload.get("cwd") or ""

    if ERROR_MARKERS.search(cleaned) and (len(lines) > 20 or "Stacktrace:" in cleaned):
        log_path = spill_log(raw, prefix="julia-err")
        pruned = prune_stacktrace(cleaned, cwd, log_path)
        print(json.dumps({"overwriteResult": pruned}))
        return

    if len(lines) > MAX_LINES or len(cleaned) > 4000:
        log_path = spill_log(raw, prefix="julia-out")
        omitted = max(0, len(lines) - HEAD_LINES - TAIL_LINES)
        if omitted > 0:
            body = (
                lines[:HEAD_LINES]
                + [f"[... {omitted} lines omitted — full log: {log_path} ...]"]
                + lines[-TAIL_LINES:]
            )
            pruned = "\n".join(body)
        else:
            pruned = cleaned[:3600] + f"\n[... truncated — full log: {log_path} ...]"
        print(json.dumps({"overwriteResult": pruned}))
        return

    if cleaned != raw:
        print(json.dumps({"overwriteResult": cleaned}))
    else:
        print("{}")


if __name__ == "__main__":
    main()
