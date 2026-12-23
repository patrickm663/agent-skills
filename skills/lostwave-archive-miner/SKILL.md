---
name: lostwave-archive-miner
description: >-
  Build fast SQLite FTS5 search indexes over local scanned PDF archives (1980s
  music trade magazines, zines, or 1960s sci-fi pulps) on Termux, inspect OCR
  text-layer health, and run OCR-tolerant searches with exact page citations.
---

# Lostwave Archive Miner

Index and search local collections of scanned magazines, zines, and pulp periodicals using pure Python (`pypdf` + stdlib `sqlite3` FTS5) so multi-hundred-page PDF dumps become searchable in `< 1s` on Termux.

## Core Rules

1. **Evidence-first citations**: Every reported hit MUST state the exact relative PDF filename, 1-based page number, and a verbatim snippet from the extracted text. Never guess or interpolate unprinted artist names, dates, or page numbers.
2. **Check OCR health first**: Scanned PDFs often have mixed or missing OCR text layers. Always run `stats` after indexing and disclose low-coverage files rather than claiming an archive "has no hits."
3. **Use `--ocr-fuzzy` for dirty scans**: Vintage magazine OCR frequently mangles `l/I/1`, `rn/m`, `cl/d`, `O/0`, and hyphenated line breaks. Fall back to `--ocr-fuzzy` when exact FTS5 queries return sparse results.

## CLI Workflow (`scripts/index_archives.py`)

### 1. Build or Incrementally Update an Index
Indexes all `*.pdf` files under `--dir` (skipping unchanged files by `(mtime, size)` unless `--rebuild` is passed) and automatically de-hyphenates line-break splits:

```bash
~/.agents/skills/lostwave-archive-miner/scripts/index_archives.py index \
  --dir ~/light-the-lanterns/magazines \
  --db ~/light-the-lanterns/magazines.db
```

### 2. Inspect OCR Text-Layer Coverage
Check how many pages actually contain extractable text and flag image-only PDFs (`< 20%` text coverage):

```bash
~/.agents/skills/lostwave-archive-miner/scripts/index_archives.py stats \
  --db ~/light-the-lanterns/magazines.db
```

### 3. Search Exact FTS5 vs. OCR-Fuzzy
- **Fast FTS5 search** (supports phrases `"illumination night"`, boolean `OR`/`AND`, prefix `lantern*`):
  ```bash
  ~/.agents/skills/lostwave-archive-miner/scripts/index_archives.py search \
    --db ~/light-the-lanterns/magazines.db \
    --query '"gingerbread" OR "lanterns"' \
    --limit 20
  ```
- **OCR-tolerant regex search** (handles `l/I/1`, `rn/m`, `cl/d`, `O/0`, and broken spacing):
  ```bash
  ~/.agents/skills/lostwave-archive-miner/scripts/index_archives.py search \
    --db ~/light-the-lanterns/magazines.db \
    --query "illumination" \
    --ocr-fuzzy \
    --limit 20
  ```

Add `--json` to either `stats` or `search` for structured downstream processing (or feeding confirmed hits into `lostwave-lead-tracker`).

## Cross-Domain Reuse
The same indexer works verbatim for any archival PDF collection—1980s music trades (*BAM*, *CMJ*, *Gavin*, *Sound Choice*, *Music Connection*) or 1960s sci-fi magazines (*Analog*, *Galaxy*, *New Worlds*).
