#!/usr/bin/env python3
"""Query Google Books Ngram Viewer JSON API to inspect phrase usage trajectories."""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


API_URL = "https://books.google.com/ngrams/json"


def fetch_ngrams(
    phrases: list[str],
    year_start: int,
    year_end: int,
    corpus: str,
    smoothing: int,
    timeout: float,
) -> tuple[list[dict[str, Any]], str | None]:
    """Fetch ngram time series from Google Books Ngram JSON API."""
    params = urllib.parse.urlencode(
        {
            "content": ",".join(phrases),
            "year_start": year_start,
            "year_end": year_end,
            "corpus": corpus,
            "smoothing": smoothing,
        }
    )
    url = f"{API_URL}?{params}"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "lyric-phonetics-sleuth/1.0 (+https://books.google.com/ngrams)"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = resp.read().decode("utf-8")
        data = json.loads(payload)
        if not isinstance(data, list):
            return [], f"Unexpected API response type: {type(data).__name__}"
        return data, None
    except urllib.error.HTTPError as exc:
        return [], f"HTTP {exc.code} from Google Ngrams ({exc.reason})"
    except urllib.error.URLError as exc:
        return [], f"Network error querying Google Ngrams ({exc.reason})"
    except (TimeoutError, json.JSONDecodeError, ValueError) as exc:
        return [], f"Failed parsing Google Ngrams response ({exc})"


def summarize_series(
    phrase: str, timeseries: list[float], year_start: int
) -> dict[str, Any]:
    """Compute decade means, peak year, and first-surge decade (>=15% of peak)."""
    if not timeseries:
        return {
            "phrase": phrase,
            "found": False,
            "peak_year": None,
            "peak_value": 0.0,
            "first_surge_decade": None,
            "decade_means": {},
        }

    years = [year_start + i for i in range(len(timeseries))]
    peak_idx = max(range(len(timeseries)), key=lambda i: timeseries[i])
    peak_val = float(timeseries[peak_idx])
    peak_year = years[peak_idx]

    decade_buckets: dict[int, list[float]] = {}
    for yr, val in zip(years, timeseries):
        dec = (yr // 10) * 10
        decade_buckets.setdefault(dec, []).append(float(val))

    decade_means = {
        f"{dec}s": sum(vals) / len(vals) for dec, vals in sorted(decade_buckets.items())
    }

    first_surge = None
    if peak_val > 0.0:
        threshold = 0.15 * peak_val
        for dec_label, mean_val in decade_means.items():
            if mean_val >= threshold:
                first_surge = dec_label
                break

    return {
        "phrase": phrase,
        "found": True,
        "peak_year": peak_year,
        "peak_value": peak_val,
        "first_surge_decade": first_surge,
        "decade_means": decade_means,
    }


def format_markdown(summaries: list[dict[str, Any]], corpus: str) -> str:
    """Render ngram summaries as a mobile-friendly Markdown table."""
    all_decades: list[str] = []
    for item in summaries:
        for dec in item["decade_means"]:
            if dec not in all_decades:
                all_decades.append(dec)

    lines = [
        f"### Diachronic Ngram Trajectory (`{corpus}`)",
        "",
        "| Phrase | Peak Year | First Surge (>=15% peak) | Peak Freq |",
        "| :--- | :---: | :---: | :---: |",
    ]
    for item in summaries:
        if not item["found"]:
            lines.append(f"| `{item['phrase']}` | — | — | not found |")
        else:
            lines.append(
                f"| `{item['phrase']}` | {item['peak_year']} | "
                f"{item['first_surge_decade'] or '—'} | {item['peak_value']:.2e} |"
            )

    if all_decades:
        lines.extend(["", "#### Decade Means", ""])
        header = "| Phrase | " + " | ".join(all_decades) + " |"
        sep = "| :--- | " + " | ".join([":---:"] * len(all_decades)) + " |"
        lines.extend([header, sep])
        for item in summaries:
            row_vals = [
                f"{item['decade_means'][d]:.1e}" if d in item["decade_means"] else "—"
                for d in all_decades
            ]
            lines.append(f"| `{item['phrase']}` | " + " | ".join(row_vals) + " |")

    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check historical phrase frequency curves via Google Books Ngrams."
    )
    parser.add_argument("phrases", nargs="+", help="1 or more phrases to query")
    parser.add_argument("--start", type=int, default=1940, help="Start year (default: 1940)")
    parser.add_argument("--end", type=int, default=2019, help="End year (default: 2019)")
    parser.add_argument(
        "--corpus", default="en-2019", help="Ngram corpus ID (default: en-2019)"
    )
    parser.add_argument("--smoothing", type=int, default=3, help="Smoothing window (default: 3)")
    parser.add_argument("--timeout", type=float, default=10.0, help="HTTP timeout in seconds")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args()

    raw_series, err = fetch_ngrams(
        args.phrases, args.start, args.end, args.corpus, args.smoothing, args.timeout
    )

    by_phrase = {
        str(entry.get("ngram", "")).lower(): entry.get("timeseries", [])
        for entry in raw_series
        if isinstance(entry, dict)
    }

    summaries = [
        summarize_series(
            phrase,
            by_phrase.get(phrase.lower(), []),
            args.start,
        )
        for phrase in args.phrases
    ]

    if args.json:
        print(
            json.dumps(
                {
                    "corpus": args.corpus,
                    "year_start": args.start,
                    "year_end": args.end,
                    "warning": err,
                    "results": summaries,
                },
                indent=2,
            )
        )
        return 0

    if err:
        print(f"WARNING: {err}", file=sys.stderr)
        print(
            "Fallback: Ngram API unavailable; rely on historical attestation checks and web search.",
            file=sys.stderr,
        )
        return 0

    print(format_markdown(summaries, args.corpus))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
