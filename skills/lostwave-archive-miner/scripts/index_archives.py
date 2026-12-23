#!/usr/bin/env python3
"""Index local PDF archives into SQLite FTS5 and run exact or OCR-fuzzy searches."""

from __future__ import annotations

import argparse
import concurrent.futures
import fnmatch
import json
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any

import pypdf._cmap
from pypdf import PdfReader

pypdf._cmap.MAPPING_DICTIONARY_SIZE_LIMIT = 1_000_000


HYPHEN_RE = re.compile(r"(\w)-\s*\n\s*(\w)")
WHITESPACE_RE = re.compile(r"\s+")


def normalize_page_text(raw: str | None) -> str:
    """De-hyphenate line breaks and normalize whitespace while preserving readable text."""
    if not raw:
        return ""
    text = HYPHEN_RE.sub(r"\1\2", raw)
    return WHITESPACE_RE.sub(" ", text).strip()


def init_db(conn: sqlite3.Connection) -> None:
    """Ensure schema tables exist in SQLite."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS files (
            file_rel TEXT PRIMARY KEY,
            mtime_ns INTEGER NOT NULL,
            size_bytes INTEGER NOT NULL,
            pages_total INTEGER NOT NULL,
            pages_with_text INTEGER NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS pages USING fts5(
            file_rel UNINDEXED,
            page_num UNINDEXED,
            content
        )
        """
    )
    conn.commit()


def _extract_pdf_worker(
    task: tuple[str, str],
) -> tuple[str, int, int, list[tuple[str, int, str]], str | None]:
    """Extract normalized page text for one PDF in a worker process."""
    pdf_str, rel = task
    pypdf._cmap.MAPPING_DICTIONARY_SIZE_LIMIT = 1_000_000
    try:
        reader = PdfReader(pdf_str)
        pages_total = len(reader.pages)
        pages_with_text = 0
        rows_to_insert: list[tuple[str, int, str]] = []
        for idx, page in enumerate(reader.pages, start=1):
            try:
                extracted = page.extract_text()
            except Exception:
                extracted = ""
            cleaned = normalize_page_text(extracted)
            if len(cleaned) >= 20:
                pages_with_text += 1
            if cleaned:
                rows_to_insert.append((rel, idx, cleaned))
        return rel, pages_total, pages_with_text, rows_to_insert, None
    except Exception as exc:
        return rel, 0, 0, [], str(exc)


def _store_pdf_rows(
    conn: sqlite3.Connection,
    rel: str,
    mtime_ns: int,
    size_bytes: int,
    pages_total: int,
    pages_with_text: int,
    rows_to_insert: list[tuple[str, int, str]],
) -> None:
    """Persist extracted pages and file metadata for one PDF."""
    conn.execute("DELETE FROM pages WHERE file_rel = ?", (rel,))
    if rows_to_insert:
        conn.executemany(
            "INSERT INTO pages(file_rel, page_num, content) VALUES (?, ?, ?)",
            rows_to_insert,
        )
    conn.execute(
        """
        INSERT OR REPLACE INTO files(file_rel, mtime_ns, size_bytes, pages_total, pages_with_text)
        VALUES (?, ?, ?, ?, ?)
        """,
        (rel, mtime_ns, size_bytes, pages_total, pages_with_text),
    )
    conn.commit()


def index_pdf(
    conn: sqlite3.Connection, pdf_path: Path, root_dir: Path, rebuild: bool
) -> tuple[str, int, int, bool]:
    """Index a single PDF if new/changed or rebuild requested. Returns (rel, total, with_text, skipped)."""
    rel = str(pdf_path.relative_to(root_dir))
    stat = pdf_path.stat()
    mtime_ns = stat.st_mtime_ns
    size_bytes = stat.st_size

    if not rebuild:
        row = conn.execute(
            "SELECT mtime_ns, size_bytes, pages_total, pages_with_text FROM files WHERE file_rel = ?",
            (rel,),
        ).fetchone()
        if row and row[0] == mtime_ns and row[1] == size_bytes:
            return rel, int(row[2]), int(row[3]), True

    _, pages_total, pages_with_text, rows_to_insert, err = _extract_pdf_worker(
        (str(pdf_path), rel)
    )
    if err is not None:
        raise RuntimeError(err)

    _store_pdf_rows(
        conn, rel, mtime_ns, size_bytes, pages_total, pages_with_text, rows_to_insert
    )
    return rel, pages_total, pages_with_text, False


