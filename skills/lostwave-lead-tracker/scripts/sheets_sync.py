#!/usr/bin/env python3
"""Two-way Google Sheets sync for lostwave-lead-tracker leads.jsonl."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_SA_CREDS = Path("~/.config/gspread/service_account.json").expanduser()
DEFAULT_OAUTH_CREDS = Path("~/.config/gspread/credentials.json").expanduser()
DEFAULT_OAUTH_TOKEN = Path("~/.config/gspread/authorized_user.json").expanduser()
SHEET_ID_RE = re.compile(r"/spreadsheets/d/([a-zA-Z0-9-_]+)")

AUTO_HEADER_SYNONYMS: dict[str, tuple[str, ...]] = {
    "title": ("title", "song", "lead", "candidate", "track", "hypothesis"),
    "entity": ("entity", "artist", "band", "name", "person", "performer", "label"),
    "status": ("status", "state", "progress"),
    "tier": ("tier", "evidence", "confidence", "evidence_tier"),
    "source": ("source", "link", "url", "provenance", "citation"),
    "contact": ("contact", "email", "handle", "outreach"),
    "tags": ("tags", "tag", "keywords", "labels"),
    "notes": ("notes", "note", "comments", "comment", "details", "remarks"),
}


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def extract_sheet_id(sheet_arg: str) -> str:
    """Extract spreadsheet ID from a Google Sheets URL or return raw ID."""
    match = SHEET_ID_RE.search(sheet_arg)
    if match:
        return match.group(1)
    return sheet_arg.strip()


def col_idx_to_a1(idx_1based: int) -> str:
    """Convert 1-based column index (1->A, 27->AA) to A1 column letters."""
    letters: list[str] = []
    n = idx_1based
    while n > 0:
        n, rem = divmod(n - 1, 26)
        letters.append(chr(65 + rem))
    return "".join(reversed(letters))


def resolve_auth_mode(
    auth_mode: str, creds_arg: str | None
) -> tuple[str, Path, Path | None]:
    """Resolve auth mode ('service_account' or 'oauth') and credential file paths."""
    explicit = Path(creds_arg).expanduser().resolve() if creds_arg else None
    env_sa = os.environ.get("GSPREAD_CREDENTIALS")

    if auth_mode == "service_account":
        path = explicit or (Path(env_sa).expanduser().resolve() if env_sa else DEFAULT_SA_CREDS)
        return "service_account", path, None
    if auth_mode == "oauth":
        path = explicit or DEFAULT_OAUTH_CREDS
        return "oauth", path, DEFAULT_OAUTH_TOKEN

    # auto mode: prefer service account, then existing OAuth token/credentials
    sa_path = explicit or (Path(env_sa).expanduser().resolve() if env_sa else DEFAULT_SA_CREDS)
    if sa_path.exists():
        return "service_account", sa_path, None
    if DEFAULT_OAUTH_TOKEN.exists() or DEFAULT_OAUTH_CREDS.exists():
        return "oauth", explicit or DEFAULT_OAUTH_CREDS, DEFAULT_OAUTH_TOKEN
    return "service_account", sa_path, None


def validate_oauth_client_json(creds_path: Path) -> None:
    """Warn clearly if credentials.json is a 'web' client without redirect_uris instead of 'installed'."""
    try:
        data = json.loads(creds_path.read_text(encoding="utf-8"))
    except Exception:
        return
    if "web" in data and "installed" not in data:
        redirects = data.get("web", {}).get("redirect_uris") or []
        if not redirects:
            print(
                f"ERROR: {creds_path} is a 'web' OAuth client with no redirect_uris.\n"
                "Create a 'Desktop app' ('installed') OAuth Client ID in Google Cloud Console "
                "or use a Service Account key (~/.config/gspread/service_account.json).",
                file=sys.stderr,
            )
            raise SystemExit(1)


def get_gspread_client(auth_mode: str, creds_arg: str | None, interactive_auth: bool = False, port: int = 8080):
    """Authorize and return a gspread Client using service account or Desktop OAuth."""
    try:
        import gspread
    except ImportError as exc:
        print(f"ERROR: gspread not installed ({exc}). Run `pip install gspread`.", file=sys.stderr)
        raise SystemExit(1)

    mode, creds_path, token_path = resolve_auth_mode(auth_mode, creds_arg)

    if mode == "service_account":
        if not creds_path.exists():
            print(
                f"ERROR: No Google credentials found at {creds_path} (or {DEFAULT_OAUTH_CREDS}).\n"
                "Run `sheets_sync.py setup-help` for Service Account or Desktop OAuth setup.",
                file=sys.stderr,
            )
            raise SystemExit(1)
        return gspread.service_account(filename=str(creds_path))

    # OAuth Desktop mode
    assert token_path is not None
    if not token_path.exists() and not creds_path.exists():
        print(
            f"ERROR: OAuth credentials not found at {creds_path}.\n"
            "Run `sheets_sync.py setup-help` for setup instructions.",
            file=sys.stderr,
        )
        raise SystemExit(1)

    if creds_path.exists():
        validate_oauth_client_json(creds_path)

    if not token_path.exists() and not interactive_auth:
        print(
            f"ERROR: OAuth token {token_path} not created yet.\n"
            "Run `sheets_sync.py auth` once in Termux to authorize in your browser.",
            file=sys.stderr,
        )
        raise SystemExit(1)

    token_path.parent.mkdir(parents=True, exist_ok=True)
    if interactive_auth:
        flow_fn = lambda flow, p=port: flow.run_local_server(port=p, open_browser=False)
        gc = gspread.oauth(
            credentials_filename=str(creds_path),
            authorized_user_filename=str(token_path),
            flow=flow_fn,
        )
        os.chmod(token_path, 0o600)
        return gc

    return gspread.oauth(
        credentials_filename=str(creds_path),
        authorized_user_filename=str(token_path),
    )


def open_spreadsheet(sheet_arg: str, creds_arg: str | None, auth_mode: str = "auto"):
    """Authorize gspread client and open spreadsheet by ID."""
    try:
        gc = get_gspread_client(auth_mode, creds_arg)
        return gc.open_by_key(extract_sheet_id(sheet_arg))
    except SystemExit:
        raise
    except Exception as exc:
        print(f"ERROR: failed opening spreadsheet ({exc})", file=sys.stderr)
        raise SystemExit(1)


def load_header_map(
    headers: list[str], map_file: str | None = None
) -> dict[str, int]:
    """Map canonical lead fields -> 0-based column index in Row 1 headers."""
    explicit: dict[str, str] = {}
    if map_file:
        explicit = json.loads(Path(map_file).expanduser().read_text(encoding="utf-8"))

    header_lookup = {h.strip().lower(): idx for idx, h in enumerate(headers) if h.strip()}
    field_to_col: dict[str, int] = {}

    for field, target_header in explicit.items():
        key = str(target_header).strip().lower()
        if key in header_lookup:
            field_to_col[field] = header_lookup[key]

    for field, synonyms in AUTO_HEADER_SYNONYMS.items():
        if field in field_to_col:
            continue
        for syn in synonyms:
            if syn in header_lookup:
                field_to_col[field] = header_lookup[syn]
                break

    return field_to_col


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


def pull_from_worksheet(
    ws: Any,
    leads: list[dict[str, Any]],
    tab_name: str,
    map_file: str | None = None,
) -> tuple[list[dict[str, Any]], int, int]:
    """Pull rows from a gspread-compatible Worksheet into lead dicts."""
    all_values: list[list[str]] = ws.get_all_values()
    if not all_values:
        return leads, 0, 0

    headers = all_values[0]
    field_to_col = load_header_map(headers, map_file)
    mapped_cols = set(field_to_col.values())

    by_row: dict[tuple[str, int], dict[str, Any]] = {}
    for item in leads:
        if item.get("sheet_row") is not None:
            by_row[(str(item.get("sheet_tab", tab_name)), int(item["sheet_row"]))] = item

    next_id = max((int(item["id"]) for item in leads), default=0) + 1
    created = 0
    updated = 0
    now = utc_now()

    for row_idx, row in enumerate(all_values[1:], start=2):
        if not any(str(cell).strip() for cell in row):
            continue

        def get_field(name: str, default: str = "") -> str:
            c_idx = field_to_col.get(name)
            if c_idx is None or c_idx >= len(row):
                return default
            return str(row[c_idx]).strip()

        raw_tags = get_field("tags")
        tags = [t.strip() for t in raw_tags.split(",") if t.strip()] if raw_tags else []

        extra: dict[str, str] = {}
        for c_idx, h_name in enumerate(headers):
            if c_idx not in mapped_cols and h_name.strip():
                val = str(row[c_idx]).strip() if c_idx < len(row) else ""
                if val:
                    extra[h_name.strip()] = val

        key = (tab_name, row_idx)
        existing = by_row.get(key)
        if existing is not None:
            existing["title"] = get_field("title") or existing.get("title", "")
            existing["entity"] = get_field("entity") or existing.get("entity", "")
            existing["status"] = (get_field("status") or existing.get("status", "unverified")).lower()
            existing["tier"] = (get_field("tier") or existing.get("tier", "hypothesis")).lower()
            existing["source"] = get_field("source") or existing.get("source", "")
            existing["contact"] = get_field("contact")
            existing["tags"] = tags
            existing["notes"] = get_field("notes")
            if extra:
                existing["extra"] = extra
            elif "extra" in existing:
                existing.pop("extra", None)
            existing["updated_at"] = now
            updated += 1
        else:
            entry: dict[str, Any] = {
                "id": next_id,
                "created_at": now,
                "updated_at": now,
                "title": get_field("title") or get_field("entity") or f"Row {row_idx}",
                "entity": get_field("entity"),
                "status": (get_field("status") or "unverified").lower(),
                "tier": (get_field("tier") or "hypothesis").lower(),
                "source": get_field("source"),
                "contact": get_field("contact"),
                "tags": tags,
                "notes": get_field("notes"),
                "sheet_tab": tab_name,
                "sheet_row": row_idx,
            }
            if extra:
                entry["extra"] = extra
            leads.append(entry)
            by_row[key] = entry
            next_id += 1
            created += 1

    return leads, created, updated


def field_value_for_sheet(lead: dict[str, Any], field: str) -> str:
    val = lead.get(field, "")
    if field == "tags" and isinstance(val, list):
        return ", ".join(str(v) for v in val)
    return "" if val is None else str(val)


def push_to_worksheet(
    ws: Any,
    leads: list[dict[str, Any]],
    tab_name: str,
    map_file: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Push mapped cells of existing rows and append new leads without touching unmapped columns."""
    all_values: list[list[str]] = ws.get_all_values()
    if not all_values:
        raise ValueError(f"Worksheet '{tab_name}' has no header row in row 1.")

    headers = all_values[0]
    field_to_col = load_header_map(headers, map_file)
    if not field_to_col:
        raise ValueError(
            f"Could not match any lead fields to headers {headers}. Pass --map <json>."
        )

    batch_updates: list[dict[str, Any]] = []
    appends: list[tuple[dict[str, Any], list[str]]] = []

    for lead in leads:
        lead_tab = lead.get("sheet_tab")
        sheet_row = lead.get("sheet_row")
        if sheet_row is not None and lead_tab in (None, tab_name):
            row_num = int(sheet_row)
            existing_row = all_values[row_num - 1] if row_num - 1 < len(all_values) else []
            for field, col_idx in sorted(field_to_col.items(), key=lambda kv: kv[1]):
                new_val = field_value_for_sheet(lead, field)
                old_val = str(existing_row[col_idx]) if col_idx < len(existing_row) else ""
                if new_val != old_val:
                    cell_ref = f"{col_idx_to_a1(col_idx + 1)}{row_num}"
                    batch_updates.append({"range": cell_ref, "values": [[new_val]]})
        elif sheet_row is None:
            row_buf = [""] * len(headers)
            for field, col_idx in field_to_col.items():
                row_buf[col_idx] = field_value_for_sheet(lead, field)
            appends.append((lead, row_buf))

    if not dry_run:
        if batch_updates:
            ws.batch_update(batch_updates, value_input_option="USER_ENTERED")
        next_row = len(all_values) + 1
        if appends:
            ws.append_rows([row for _, row in appends], value_input_option="USER_ENTERED")
            for lead, _ in appends:
                lead["sheet_tab"] = tab_name
                lead["sheet_row"] = next_row
                lead["updated_at"] = utc_now()
                next_row += 1

    return {
        "dry_run": dry_run,
        "mapped_headers": {f: headers[idx] for f, idx in field_to_col.items()},
        "cell_updates": len(batch_updates),
        "appended_rows": len(appends),
        "preview_updates": batch_updates[:15],
        "preview_appends": [row for _, row in appends[:10]],
    }


