---
name: lostwave-lead-tracker
description: >-
  Manage ongoing lostwave or lost-media investigations in a structured local
  JSONL case log, enforce evidence tiers, prevent duplicate artist/engineer
  outreach, query music/copyright registries, and export readable CASEFILE.md
  summaries.
---

# Lostwave Lead Tracker

Keep long-running lostwave and lost-media searches disciplined—separating primary facts from community lore, logging debunked candidates so nobody re-investigates them, and preventing accidental double-outreach to real people.

## Core Rules

1. **Enforce evidence tiers on every lead**:
   - `primary_fact`: Verified audio, physical cassette/label metadata, copyright registration, or contemporaneous press print.
   - `hypothesis`: Reasoned link (e.g., matching instrumentation, geography, or lyrical motif) awaiting primary confirmation.
   - `unverified_lore`: Discord/Reddit/YouTube comments lacking a verifiable primary source.
2. **Track strict statuses**: `unverified` | `active` | `contacted` | `debunked` | `confirmed`.
3. **Mandatory duplicate-outreach check**: Before drafting *any* email or DM to a musician, studio engineer, label, or DJ, ALWAYS run `check-contact` against the case directory to verify nobody has already contacted them.
4. **Enforce hard exclusion pre-filtering**: Before presenting or researching candidate artists, filter candidates against known hard constraints (vocalist gender/style, era, genre, and already-debunked entries) so obvious mismatches never pollute the shortlist.

## CLI Workflow (`scripts/lead_log.py`)

### 1. Initialize Case Directory
```bash
~/.agents/skills/lostwave-lead-tracker/scripts/lead_log.py --dir ~/my-hunt init
```

### 2. Add a Lead or Debunked Candidate
```bash
~/.agents/skills/lostwave-lead-tracker/scripts/lead_log.py --dir ~/my-hunt add \
  --title "1986 Bay Area cassette band check" \
  --entity "Example Band / Producer Name" \
  --status active \
  --tier hypothesis \
  --source "Sound Choice 1987 Jan-Feb p. 42" \
  --tags "bay-area,cassette,female-vocal" \
  --contact "producer@example.org" \
  --notes "Matches fretless bass + jangle style; awaiting registry cross-check."
```

### 3. Check Before Contacting Anyone
```bash
~/.agents/skills/lostwave-lead-tracker/scripts/lead_log.py --dir ~/my-hunt check-contact \
  --query "Producer Name"
```

### 4. Update Status & Export `CASEFILE.md`
```bash
~/.agents/skills/lostwave-lead-tracker/scripts/lead_log.py --dir ~/my-hunt update \
  --id 1 --status debunked --notes "Confirmed with band member: not their track."

~/.agents/skills/lostwave-lead-tracker/scripts/lead_log.py --dir ~/my-hunt list --status active
~/.agents/skills/lostwave-lead-tracker/scripts/lead_log.py --dir ~/my-hunt export-md --out ~/my-hunt/CASEFILE.md
```

## Two-Way Google Sheets Sync (`scripts/sheets_sync.py`)

Sync a live Google Sheet bidirectionally with local `leads.jsonl` using either a **Service Account** (`~/.config/gspread/service_account.json`, `chmod 600`) or **Desktop OAuth** (`~/.config/gspread/credentials.json` + one-time `sheets_sync.py auth` -> `authorized_user.json`, `chmod 600`). Never print or commit key contents:

- **Setup guide (both auth modes):**
  ```bash
  ~/.agents/skills/lostwave-lead-tracker/scripts/sheets_sync.py setup-help
  ```
- **One-time browser auth (Desktop OAuth only):**
  ```bash
  ~/.agents/skills/lostwave-lead-tracker/scripts/sheets_sync.py auth
  ```
- **Inspect tabs & Row-1 headers:**
  ```bash
  ~/.agents/skills/lostwave-lead-tracker/scripts/sheets_sync.py inspect --sheet "<SHEET_URL_OR_ID>"
  ```
- **Pull rows into `leads.jsonl`:**
  ```bash
  ~/.agents/skills/lostwave-lead-tracker/scripts/sheets_sync.py pull \
    --sheet "<SHEET_URL_OR_ID>" --tab "Leads" --dir ~/my-hunt
  ```
- **Preview & push local edits/new rows back to Google Sheets:**
  `push` updates only mapped cells on existing `sheet_row` rows (preserving formulas and extra columns) and appends new rows aligned to Row-1 headers. Always preview with `--dry-run` first:
  ```bash
  ~/.agents/skills/lostwave-lead-tracker/scripts/sheets_sync.py push \
    --sheet "<SHEET_URL_OR_ID>" --tab "Leads" --dir ~/my-hunt --dry-run
  ~/.agents/skills/lostwave-lead-tracker/scripts/sheets_sync.py push \
    --sheet "<SHEET_URL_OR_ID>" --tab "Leads" --dir ~/my-hunt
  ```

## Registry Search & Outreach Playbook

Read [references/registries.md](./references/registries.md) before formulating external searches or drafting outreach messages. It covers:
- Exact query patterns for **US Copyright Office**, **ASCAP / BMI / SOCAN / SESAC**, **Discogs**, **WorldRadioHistory**, and **Internet Archive**.
- Short, respectful, zero-spam outreach templates for former musicians, engineers, and college-radio DJs.
