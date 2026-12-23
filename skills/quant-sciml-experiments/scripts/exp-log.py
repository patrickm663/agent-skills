#!/data/data/com.termux/files/usr/bin/env python3
"""Lightweight local JSONL experiment tracker for SciML and quant research."""

import argparse
import csv
import datetime as dt
import json
import os
import pathlib
import subprocess
import sys
import uuid


def parse_value(raw: str):
    low = raw.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    try:
        if "." not in raw and "e" not in low:
            return int(raw)
        return float(raw)
    except ValueError:
        return raw


def parse_kv(items: list[str] | None) -> dict:
    out = {}
    for item in items or []:
        if "=" not in item:
            raise SystemExit(f"Expected key=value, got '{item}'")
        k, v = item.split("=", 1)
        out[k.strip()] = parse_value(v.strip())
    return out


def git_head() -> str | None:
    try:
        res = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, timeout=3, check=False,
        )
        return res.stdout.strip() if res.returncode == 0 else None
    except OSError:
        return None


def ledger_path(exp_dir: str) -> pathlib.Path:
    return pathlib.Path(exp_dir).expanduser() / "runs.jsonl"


def read_runs(path: pathlib.Path) -> list[dict]:
    if not path.exists():
        raise SystemExit(f"Ledger not found: {path}. Run 'init' or 'log' first.")
    runs = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            runs.append(json.loads(line))
    return runs