def cmd_setup_help(_args: argparse.Namespace) -> int:
    print(
        f"""Google Sheets Two-Way Sync Setup (Termux)

Option A — Service Account (Recommended headless setup):
1. In Google Cloud Console, enable the **Google Sheets API**.
2. Go to IAM & Admin -> Service Accounts -> Create Service Account -> Keys -> Add Key (JSON).
3. Save the JSON key to: {DEFAULT_SA_CREDS}
   mkdir -p ~/.config/gspread && chmod 600 ~/.config/gspread/service_account.json
4. Open each target Google Sheet -> Share -> invite the key's `client_email` as **Editor**.

Option B — Desktop App OAuth (No per-sheet sharing needed):
1. In Google Cloud Console, enable the **Google Sheets API** and configure OAuth Consent Screen (add your Google account as a Test User).
2. Go to APIs & Services -> Credentials -> Create OAuth client ID -> **Desktop app** (NOT Web application).
3. Save the downloaded JSON to: {DEFAULT_OAUTH_CREDS}
   mkdir -p ~/.config/gspread && chmod 600 ~/.config/gspread/credentials.json
4. Run one-time browser auth in Termux:
   sheets_sync.py auth

Test connection (either option):
   sheets_sync.py inspect --sheet "<SHEET_URL_OR_ID>"
"""
    )
    return 0


