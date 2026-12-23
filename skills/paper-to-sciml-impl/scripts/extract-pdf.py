#!/data/data/com.termux/files/usr/bin/env python3
"""Inspect, search, and extract targeted pages from PDFs and arXiv papers using pypdf."""

import argparse
import pathlib
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from pypdf import PdfReader

ARXIV_NS = {"atom": "http://www.w3.org/2005/Atom"}


def clean_arxiv_id(raw: str) -> str:
    text = raw.strip()
    m = re.search(r"arxiv\.org/(?:abs|pdf)/([^?#]+)", text)
    if m:
        text = m.group(1)
    return text.removesuffix(".pdf").strip("/")


def cmd_info(args: argparse.Namespace) -> int:
    path = pathlib.Path(args.pdf).expanduser()
    reader = PdfReader(str(path))
    print(f"File: {path}")
    print(f"Pages: {len(reader.pages)}")
    meta = reader.metadata or {}
    for key in ("/Title", "/Author", "/Subject", "/CreationDate"):
        val = meta.get(key)
        if val:
            print(f"{key.lstrip('/')}: {val}")

    def walk_outline(items, depth=0):
        count = 0
        for item in items:
            if isinstance(item, list):
                count += walk_outline(item, depth + 1)
            else:
                title = getattr(item, "title", str(item))
                try:
                    page_num = reader.get_destination_page_number(item) + 1
                    loc = f" (p.{page_num})"
                except Exception:
                    loc = ""
                print(f"{'  ' * depth}- {title}{loc}")
                count += 1
        return count

    try:
        outline = reader.outline
    except Exception:
        outline = []
    if outline:
        print("Outline:")
        walk_outline(outline)
    return 0


def parse_range(spec: str | None, total: int) -> tuple[int, int]:
    if not spec:
        return 1, min(total, 5)
    m = re.fullmatch(r"(\d+)(?:-(\d+))?", spec.strip())
    if not m:
        raise SystemExit(f"Invalid --range '{spec}'. Use N or START-END (1-indexed).")
    start = int(m.group(1))
    end = int(m.group(2) or start)
    if start < 1 or end < start or start > total:
        raise SystemExit(f"Page range {start}-{end} out of bounds (1..{total}).")
    return start, min(end, total)


def cmd_pages(args: argparse.Namespace) -> int:
    path = pathlib.Path(args.pdf).expanduser()
    reader = PdfReader(str(path))
    total = len(reader.pages)
    start, end = parse_range(args.range, total)
    chunks = []
    used = 0
    for idx in range(start, end + 1):
        text = reader.pages[idx - 1].extract_text() or ""
        block = f"--- Page {idx}/{total} ---\n{text.strip()}\n"
        if used + len(block) > args.max_chars:
            remaining = max(0, args.max_chars - used)
            if remaining > 0:
                chunks.append(block[:remaining])
            chunks.append(f"\n[Truncated at --max-chars={args.max_chars}; inspect narrower --range]")
            break
        chunks.append(block)
        used += len(block)
    print("\n".join(chunks))
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    path = pathlib.Path(args.pdf).expanduser()
    reader = PdfReader(str(path))
    flags = re.IGNORECASE if args.ignore_case else 0
    pattern = re.compile(args.pattern, flags)
    hits = 0
    for idx, page in enumerate(reader.pages, start=1):
        text = re.sub(r"\s+", " ", page.extract_text() or "")
        for match in pattern.finditer(text):
            lo = max(0, match.start() - args.context)
            hi = min(len(text), match.end() + args.context)
            snippet = text[lo:hi].strip()
            print(f"[p.{idx}] ...{snippet}...")
            hits += 1
            if hits >= args.max_hits:
                print(f"[Stopped at --max-hits={args.max_hits}]")
                return 0
    if hits == 0:
        print("No matches found.")
    return 0