def cmd_index(args: argparse.Namespace) -> int:
    root_dir = Path(args.dir).expanduser().resolve()
    db_path = Path(args.db).expanduser().resolve()
    if not root_dir.is_dir():
        print(f"ERROR: directory not found: {root_dir}", file=sys.stderr)
        return 1

    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    init_db(conn)

    excludes: list[str] = getattr(args, "exclude", []) or []
    all_pdfs = sorted(root_dir.rglob("*.pdf"))
    pdfs = [
        p
        for p in all_pdfs
        if not any(fnmatch.fnmatch(str(p.relative_to(root_dir)), pat) for pat in excludes)
    ]

    indexed = 0
    skipped = 0
    errors = 0
    pending: list[tuple[Path, str, int, int]] = []

    for pdf_path in pdfs:
        rel = str(pdf_path.relative_to(root_dir))
        stat = pdf_path.stat()
        mtime_ns = stat.st_mtime_ns
        size_bytes = stat.st_size
        if not args.rebuild:
            row = conn.execute(
                "SELECT mtime_ns, size_bytes FROM files WHERE file_rel = ?",
                (rel,),
            ).fetchone()
            if row and row[0] == mtime_ns and row[1] == size_bytes:
                skipped += 1
                continue
        pending.append((pdf_path, rel, mtime_ns, size_bytes))

    workers = max(1, int(getattr(args, "workers", 4)))
    if pending:
        meta_by_rel = {rel: (mtime_ns, size_bytes) for _, rel, mtime_ns, size_bytes in pending}
        tasks = [(str(pdf_path), rel) for pdf_path, rel, _, _ in pending]
        if workers == 1 or len(tasks) == 1:
            for task in tasks:
                rel, total, with_text, rows_to_insert, err = _extract_pdf_worker(task)
                if err is not None:
                    errors += 1
                    print(f"[error] {Path(rel).name}: {err}", file=sys.stderr)
                    continue
                mtime_ns, size_bytes = meta_by_rel[rel]
                _store_pdf_rows(conn, rel, mtime_ns, size_bytes, total, with_text, rows_to_insert)
                indexed += 1
                pct = (100.0 * with_text / total) if total else 0.0
                print(f"[indexed] {rel}: {with_text}/{total} pages with text ({pct:.0f}%)", flush=True)
        else:
            with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as pool:
                futures = [pool.submit(_extract_pdf_worker, task) for task in tasks]
                for fut in concurrent.futures.as_completed(futures):
                    rel, total, with_text, rows_to_insert, err = fut.result()
                    if err is not None:
                        errors += 1
                        print(f"[error] {Path(rel).name}: {err}", file=sys.stderr)
                        continue
                    mtime_ns, size_bytes = meta_by_rel[rel]
                    _store_pdf_rows(conn, rel, mtime_ns, size_bytes, total, with_text, rows_to_insert)
                    indexed += 1
                    pct = (100.0 * with_text / total) if total else 0.0
                    print(f"[indexed] {rel}: {with_text}/{total} pages with text ({pct:.0f}%)", flush=True)

    print(
        f"Done: {len(pdfs)} PDFs scanned ({indexed} indexed, {skipped} unchanged, {errors} errors) -> {db_path}"
    )
    conn.close()
    return 0 if errors == 0 else 2


def cmd_stats(args: argparse.Namespace) -> int:
    db_path = Path(args.db).expanduser().resolve()
    if not db_path.exists():
        print(f"ERROR: database not found: {db_path}", file=sys.stderr)
        return 1

    conn = sqlite3.connect(str(db_path))
    rows = conn.execute(
        "SELECT file_rel, pages_total, pages_with_text FROM files ORDER BY file_rel"
    ).fetchall()
    conn.close()

    total_pdfs = len(rows)
    total_pages = sum(r[1] for r in rows)
    total_text_pages = sum(r[2] for r in rows)
    coverage = (100.0 * total_text_pages / total_pages) if total_pages else 0.0
    low_ocr = [
        {"file": r[0], "pages_with_text": r[2], "pages_total": r[1]}
        for r in rows
        if r[1] > 0 and (r[2] / r[1]) < 0.20
    ]

    summary = {
        "total_pdfs": total_pdfs,
        "total_pages": total_pages,
        "pages_with_text": total_text_pages,
        "coverage_pct": round(coverage, 1),
        "low_text_pdfs": low_ocr,
    }

    if args.json:
        print(json.dumps(summary, indent=2))
        return 0

    print(
        f"Archive stats: {total_pdfs} PDFs | {total_text_pages}/{total_pages} pages with text ({coverage:.1f}%)"
    )
    if low_ocr:
        print("Low-OCR / image-only PDFs (<20% text pages):")
        for item in low_ocr:
            print(
                f"  - {item['file']} ({item['pages_with_text']}/{item['pages_total']})"
            )
    return 0


