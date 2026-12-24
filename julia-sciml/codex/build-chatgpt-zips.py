#!/usr/bin/env python3
"""Build the ChatGPT skill ZIPs in chatgpt/ from this repository's skills.

    python3 build-chatgpt-zips.py

Each ZIP holds one skill folder (SKILL.md, agents/, scripts/, references/),
ready for ChatGPT's Skills upload. Entries are sorted and timestamps fixed,
so rebuilding unchanged skills gives byte-identical ZIPs.
"""
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILLS = HERE.parent.parent / "skills"
NAMES = ("julia-cold-gate", "julia-perf-audit", "sciml-verify")
FIXED_TIME = (2026, 1, 1, 0, 0, 0)

out_dir = HERE / "chatgpt"
out_dir.mkdir(exist_ok=True)
for name in NAMES:
    root = SKILLS / name
    files = sorted(p for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    target = out_dir / f"{name}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in files:
            info = zipfile.ZipInfo(f"{name}/{p.relative_to(root).as_posix()}", FIXED_TIME)
            info.external_attr = (0o755 if p.suffix in (".py", ".sh") else 0o644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, p.read_bytes())
    print(f"{target.relative_to(HERE)}: {len(files)} file(s)")