def cmd_auth(args: argparse.Namespace) -> int:
    get_gspread_client("oauth", args.creds, interactive_auth=True, port=args.port)
    print(f"OAuth authorized and saved token to {DEFAULT_OAUTH_TOKEN}")
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    ss = open_spreadsheet(args.sheet, args.creds, args.auth)
    tabs_info = []
    for ws in ss.worksheets():
        headers = ws.row_values(1)
        tabs_info.append(
            {
                "title": ws.title,
                "row_count": ws.row_count,
                "col_count": ws.col_count,
                "headers": headers,
            }
        )

    if args.json:
        print(json.dumps({"title": ss.title, "id": ss.id, "tabs": tabs_info}, indent=2))
        return 0

    print(f"Spreadsheet: {ss.title} ({ss.id})")
    for t in tabs_info:
        print(f"- Tab '{t['title']}' ({t['row_count']}x{t['col_count']})")
        print(f"  Headers: {t['headers']}")
    return 0


def cmd_pull(args: argparse.Namespace) -> int:
    ss = open_spreadsheet(args.sheet, args.creds, args.auth)
    ws = ss.worksheet(args.tab)
    jsonl_path = Path(args.dir).expanduser().resolve() / "leads.jsonl"
    leads = read_leads(jsonl_path)
    leads, created, updated = pull_from_worksheet(ws, leads, args.tab, args.map)
    write_leads(jsonl_path, leads)
    print(f"Pulled '{args.tab}' -> {jsonl_path} ({created} added, {updated} updated, {len(leads)} total)")
    return 0