def cmd_arxiv(args: argparse.Namespace) -> int:
    arxiv_id = clean_arxiv_id(args.arxiv_id)
    url = f"https://export.arxiv.org/api/query?id_list={urllib.parse.quote(arxiv_id)}"
    req = urllib.request.Request(url, headers={"User-Agent": "termux-paper-to-sciml/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        xml_bytes = resp.read()
    root = ET.fromstring(xml_bytes)
    entry = root.find("atom:entry", ARXIV_NS)
    if entry is None:
        raise SystemExit(f"No arXiv entry found for '{arxiv_id}'.")

    title = re.sub(r"\s+", " ", (entry.findtext("atom:title", "", ARXIV_NS) or "").strip())
    summary = re.sub(r"\s+", " ", (entry.findtext("atom:summary", "", ARXIV_NS) or "").strip())
    published = (entry.findtext("atom:published", "", ARXIV_NS) or "").strip()
    authors = [
        (a.findtext("atom:name", "", ARXIV_NS) or "").strip()
        for a in entry.findall("atom:author", ARXIV_NS)
    ]
    cats = [c.attrib.get("term", "") for c in entry.findall("atom:category", ARXIV_NS)]
    pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
    for link in entry.findall("atom:link", ARXIV_NS):
        if link.attrib.get("title") == "pdf" and link.attrib.get("href"):
            pdf_url = link.attrib["href"]
            break

    print(f"arXiv ID: {arxiv_id}")
    print(f"Title: {title}")
    print(f"Authors: {', '.join(authors)}")
    print(f"Published: {published}")
    print(f"Categories: {', '.join(c for c in cats if c)}")
    print(f"PDF URL: {pdf_url}")
    print(f"\nAbstract:\n{summary}")

    if args.download_pdf:
        out_dir = pathlib.Path(args.out).expanduser()
        out_dir.mkdir(parents=True, exist_ok=True)
        safe_id = arxiv_id.replace("/", "_")
        dest = out_dir / f"{safe_id}.pdf"
        dl_req = urllib.request.Request(pdf_url, headers={"User-Agent": "termux-paper-to-sciml/1.0"})
        with urllib.request.urlopen(dl_req, timeout=60) as resp, dest.open("wb") as handle:
            while chunk := resp.read(65536):
                handle.write(chunk)
        print(f"\nDownloaded PDF to: {dest} ({dest.stat().st_size} bytes)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="PDF & arXiv extractor for SciML research.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_info = sub.add_parser("info", help="Show PDF page count, metadata, and outline")
    p_info.add_argument("pdf", help="Path to PDF file")
    p_info.set_defaults(func=cmd_info)

    p_pages = sub.add_parser("pages", help="Extract a 1-indexed page range from a PDF")
    p_pages.add_argument("pdf", help="Path to PDF file")
    p_pages.add_argument("--range", help="Page range N or START-END (default: 1-5)")
    p_pages.add_argument("--max-chars", type=int, default=30000, help="Max output chars (default: 30000)")
    p_pages.set_defaults(func=cmd_pages)

    p_search = sub.add_parser("search", help="Search regex pattern across PDF pages")
    p_search.add_argument("pdf", help="Path to PDF file")
    p_search.add_argument("pattern", help="Regex pattern to search")
    p_search.add_argument("-i", "--ignore-case", action="store_true", help="Case-insensitive search")
    p_search.add_argument("--context", type=int, default=160, help="Context characters around match")
    p_search.add_argument("--max-hits", type=int, default=25, help="Max matches to display")
    p_search.set_defaults(func=cmd_search)

    p_arxiv = sub.add_parser("arxiv", help="Fetch arXiv metadata and optionally download PDF")
    p_arxiv.add_argument("arxiv_id", help="arXiv ID or URL (e.g. 2001.04385)")
    p_arxiv.add_argument("--download-pdf", action="store_true", help="Download the PDF file")
    p_arxiv.add_argument("--out", default="~/research/papers", help="Output directory for PDF download")
    p_arxiv.set_defaults(func=cmd_arxiv)

    return parser


if __name__ == "__main__":
    cli = build_parser()
    parsed = cli.parse_args()
    sys.exit(parsed.func(parsed))
