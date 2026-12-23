#!/usr/bin/env python3
"""Check git commit messages against the "Type: subject" convention.

Usage:
    check_commit_msg.py FILE                 # check a message file (commit-msg hook mode)
    check_commit_msg.py --message "Feat: x"  # check one message string
    check_commit_msg.py --range A..B         # check every commit in a git revision range
    check_commit_msg.py --install-hook       # install as this repository's commit-msg hook

Exits 0 when every message passes and 1 otherwise. Standard library only.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

TYPES = ("Feat", "Fix", "Docs", "Refactor", "Perf", "Test", "Build", "CI", "Style", "Chore", "Revert")
MAX_HEADER = 72
MAX_BODY_LINE = 72

HEADER_RE = re.compile(
    r"^(?P<type>[A-Za-z]+)"          # type
    r"(?:\((?P<scope>[^()\s]+)\))?"  # optional (scope)
    r"(?P<breaking>!)?"              # optional breaking marker
    r": (?P<subject>.+)$"
)
# Headers git or tooling generates; they are rewritten or expected as-is.
PASSTHROUGH_RE = re.compile(r'^(Merge |Revert "|fixup! |squash! |amend! )')
PAST_TENSE_RE = re.compile(r"^(added|fixed|updated|removed|changed|improved|created|deleted|renamed|moved)\b", re.I)
VAGUE = {"update", "updates", "fix", "fixes", "changes", "stuff", "wip", "misc", "tweaks", "bug"}


def clean_lines(text: str) -> list[str]:
    """Drop git comment lines and anything below the scissors line."""
    out: list[str] = []
    for line in text.splitlines():
        if line.startswith("# ------------------------ >8 ------------------------"):
            break
        if line.startswith("#"):
            continue
        out.append(line.rstrip())
    while out and not out[0].strip():
        out.pop(0)
    while out and not out[-1].strip():
        out.pop()
    return out


def check_message(text: str) -> list[str]:
    lines = clean_lines(text)
    if not lines:
        return ["message is empty"]
    header = lines[0]
    if PASSTHROUGH_RE.match(header):
        return []

    problems: list[str] = []
    m = HEADER_RE.match(header)
    if not m:
        problems.append(
            f"header {header!r} is not 'Type: subject' or 'Type(scope): subject' "
            f"(types: {', '.join(TYPES)})"
        )
    else:
        typ, subject = m.group("type"), m.group("subject")
        if typ not in TYPES:
            fixed = next((t for t in TYPES if t.lower() == typ.lower()), None)
            hint = f"; did you mean {fixed!r}?" if fixed else ""
            problems.append(f"type {typ!r} is not one of {', '.join(TYPES)}{hint}")
        if subject != subject.strip():
            problems.append("subject has leading or trailing spaces")
        if subject.rstrip().endswith("."):
            problems.append("subject ends with a full stop")
        if PAST_TENSE_RE.match(subject):
            problems.append(f"subject starts with past tense ({subject.split()[0]!r}); use the imperative")
        if subject.strip().lower().rstrip(".") in VAGUE:
            problems.append(f"subject {subject!r} is too vague to be useful")
    if len(header) > MAX_HEADER:
        problems.append(f"header is {len(header)} characters (limit {MAX_HEADER})")

    if len(lines) > 1 and lines[1].strip():
        problems.append("second line must be blank, separating header from body")
    for n, line in enumerate(lines[2:], start=3):
        # Long URLs, trailers and indented code or quotes are allowed to run over.
        if len(line) > MAX_BODY_LINE and not re.search(r"https?://|^\s|^[A-Za-z-]+: ", line):
            problems.append(f"body line {n} is {len(line)} characters (wrap at {MAX_BODY_LINE})")
            break
    return problems


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def check_range(rev_range: str) -> int:
    try:
        shas = git("rev-list", "--reverse", rev_range).split()
    except subprocess.CalledProcessError as exc:
        print(f"error: git rev-list {rev_range} failed: {exc.stderr.strip()}", file=sys.stderr)
        return 2
    failures = 0
    for sha in shas:
        problems = check_message(git("log", "-1", "--format=%B", sha))
        header = git("log", "-1", "--format=%s", sha).strip()
        if problems:
            failures += 1
            print(f"FAIL  {sha[:7]} {header}")
            for p in problems:
                print(f"        - {p}")
        else:
            print(f"ok    {sha[:7]} {header}")
    print(f"{len(shas)} commit(s) checked, {failures} with problems")
    return 1 if failures else 0


def report(problems: list[str], label: str) -> int:
    if not problems:
        return 0
    print(f"Commit message rejected ({label}):", file=sys.stderr)
    for p in problems:
        print(f"  - {p}", file=sys.stderr)
    print("Expected e.g. 'Feat: add agent detection' or 'Fix(sync): keep real folders intact'.", file=sys.stderr)
    return 1


def install_hook() -> int:
    try:
        hooks = Path(git("rev-parse", "--git-path", "hooks").strip())
    except subprocess.CalledProcessError:
        print("error: not inside a git repository", file=sys.stderr)
        return 2
    hook = hooks / "commit-msg"
    if hook.exists():
        print(f"error: {hook} already exists; not overwriting it", file=sys.stderr)
        return 1
    hooks.mkdir(parents=True, exist_ok=True)
    script = Path(__file__).resolve()
    hook.write_text(f'#!/bin/sh\nexec python3 "{script}" "$1"\n', encoding="utf-8")
    hook.chmod(0o755)
    print(f"installed {hook} -> {script}")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("file", nargs="?", help="commit message file, as passed to a commit-msg hook")
    group.add_argument("--message", "-m", help="a commit message to check")
    group.add_argument("--range", dest="rev_range", help="git revision range, e.g. origin/main..HEAD")
    group.add_argument("--install-hook", action="store_true", help="install as .git/hooks/commit-msg")
    args = ap.parse_args(argv)

    if args.install_hook:
        return install_hook()
    if args.rev_range:
        return check_range(args.rev_range)
    if args.message is not None:
        return report(check_message(args.message), "--message")
    return report(check_message(Path(args.file).read_text(encoding="utf-8")), args.file)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