def build_ocr_regex(query: str) -> re.Pattern[str]:
    """Build an OCR-tolerant regex handling common scan confusions and broken spacing."""
    cleaned = query.strip().strip('"').strip("'")
    tokens = re.split(r"\s+", cleaned)
    token_patterns: list[str] = []

    for token in tokens:
        out: list[str] = []
        i = 0
        low = token.lower()
        while i < len(low):
            if low[i : i + 2] == "rn":
                out.append(r"(?:rn|m)")
                i += 2
                continue
            if low[i : i + 2] == "cl":
                out.append(r"(?:cl|d)")
                i += 2
                continue
            ch = low[i]
            if ch in ("l", "i", "1"):
                out.append(r"[lLiI1|]")
            elif ch in ("o", "0"):
                out.append(r"[oO0]")
            elif ch == "m":
                out.append(r"(?:m|rn)")
            elif ch == "d":
                out.append(r"(?:d|cl)")
            else:
                out.append(re.escape(ch))
            i += 1
        token_patterns.append("".join(out))

    pattern = r"[\s\W]{0,6}".join(token_patterns)
    return re.compile(pattern, re.IGNORECASE)


def make_snippet(text: str, start: int, end: int, radius: int = 90) -> str:
    left = max(0, start - radius)
    right = min(len(text), end + radius)
    prefix = "..." if left > 0 else ""
    suffix = "..." if right < len(text) else ""
    return f"{prefix}{text[left:right]}{suffix}"


def cmd_search(args: argparse.Namespace) -> int:
    db_path = Path(args.db).expanduser().resolve()
    if not db_path.exists():
        print(f"ERROR: database not found: {db_path}", file=sys.stderr)
        return 1

    conn = sqlite3.connect(str(db_path))
    hits: list[dict[str, Any]] = []

    if args.ocr_fuzzy:
        regex = build_ocr_regex(args.query)
        cursor = conn.execute("SELECT file_rel, page_num, content FROM pages")
        for file_rel, page_num, content in cursor:
            match = regex.search(content)
            if match:
                hits.append(
                    {
                        "file": file_rel,
                        "page": int(page_num),
                        "match": match.group(0),
                        "snippet": make_snippet(content, match.start(), match.end()),
                    }
                )
                if len(hits) >= args.limit:
                    break
    else:
        try:
            rows = conn.execute(
                """
                SELECT file_rel, page_num, snippet(pages, 2, '[[', ']]', '...', 18)
                FROM pages
                WHERE pages MATCH ?
                ORDER BY bm25(pages)
                LIMIT ?
                """,
                (args.query, args.limit),
            ).fetchall()
            for file_rel, page_num, snip in rows:
                hits.append(
                    {"file": file_rel, "page": int(page_num), "snippet": snip}
                )
        except sqlite3.OperationalError as exc:
            print(f"ERROR: invalid FTS5 query '{args.query}': {exc}", file=sys.stderr)
            conn.close()
            return 1

    conn.close()

    if args.json:
        print(json.dumps({"query": args.query, "ocr_fuzzy": args.ocr_fuzzy, "hits": hits}, indent=2))
        return 0

    if not hits:
        print(f"No matches for query: {args.query}")
        return 0

    for idx, hit in enumerate(hits, start=1):
        print(f"{idx}. {hit['file']} (p. {hit['page']})")
        print(f"   {hit['snippet']}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Index and search scanned PDF archives with SQLite FTS5."
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_idx = sub.add_parser("index", help="Index PDFs from a directory")
    p_idx.add_argument("--dir", required=True, help="Root directory containing PDFs")
    p_idx.add_argument("--db", required=True, help="Output SQLite DB path")
    p_idx.add_argument("--rebuild", action="store_true", help="Re-index unchanged files")
    p_idx.add_argument(
        "--exclude",
        action="append",
        default=[],
        help="Glob pattern(s) relative to --dir to skip (e.g. 'MusicConnection/*')",
    )
    p_idx.add_argument(
        "--workers",
        type=int,
        default=4,
        help="Parallel PDF extraction workers (default: 4)",
    )
    p_idx.set_defaults(func=cmd_index)

    p_st = sub.add_parser("stats", help="Show OCR text-layer coverage statistics")
    p_st.add_argument("--db", required=True, help="SQLite DB path")
    p_st.add_argument("--json", action="store_true", help="Emit JSON output")
    p_st.set_defaults(func=cmd_stats)

    p_sr = sub.add_parser("search", help="Search indexed PDF pages")
    p_sr.add_argument("--db", required=True, help="SQLite DB path")
    p_sr.add_argument("--query", required=True, help="FTS5 query or fuzzy phrase")
    p_sr.add_argument("--ocr-fuzzy", action="store_true", help="Use OCR-tolerant regex scan")
    p_sr.add_argument("--limit", type=int, default=20, help="Max results (default: 20)")
    p_sr.add_argument("--json", action="store_true", help="Emit JSON output")
    p_sr.set_defaults(func=cmd_search)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