def cmd_push(args: argparse.Namespace) -> int:
    ss = open_spreadsheet(args.sheet, args.creds, args.auth)
    ws = ss.worksheet(args.tab)
    jsonl_path = Path(args.dir).expanduser().resolve() / "leads.jsonl"
    leads = read_leads(jsonl_path)
    if not leads:
        print(f"No leads found in {jsonl_path}; nothing to push.")
        return 0

    report = push_to_worksheet(ws, leads, args.tab, args.map, dry_run=args.dry_run)
    if not args.dry_run and report["appended_rows"] > 0:
        write_leads(jsonl_path, leads)

    if args.dry_run:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(
            f"Pushed to '{args.tab}': {report['cell_updates']} cell update(s), "
            f"{report['appended_rows']} row(s) appended."
        )
    return 0


def cmd_append(args: argparse.Namespace) -> int:
    values = json.loads(args.values)
    if not isinstance(values, dict):
        print("ERROR: --values must be a JSON object keyed by header name.", file=sys.stderr)
        return 1

    ss = open_spreadsheet(args.sheet, args.creds, args.auth)
    ws = ss.worksheet(args.tab)
    headers = ws.row_values(1)
    if not headers:
        print(f"ERROR: Tab '{args.tab}' has an empty header row.", file=sys.stderr)
        return 1

    header_lookup = {h.strip().lower(): idx for idx, h in enumerate(headers) if h.strip()}
    row_buf = [""] * len(headers)
    unknown: list[str] = []
    for k, v in values.items():
        idx = header_lookup.get(str(k).strip().lower())
        if idx is None:
            unknown.append(str(k))
        else:
            row_buf[idx] = "" if v is None else str(v)

    if unknown:
        print(f"WARNING: ignored unknown header key(s): {unknown}", file=sys.stderr)

    if args.dry_run:
        print(json.dumps({"tab": args.tab, "headers": headers, "row": row_buf}, indent=2))
        return 0

    ws.append_row(row_buf, value_input_option="USER_ENTERED")
    print(f"Appended 1 row to '{args.tab}'.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Two-way Google Sheets sync for lostwave-lead-tracker."
    )
    parser.add_argument(
        "--auth",
        choices=("auto", "service_account", "oauth"),
        default="auto",
        help="Auth mode (default: auto)",
    )
    parser.add_argument("--creds", help="Path to Google service account or OAuth client JSON")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_help = sub.add_parser("setup-help", help="Show Service Account and Desktop OAuth setup steps")
    p_help.set_defaults(func=cmd_setup_help)

    p_auth = sub.add_parser("auth", help="Run one-time Desktop OAuth browser authorization")
    p_auth.add_argument("--port", type=int, default=8080, help="Local callback port (default: 8080)")
    p_auth.set_defaults(func=cmd_auth)

    p_ins = sub.add_parser("inspect", help="List worksheet tabs and Row-1 headers")
    p_ins.add_argument("--sheet", required=True, help="Google Sheet URL or ID")
    p_ins.add_argument("--json", action="store_true")
    p_ins.set_defaults(func=cmd_inspect)

    p_pull = sub.add_parser("pull", help="Pull sheet rows into leads.jsonl")
    p_pull.add_argument("--sheet", required=True, help="Google Sheet URL or ID")
    p_pull.add_argument("--tab", required=True, help="Worksheet tab name")
    p_pull.add_argument("--dir", required=True, help="Case directory storing leads.jsonl")
    p_pull.add_argument("--map", help="Optional JSON mapping {field: exact_header}")
    p_pull.set_defaults(func=cmd_pull)

    p_push = sub.add_parser("push", help="Push leads.jsonl changes back to Google Sheets")
    p_push.add_argument("--sheet", required=True, help="Google Sheet URL or ID")
    p_push.add_argument("--tab", required=True, help="Worksheet tab name")
    p_push.add_argument("--dir", required=True, help="Case directory storing leads.jsonl")
    p_push.add_argument("--map", help="Optional JSON mapping {field: exact_header}")
    p_push.add_argument("--dry-run", action="store_true", help="Preview changes without editing sheet")
    p_push.set_defaults(func=cmd_push)

    p_app = sub.add_parser("append", help="Append a single row keyed by header name")
    p_app.add_argument("--sheet", required=True, help="Google Sheet URL or ID")
    p_app.add_argument("--tab", required=True, help="Worksheet tab name")
    p_app.add_argument("--values", required=True, help="JSON object of {header: value}")
    p_app.add_argument("--dry-run", action="store_true")
    p_app.set_defaults(func=cmd_append)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
