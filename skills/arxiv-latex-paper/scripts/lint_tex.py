#!/usr/bin/env python3
"""Pre-compile LaTeX syntax/prose linter and post-compile pypdf verifier."""
import argparse
import re
import sys
from pathlib import Path

FORBIDDEN_PATTERNS = [
    (r"Affiliation Placeholder", "Affiliation Placeholder"),
    (r"\bcandidly\b", "Referee-reply word 'candidly'"),
    (r"honest headline", "Referee-reply phrase 'honest headline'"),
    (r"Fixing the\b", "Referee-reply phrase 'Fixing the'"),
    (r"fixed ODP", "Referee-reply phrase 'fixed ODP'"),
]

US_SPELLINGS = [
    "modeling", "normalized", "regularization", "behavior",
    "optimization", "judgment", "labeled", "parameterized",
    "minimized", "summarized", "factorized",
    "aging", "modeled", "generalizing", "utilizing",
    "parameterizing", "minimizing", "summarizing", "factorizing",
]

UTF8_PUNCT_REPLACEMENTS = {
    "\u2014": "---",      # em-dash
    "\u2013": "--",       # en-dash
    "\u201c": "``",       # left double quote
    "\u201d": "''",       # right double quote
    "\u2018": "`",        # left single quote
    "\u2019": "'",        # right single quote
}


def lint_tex(tex_path: Path, max_abstract_words: int) -> tuple[list[str], list[str]]:
    text = tex_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    errors: list[str] = []
    warnings: list[str] = []

    for i, line in enumerate(lines, 1):
        if line.lstrip().startswith("%"):
            continue
        code_line = re.sub(r"(?<!\\)%.*", "", line)
        for m in re.finditer(r"(?<!\\)\d%", line):
            snippet = line[max(0, m.start() - 15):m.end() + 20]
            errors.append(f"Line {i}: Unescaped '%' after digit: ...{snippet}...")
        if re.search(r"(?<!`)`[A-Za-z0-9_\\]+`(?!`)", code_line):
            errors.append(f"Line {i}: Raw Markdown backtick: {code_line.strip()}")
        if re.search(r"\*\*[^*\n]+\*\*", code_line):
            errors.append(f"Line {i}: Stray Markdown bold (**...**): {code_line.strip()}")
        for ch, repl in UTF8_PUNCT_REPLACEMENTS.items():
            if ch in code_line:
                errors.append(f"Line {i}: Raw UTF-8 punctuation {ch!r}; use LaTeX '{repl}'")

    clean = re.sub(r"(?<!\\)%.*", "", text)
    clean_nb = re.sub(r"(?<!\\)\\[{}]", "  ", clean)
    depth = 0
    for idx, ch in enumerate(clean_nb):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        if depth < 0:
            line_no = clean_nb[:idx].count("\n") + 1
            errors.append(f"Unmatched closing brace at line {line_no}")
            break
    if depth != 0:
        errors.append(f"Unbalanced braces: net depth = {depth}")

    stack: list[str] = []
    for m in re.finditer(r"\\(begin|end)\{([^}]+)\}", clean):
        kind, env = m.group(1), m.group(2)
        if kind == "begin":
            stack.append(env)
        else:
            if not stack or stack[-1] != env:
                errors.append(f"Mismatched \\end{{{env}}} (stack top: {stack[-1] if stack else None})")
            else:
                stack.pop()
    if stack:
        errors.append(f"Unclosed environments: {stack}")

    for m in re.finditer(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", clean):
        img_path = tex_path.parent / m.group(1)
        if not img_path.exists():
            errors.append(f"Missing graphic: {img_path}")

    labels = set(re.findall(r"\\label\{([^}]+)\}", clean))
    for r in re.findall(r"\\(?:eq)?ref\{([^}]+)\}", clean):
        if r not in labels:
            errors.append(f"Unresolved \\ref{{{r}}}")

    bibs = set(re.findall(r"\\bibitem\{([^}]+)\}", clean))
    for cblock in re.findall(r"\\cite(?:\[[^\]]*\])?\{([^}]+)\}", clean):
        for c in (x.strip() for x in cblock.split(",")):
            if c and c not in bibs:
                errors.append(f"Unresolved \\cite{{{c}}}")

    body = clean.split(r"\begin{thebibliography}")[0]
    for pat, msg in FORBIDDEN_PATTERNS:
        m = re.search(pat, body, flags=re.IGNORECASE)
        if m:
            errors.append(f"Forbidden pattern ({msg}): '{m.group(0)}'")

    prose = re.sub(r"\\texttt\{[^}]*\}", "", body)
    for w in US_SPELLINGS:
        for m in re.finditer(rf"\b{w}\b", prose, flags=re.IGNORECASE):
            errors.append(f"U.S. spelling '{m.group(0)}' found in prose")

    abs_m = re.search(r"\\textbf\{Abstract\.\}\\quad(.*?)\\vspace\{4pt\}", clean, flags=re.S)
    if abs_m:
        abs_txt = re.sub(r"\\[a-zA-Z]+\{([^}]*)\}", r"\1", abs_m.group(1))
        abs_txt = re.sub(r"\\[a-zA-Z]+", " ", abs_txt)
        abs_words = len(re.findall(r"\b[\w\-]+\b", abs_txt))
        print(f"Abstract word count: {abs_words}")
        if abs_words > max_abstract_words:
            warnings.append(f"Abstract word count ({abs_words}) > {max_abstract_words}")

    return errors, warnings


def lint_pdf(pdf_path: Path) -> list[str]:
    from pypdf import PdfReader

    errors: list[str] = []
    reader = PdfReader(str(pdf_path))
    full_text = re.sub(r"\s+", " ", " ".join(p.extract_text() or "" for p in reader.pages))
    print(f"PDF: {pdf_path} | pages={len(reader.pages)} | size={pdf_path.stat().st_size:,} bytes")
    if "??" in full_text:
        errors.append("PDF contains unresolved '??' reference")
    if "Affiliation Placeholder" in full_text:
        errors.append("PDF contains 'Affiliation Placeholder'")
    if "`" in full_text:
        errors.append("PDF contains stray raw backtick '`'")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser(description="Lint arXiv LaTeX source and optional compiled PDF.")
    ap.add_argument("--tex", required=True, type=Path, help="Path to .tex file")
    ap.add_argument("--pdf", type=Path, default=None, help="Optional path to compiled .pdf file")
    ap.add_argument("--max-abstract-words", type=int, default=270, help="Warn if abstract exceeds this count")
    args = ap.parse_args()

    errors, warnings = lint_tex(args.tex, args.max_abstract_words)
    if args.pdf is not None:
        errors.extend(lint_pdf(args.pdf))

    print(f"Lint complete: {len(errors)} errors, {len(warnings)} warnings")
    for w in warnings:
        print("  WARN:", w)
    for e in errors:
        print("  ERR :", e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