def cmd_init(args: argparse.Namespace) -> int:
    path = ledger_path(args.dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(exist_ok=True)
    print(f"Initialized experiment ledger: {path}")
    return 0


def cmd_log(args: argparse.Namespace) -> int:
    path = ledger_path(args.dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "run_id": uuid.uuid4().hex[:8],
        "timestamp_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "name": args.name,
        "kind": args.kind,
        "seed": args.seed,
        "git_commit": git_head(),
        "params": parse_kv(args.params),
        "metrics": parse_kv(args.metrics),
        "tags": [t.strip() for t in (args.tags or "").split(",") if t.strip()],
        "artifacts": args.artifacts or [],
        "notes": args.notes or "",
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")
    print(f"Logged run {record['run_id']} ({record['name']}) -> {path}")
    return 0


def filter_and_sort(
    runs: list[dict], kind: str | None, metric: str | None, asc: bool
) -> list[dict]:
    filtered = [r for r in runs if not kind or r.get("kind") == kind]
    if metric:
        def key_fn(r):
            val = r.get("metrics", {}).get(metric)
            if isinstance(val, (int, float)):
                return (0, float(val) if asc else -float(val))
            return (1, 0.0)
        filtered = sorted(filtered, key=key_fn)
    return filtered


def cmd_compare(args: argparse.Namespace) -> int:
    runs = read_runs(ledger_path(args.dir))
    asc = args.asc and not args.desc
    runs = filter_and_sort(runs, args.kind, args.sort, asc)[: args.limit]
    if not runs:
        print("No matching runs.")
        return 0

    metric_keys = sorted({k for r in runs for k in r.get("metrics", {})})
    param_keys = sorted({k for r in runs for k in r.get("params", {})})
    headers = ["run_id", "kind", "name", "timestamp_utc"] + [f"p:{k}" for k in param_keys] + [f"m:{k}" for k in metric_keys]
    rows = []
    for r in runs:
        row = [
            r.get("run_id", ""),
            r.get("kind", ""),
            r.get("name", ""),
            r.get("timestamp_utc", ""),
        ]
        row.extend(str(r.get("params", {}).get(k, "")) for k in param_keys)
        row.extend(str(r.get("metrics", {}).get(k, "")) for k in metric_keys)
        rows.append(row)

    print("| " + " | ".join(headers) + " |")
    print("| " + " | ".join(["---"] * len(headers)) + " |")
    for row in rows:
        print("| " + " | ".join(row) + " |")
    return 0


def cmd_best(args: argparse.Namespace) -> int:
    runs = read_runs(ledger_path(args.dir))
    asc = args.asc and not args.desc
    candidates = [
        r for r in filter_and_sort(runs, args.kind, args.metric, asc)
        if isinstance(r.get("metrics", {}).get(args.metric), (int, float))
    ]
    if not candidates:
        raise SystemExit(f"No runs with numeric metric '{args.metric}'.")
    print(json.dumps(candidates[0], indent=2))
    return 0


def cmd_export_csv(args: argparse.Namespace) -> int:
    runs = read_runs(ledger_path(args.dir))
    param_keys = sorted({k for r in runs for k in r.get("params", {})})
    metric_keys = sorted({k for r in runs for k in r.get("metrics", {})})
    out_path = pathlib.Path(args.out).expanduser()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = (
        ["run_id", "timestamp_utc", "name", "kind", "seed", "git_commit", "tags", "notes"]
        + [f"param_{k}" for k in param_keys]
        + [f"metric_{k}" for k in metric_keys]
    )
    with out_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for r in runs:
            flat = {
                "run_id": r.get("run_id", ""),
                "timestamp_utc": r.get("timestamp_utc", ""),
                "name": r.get("name", ""),
                "kind": r.get("kind", ""),
                "seed": r.get("seed", ""),
                "git_commit": r.get("git_commit", ""),
                "tags": ",".join(r.get("tags", [])),
                "notes": r.get("notes", ""),
            }
            for k in param_keys:
                flat[f"param_{k}"] = r.get("params", {}).get(k, "")
            for k in metric_keys:
                flat[f"metric_{k}"] = r.get("metrics", {}).get(k, "")
            writer.writerow(flat)
    print(f"Exported {len(runs)} runs to {out_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    default_dir = os.environ.get("SCIML_EXP_DIR", "./experiments")
    parser = argparse.ArgumentParser(description="Local SciML & quant experiment logger.")
    parser.add_argument("--dir", default=default_dir, help=f"Experiment directory (default: {default_dir})")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Initialize runs.jsonl ledger")
    p_init.set_defaults(func=cmd_init)

    p_log = sub.add_parser("log", help="Append a run record to runs.jsonl")
    p_log.add_argument("--name", required=True, help="Run name")
    p_log.add_argument("--kind", choices=["sciml", "quant"], required=True, help="Experiment kind")
    p_log.add_argument("--params", nargs="*", help="Parameters as key=value pairs")
    p_log.add_argument("--metrics", nargs="*", help="Metrics as key=value pairs")
    p_log.add_argument("--seed", type=int, help="Random seed")
    p_log.add_argument("--tags", help="Comma-separated tags")
    p_log.add_argument("--artifacts", nargs="*", help="Associated file paths")
    p_log.add_argument("--notes", help="Short summary note")
    p_log.set_defaults(func=cmd_log)

    p_cmp = sub.add_parser("compare", help="Display runs as a markdown comparison table")
    p_cmp.add_argument("--kind", choices=["sciml", "quant"], help="Filter by kind")
    p_cmp.add_argument("--sort", help="Metric name to sort by")
    p_cmp.add_argument("--asc", action="store_true", help="Sort ascending")
    p_cmp.add_argument("--desc", action="store_true", help="Sort descending (default)")
    p_cmp.add_argument("--limit", type=int, default=20, help="Max rows to display")
    p_cmp.set_defaults(func=cmd_compare)

    p_best = sub.add_parser("best", help="Print the best run by a metric")
    p_best.add_argument("--metric", required=True, help="Metric name")
    p_best.add_argument("--kind", choices=["sciml", "quant"], help="Filter by kind")
    p_best.add_argument("--asc", action="store_true", help="Lower is better (e.g. loss)")
    p_best.add_argument("--desc", action="store_true", help="Higher is better (default)")
    p_best.set_defaults(func=cmd_best)

    p_exp = sub.add_parser("export-csv", help="Export runs.jsonl to flattened CSV")
    p_exp.add_argument("--out", required=True, help="Output CSV path")
    p_exp.set_defaults(func=cmd_export_csv)

    return parser


if __name__ == "__main__":
    cli = build_parser()
    parsed = cli.parse_args()
    sys.exit(parsed.func(parsed))
