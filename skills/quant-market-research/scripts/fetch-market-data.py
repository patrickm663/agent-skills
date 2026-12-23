#!/data/data/com.termux/files/usr/bin/env python3
"""Fetch public equity/ETF quotes, OHLCV CSVs, FRED macro series, and SEC EDGAR facts."""

import argparse
import csv
import datetime as dt
import io
import json
import pathlib
import sys
import urllib.parse
import urllib.request

DEFAULT_UA = "Mozilla/5.0 (compatible; TermuxQuantResearch/1.0)"


def fetch_bytes(url: str, user_agent: str = DEFAULT_UA, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": user_agent, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_yahoo_chart(ticker: str, range_str: str, interval: str) -> dict:
    sym = urllib.parse.quote(ticker.upper())
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
        f"?range={urllib.parse.quote(range_str)}&interval={urllib.parse.quote(interval)}&events=div,splits"
    )
    payload = json.loads(fetch_bytes(url).decode("utf-8"))
    chart = payload.get("chart", {})
    if chart.get("error"):
        raise SystemExit(f"Yahoo Finance error for {ticker}: {chart['error']}")
    results = chart.get("result") or []
    if not results:
        raise SystemExit(f"No chart data returned for {ticker}")
    return results[0]


def cmd_quote(args: argparse.Namespace) -> int:
    data = fetch_yahoo_chart(args.ticker, "5d", "1d")
    meta = data.get("meta", {})
    price = meta.get("regularMarketPrice")
    prev = meta.get("chartPreviousClose") or meta.get("previousClose")
    chg_pct = ((price - prev) / prev * 100.0) if (price is not None and prev) else None
    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = {
        "fetched_utc": now_utc,
        "symbol": meta.get("symbol", args.ticker.upper()),
        "currency": meta.get("currency"),
        "exchange": meta.get("fullExchangeName") or meta.get("exchangeName"),
        "instrument_type": meta.get("instrumentType"),
        "price": price,
        "previous_close": prev,
        "change_pct": round(chg_pct, 3) if chg_pct is not None else None,
        "day_high": meta.get("regularMarketDayHigh"),
        "day_low": meta.get("regularMarketDayLow"),
        "fifty_two_week_high": meta.get("fiftyTwoWeekHigh"),
        "fifty_two_week_low": meta.get("fiftyTwoWeekLow"),
        "volume": meta.get("regularMarketVolume"),
    }
    print(json.dumps(out, indent=2))
    return 0


def cmd_history(args: argparse.Namespace) -> int:
    data = fetch_yahoo_chart(args.ticker, args.range, args.interval)
    timestamps = data.get("timestamp") or []
    quote = (data.get("indicators", {}).get("quote") or [{}])[0]
    adj = (data.get("indicators", {}).get("adjclose") or [{}])[0].get("adjclose") or []
    opens = quote.get("open") or []
    highs = quote.get("high") or []
    lows = quote.get("low") or []
    closes = quote.get("close") or []
    volumes = quote.get("volume") or []

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["date", "open", "high", "low", "close", "adjclose", "volume"])
    rows = 0
    for i, ts in enumerate(timestamps):
        close = closes[i] if i < len(closes) else None
        if close is None:
            continue
        date_str = dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d")
        writer.writerow([
            date_str,
            opens[i] if i < len(opens) else "",
            highs[i] if i < len(highs) else "",
            lows[i] if i < len(lows) else "",
            close,
            adj[i] if i < len(adj) else close,
            volumes[i] if i < len(volumes) else "",
        ])
        rows += 1

    text = buf.getvalue()
    if args.out:
        out_path = pathlib.Path(args.out).expanduser()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
        print(f"Wrote {rows} rows to {out_path}")
    else:
        print(text, end="")
    return 0


def cmd_fred(args: argparse.Namespace) -> int:
    sid = urllib.parse.quote(args.series_id.upper())
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
    text = fetch_bytes(url).decode("utf-8")
    if args.out:
        out_path = pathlib.Path(args.out).expanduser()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
        print(f"Saved FRED series {args.series_id.upper()} to {out_path}")
        return 0
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        raise SystemExit(f"Empty response for FRED series {args.series_id}")
    header, body = lines[0], lines[1:]
    print(header)
    for ln in body[-args.tail:]:
        print(ln)
    return 0


def cmd_sec_facts(args: argparse.Namespace) -> int:
    ua = args.user_agent.strip()
    if not ua or "@" not in ua:
        raise SystemExit("SEC EDGAR requires --user-agent with name and contact email (e.g. 'Jane Doe jane@example.com').")
    ticker = args.ticker.upper()
    tickers_raw = fetch_bytes("https://www.sec.gov/files/company_tickers.json", user_agent=ua)
    mapping = json.loads(tickers_raw.decode("utf-8"))
    cik = None
    title = None
    for entry in mapping.values():
        if str(entry.get("ticker", "")).upper() == ticker:
            cik = str(entry["cik_str"]).zfill(10)
            title = entry.get("title")
            break
    if not cik:
        raise SystemExit(f"Ticker '{ticker}' not found in SEC company_tickers.json")

    facts_url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
    facts_bytes = fetch_bytes(facts_url, user_agent=ua, timeout=30)
    if args.out:
        out_path = pathlib.Path(args.out).expanduser()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(facts_bytes)
        print(f"Saved SEC XBRL facts for {ticker} ({title}, CIK {cik}) to {out_path}")
    else:
        facts = json.loads(facts_bytes.decode("utf-8"))
        us_gaap = facts.get("facts", {}).get("us-gaap", {})
        print(json.dumps({
            "entityName": facts.get("entityName"),
            "cik": cik,
            "us_gaap_tag_count": len(us_gaap),
            "sample_tags": sorted(us_gaap.keys())[:25],
        }, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Fetch public market, FRED, and SEC EDGAR data.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_q = sub.add_parser("quote", help="Fetch latest quote snapshot for a ticker")
    p_q.add_argument("ticker", help="Ticker symbol (e.g. AAPL, SPY, BTC-USD)")
    p_q.set_defaults(func=cmd_quote)

    p_h = sub.add_parser("history", help="Fetch historical OHLCV CSV")
    p_h.add_argument("ticker", help="Ticker symbol")
    p_h.add_argument("--range", default="1y", help="Yahoo range (1mo, 6mo, 1y, 5y, max)")
    p_h.add_argument("--interval", default="1d", help="Bar interval (1d, 1wk, 1mo)")
    p_h.add_argument("--out", help="Output CSV file path")
    p_h.set_defaults(func=cmd_history)

    p_f = sub.add_parser("fred", help="Fetch FRED macro CSV series")
    p_f.add_argument("series_id", help="FRED series ID (e.g. DGS10, FEDFUNDS, CPIAUCSL)")
    p_f.add_argument("--tail", type=int, default=12, help="Rows to print when --out is omitted")
    p_f.add_argument("--out", help="Output CSV file path")
    p_f.set_defaults(func=cmd_fred)

    p_s = sub.add_parser("sec-facts", help="Fetch SEC EDGAR XBRL company facts")
    p_s.add_argument("ticker", help="US equity ticker symbol")
    p_s.add_argument("--user-agent", required=True, help="SEC policy User-Agent: 'Name email@domain'")
    p_s.add_argument("--out", help="Output JSON file path")
    p_s.set_defaults(func=cmd_sec_facts)

    return parser


if __name__ == "__main__":
    cli = build_parser()
    parsed = cli.parse_args()
    sys.exit(parsed.func(parsed))
