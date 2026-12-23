#!/usr/bin/env python3
"""Lightweight JSONL lead and outreach tracker for lostwave / lost-media hunts."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


VALID_STATUSES = ("unverified", "active", "contacted", "debunked", "confirmed")
VALID_TIERS = ("primary_fact", "hypothesis", "unverified_lore")


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log_path(base_dir: str) -> Path:
    return Path(base_dir).expanduser().resolve() / "leads.jsonl"


def read_leads(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    leads: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                leads.append(json.loads(line))
    return leads


def write_leads(path: Path, leads: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for item in leads:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")


def cmd_init(args: argparse.Namespace) -> int:
    path = log_path(args.dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.touch()
        print(f"Initialized empty lead ledger: {path}")
    else:
        print(f"Lead ledger already exists: {path}")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    path = log_path(args.dir)
    leads = read_leads(path)
    next_id = (max((int(item["id"]) for item in leads), default=0) + 1)
    tags = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else []
    now = utc_now()

    entry = {
        "id": next_id,
        "created_at": now,
        "updated_at": now,
        "title": args.title,
        "entity": args.entity,
        "status": args.status,
        "tier": args.tier,
        "source": args.source,
        "contact": args.contact or "",
        "tags": tags,
        "notes": args.notes or "",
    }
    leads.append(entry)
    write_leads(path, leads)
    print(f"Added lead #{next_id} [{args.status}/{args.tier}]: {args.title}")
    return 0


def cmd_update(args: argparse.Namespace) -> int:
    path = log_path(args.dir)
    leads = read_leads(path)
    target = next((item for item in leads if int(item["id"]) == args.id), None)
    if target is None:
        print(f"ERROR: lead #{args.id} not found in {path}", file=sys.stderr)
        return 1

    if args.status:
        target["status"] = args.status
    if args.tier:
        target["tier"] = args.tier
    if args.contact is not None:
        target["contact"] = args.contact
    if args.source is not None:
        target["source"] = args.source
    if args.notes:
        existing = target.get("notes", "").strip()
        target["notes"] = f"{existing}; {args.notes}".strip("; ") if existing else args.notes
    target["updated_at"] = utc_now()

    write_leads(path, leads)
    print(f"Updated lead #{args.id} -> status={target['status']}, tier={target['tier']}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    path = log_path(args.dir)
    leads = read_leads(path)
    filtered = [
        item
        for item in leads
        if (not args.status or item.get("status") == args.status)
        and (not args.tier or item.get("tier") == args.tier)
        and (not args.tag or args.tag in item.get("tags", []))
    ]
    if args.json:
        print(json.dumps(filtered, indent=2, ensure_ascii=False))
        return 0
    if not filtered:
        print("No matching leads.")
        return 0
    for item in filtered:
        print(
            f"#{item['id']} [{item['status']} | {item['tier']}] "
            f"{item['title']} — {item['entity']} (src: {item['source']})"
        )
    return 0


def cmd_check_contact(args: argparse.Namespace) -> int:
    path = log_path(args.dir)
    leads = read_leads(path)
    needle = args.query.lower().strip()
    matches = [
        item
        for item in leads
        if needle in str(item.get("entity", "")).lower()
        or needle in str(item.get("contact", "")).lower()
        or needle in str(item.get("title", "")).lower()
    ]
    if not matches:
        print(f"CLEAR: no prior lead or outreach record matching '{args.query}'.")
        return 0

    print(f"WARNING: found {len(matches)} existing record(s) matching '{args.query}':")
    for item in matches:
        print(
            f"  - #{item['id']} [{item['status']}] {item['entity']} "
            f"(contact: {item.get('contact') or '—'}, updated: {item['updated_at']})"
        )
    return 0


def cmd_export_md(args: argparse.Namespace) -> int:
    path = log_path(args.dir)
    leads = read_leads(path)
    out_path = Path(args.out).expanduser().resolve() if args.out else path.parent / "CASEFILE.md"

    sections = [
        ("confirmed", "Confirmed Matches"),
        ("active", "Active Leads"),
        ("contacted", "Outreach Sent / Awaiting Reply"),
        ("unverified", "Unverified / Triage Queue"),
        ("debunked", "Ruled Out / Debunked"),
    ]

    lines = [
        "# Lostwave Casefile",
        "",
        f"- **Updated:** {utc_now()}",
        f"- **Total logged leads:** {len(leads)}",
        "",
    ]

    for status_key, heading in sections:
        group = [item for item in leads if item.get("status") == status_key]
        lines.append(f"## {heading} ({len(group)})")
        lines.append("")
        if not group:
            lines.append("_None logged._")
            lines.append("")
            continue
        lines.append("| ID | Title | Entity | Tier | Source | Contact | Notes |")
        lines.append("| :---: | :--- | :--- | :--- | :--- | :--- | :--- |")
        for item in group:
            esc = lambda val: str(val).replace("\n", " ").replace("|", r"\|")
            lines.append(
                f"| #{item['id']} | {esc(item['title'])} | {esc(item['entity'])} | "
                f"`{item['tier']}` | {esc(item['source'])} | {esc(item.get('contact') or '—')} | {esc(item.get('notes', ''))} |"
            )
        lines.append("")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Exported casefile -> {out_path}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage lostwave investigation leads.")
    parser.add_argument("--dir", required=True, help="Case directory storing leads.jsonl")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Initialize leads.jsonl")
    p_init.set_defaults(func=cmd_init)

    p_add = sub.add_parser("add", help="Add a new lead")
    p_add.add_argument("--title", required=True, help="Short lead summary")
    p_add.add_argument("--entity", required=True, help="Band, artist, label, or person")
    p_add.add_argument("--status", choices=VALID_STATUSES, default="unverified")
    p_add.add_argument("--tier", choices=VALID_TIERS, default="hypothesis")
    p_add.add_argument("--source", required=True, help="Primary evidence or provenance URL/citation")
    p_add.add_argument("--contact", default="", help="Email, handle, or contact channel")
    p_add.add_argument("--tags", default="", help="Comma-separated tags")
    p_add.add_argument("--notes", default="", help="Context or reasoning")
    p_add.set_defaults(func=cmd_add)

    p_upd = sub.add_parser("update", help="Update an existing lead")
    p_upd.add_argument("--id", type=int, required=True, help="Lead ID")
    p_upd.add_argument("--status", choices=VALID_STATUSES)
    p_upd.add_argument("--tier", choices=VALID_TIERS)
    p_upd.add_argument("--source")
    p_upd.add_argument("--contact")
    p_upd.add_argument("--notes", default="", help="Appended note")
    p_upd.set_defaults(func=cmd_update)

    p_ls = sub.add_parser("list", help="List leads with optional filters")
    p_ls.add_argument("--status", choices=VALID_STATUSES)
    p_ls.add_argument("--tier", choices=VALID_TIERS)
    p_ls.add_argument("--tag")
    p_ls.add_argument("--json", action="store_true")
    p_ls.set_defaults(func=cmd_list)

    p_chk = sub.add_parser("check-contact", help="Check if an entity/contact was already logged")
    p_chk.add_argument("--query", required=True, help="Name, band, email, or handle substring")
    p_chk.set_defaults(func=cmd_check_contact)

    p_exp = sub.add_parser("export-md", help="Export grouped Markdown CASEFILE.md")
    p_exp.add_argument("--out", help="Output Markdown path (default: <dir>/CASEFILE.md)")
    p_exp.set_defaults(func=cmd_export_md)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
