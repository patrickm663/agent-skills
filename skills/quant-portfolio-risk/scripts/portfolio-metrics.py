#!/data/data/com.termux/files/usr/bin/env python3
"""Compute portfolio performance, drawdown, and tail-risk metrics from CSVs (stdlib only)."""

import argparse
import csv
import json
import math
import pathlib
import random
import statistics
import sys


def load_csv(path: pathlib.Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise SystemExit(f"Empty CSV or missing header: {path}")
        rows = sorted(list(reader), key=lambda r: r.get("date", ""))
        return list(reader.fieldnames), rows


def parse_weights(spec: str | None, asset_cols: list[str]) -> dict[str, float]:
    if not spec:
        w = 1.0 / len(asset_cols)
        return {c: w for c in asset_cols}
    weights: dict[str, float] = {}
    for item in spec.split(","):
        if "=" not in item:
            raise SystemExit(f"Invalid --weights item '{item}'. Expected COL=WEIGHT.")
        k, v = item.split("=", 1)
        k = k.strip()
        if k not in asset_cols:
            raise SystemExit(f"Weight column '{k}' not found in CSV columns {asset_cols}.")
        weights[k] = float(v)
    total = sum(weights.values())
    if total <= 0:
        raise SystemExit("Sum of weights must be positive.")
    return {k: v / total for k, v in weights.items()}


def prices_to_returns(
    fieldnames: list[str],
    rows: list[dict[str, str]],
    weights_spec: str | None,
    benchmark_col: str | None,
) -> tuple[list[str], list[float], list[float] | None]:
    date_col = "date" if "date" in fieldnames else fieldnames[0]
    candidate_cols = [c for c in fieldnames if c != date_col]
    if not candidate_cols:
        raise SystemExit("No price columns found in CSV.")
    if len(candidate_cols) == 1 and not weights_spec:
        asset_cols = candidate_cols
    elif "adjclose" in candidate_cols and "close" in candidate_cols and not weights_spec:
        asset_cols = ["adjclose"]
    elif "close" in candidate_cols and not weights_spec and {"open", "high", "low"}.issubset(candidate_cols):
        asset_cols = ["close"]
    else:
        asset_cols = [c for c in candidate_cols if c != benchmark_col] or candidate_cols

    weights = parse_weights(weights_spec, asset_cols)
    dates: list[str] = []
    port_rets: list[float] = []
    bench_rets: list[float] | None = [] if benchmark_col else None

    prev_vals: dict[str, float] | None = None
    prev_bench: float | None = None
    for row in rows:
        try:
            curr = {c: float(row[c]) for c in weights}
            bval = float(row[benchmark_col]) if benchmark_col else None
        except (ValueError, KeyError, TypeError):
            continue
        if prev_vals is not None:
            r_p = sum(weights[c] * ((curr[c] / prev_vals[c]) - 1.0) for c in weights if prev_vals[c] > 0)
            dates.append(row.get(date_col, ""))
            port_rets.append(r_p)
            if bench_rets is not None and prev_bench and bval is not None:
                bench_rets.append((bval / prev_bench) - 1.0)
        prev_vals = curr
        prev_bench = bval

    return dates, port_rets, bench_rets


def load_returns_csv(
    fieldnames: list[str],
    rows: list[dict[str, str]],
    return_col: str | None,
    benchmark_col: str | None,
) -> tuple[list[str], list[float], list[float] | None]:
    date_col = "date" if "date" in fieldnames else fieldnames[0]
    rcol = return_col or next((c for c in fieldnames if c not in {date_col, benchmark_col}), None)
    if not rcol:
        raise SystemExit("Could not determine return column.")
    dates, rets = [], []
    bench: list[float] | None = [] if benchmark_col else None
    for row in rows:
        try:
            r = float(row[rcol])
            b = float(row[benchmark_col]) if benchmark_col else None
        except (ValueError, KeyError, TypeError):
            continue
        dates.append(row.get(date_col, ""))
        rets.append(r)
        if bench is not None and b is not None:
            bench.append(b)
    return dates, rets, bench


def demo_series(n: int = 252) -> tuple[list[str], list[float], list[float]]:
    rng = random.Random(42)
    dates = [f"D{i+1:03d}" for i in range(n)]
    bench = [rng.gauss(0.00035, 0.010) for _ in range(n)]
    port = [0.85 * b + rng.gauss(0.00015, 0.0055) for b in bench]
    return dates, port, bench


def quantile_sorted(sorted_vals: list[float], q: float) -> float:
    idx = q * (len(sorted_vals) - 1)
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return sorted_vals[lo]
    frac = idx - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def compute_metrics(
    dates: list[str],
    rets: list[float],
    bench: list[float] | None,
    rf: float,
    periods: int,
) -> dict:
    n = len(rets)
    if n < 2:
        raise SystemExit("Need at least 2 return observations.")

    wealth = 1.0
    peak = 1.0
    peak_idx = 0
    max_dd = 0.0
    dd_peak_date = dates[0]
    dd_trough_date = dates[0]
    dd_peak_val = 1.0
    recovered_date = None

    wealth_path = []
    for i, r in enumerate(rets):
        wealth *= 1.0 + r
        wealth_path.append(wealth)
        if wealth >= peak:
            peak = wealth
            peak_idx = i
        dd = (wealth / peak) - 1.0
        if dd < max_dd:
            max_dd = dd
            dd_peak_date = dates[peak_idx]
            dd_trough_date = dates[i]
            dd_peak_val = peak
            recovered_date = None
        elif recovered_date is None and max_dd < 0.0 and wealth >= dd_peak_val:
            recovered_date = dates[i]

    cum_ret = wealth - 1.0
    years = n / periods
    cagr = (wealth ** (1.0 / years) - 1.0) if (wealth > 0 and years > 0) else float("nan")
    mean_r = statistics.mean(rets)
    vol_p = statistics.stdev(rets)
    ann_vol = vol_p * math.sqrt(periods)
    rf_p = rf / periods

    excess = [r - rf_p for r in rets]
    sharpe = (statistics.mean(excess) / vol_p * math.sqrt(periods)) if vol_p > 0 else float("nan")
    downside = [min(0.0, r - rf_p) for r in rets]
    down_dev = math.sqrt(sum(d * d for d in downside) / n)
    sortino = (statistics.mean(excess) / down_dev * math.sqrt(periods)) if down_dev > 0 else float("nan")
    calmar = (cagr / abs(max_dd)) if max_dd < 0 else float("nan")

    # Higher moments & VaR/CVaR (reported as positive loss magnitudes)
    z_vals = [(r - mean_r) / vol_p for r in rets] if vol_p > 0 else [0.0] * n
    skew = sum(z ** 3 for z in z_vals) / n
    ex_kurt = (sum(z ** 4 for z in z_vals) / n) - 3.0

    srt = sorted(rets)
    q05 = quantile_sorted(srt, 0.05)
    q01 = quantile_sorted(srt, 0.01)
    tail05 = [r for r in srt if r <= q05]
    tail01 = [r for r in srt if r <= q01]
    var95 = -q05
    var99 = -q01
    cvar95 = -statistics.mean(tail05) if tail05 else var95
    cvar99 = -statistics.mean(tail01) if tail01 else var99

    z95 = -1.6448536269514722
    z_cf = z95 + (z95 ** 2 - 1.0) * skew / 6.0 + (z95 ** 3 - 3.0 * z95) * ex_kurt / 24.0 - (2.0 * z95 ** 3 - 5.0 * z95) * (skew ** 2) / 36.0
    cf_var95 = -(mean_r + z_cf * vol_p)

    out = {
        "observations": n,
        "start_date": dates[0],
        "end_date": dates[-1],
        "periods_per_year": periods,
        "risk_free_rate": rf,
        "cumulative_return": cum_ret,
        "cagr": cagr,
        "annual_volatility": ann_vol,
        "sharpe": sharpe,
        "sortino": sortino,
        "calmar": calmar,
        "max_drawdown": max_dd,
        "dd_peak_date": dd_peak_date,
        "dd_trough_date": dd_trough_date,
        "dd_recovery_date": recovered_date or "Unrecovered",
        "var_95_period": var95,
        "cvar_95_period": cvar95,
        "var_99_period": var99,
        "cvar_99_period": cvar99,
        "cornish_fisher_var_95": cf_var95,
        "skewness": skew,
        "excess_kurtosis": ex_kurt,
        "win_rate": sum(1 for r in rets if r > 0) / n,
    }

    if bench and len(bench) == n:
        mean_b = statistics.mean(bench)
        var_b = sum((b - mean_b) ** 2 for b in bench) / (n - 1)
        cov_pb = sum((p - mean_r) * (b - mean_b) for p, b in zip(rets, bench)) / (n - 1)
        std_b = math.sqrt(var_b)
        beta = (cov_pb / var_b) if var_b > 0 else float("nan")
        corr = (cov_pb / (vol_p * std_b)) if (vol_p > 0 and std_b > 0) else float("nan")
        ann_alpha = ((mean_r - rf_p) - beta * (mean_b - rf_p)) * periods if not math.isnan(beta) else float("nan")
        active = [p - b for p, b in zip(rets, bench)]
        te = statistics.stdev(active) * math.sqrt(periods)
        ir = (statistics.mean(active) * periods / te) if te > 0 else float("nan")
        out["benchmark"] = {
            "beta": beta,
            "annual_alpha": ann_alpha,
            "correlation": corr,
            "tracking_error": te,
            "information_ratio": ir,
        }

    return out


def format_report(m: dict) -> str:
    pct = lambda x: f"{x * 100:.2f}%" if not math.isnan(x) else "N/A"
    flt = lambda x: f"{x:.3f}" if not math.isnan(x) else "N/A"
    lines = [
        f"Portfolio Risk Report ({m['start_date']} -> {m['end_date']}, n={m['observations']}, rf={pct(m['risk_free_rate'])})",
        "-" * 72,
        f"Cumulative Return : {pct(m['cumulative_return']):>10} | CAGR              : {pct(m['cagr'])}",
        f"Annual Volatility : {pct(m['annual_volatility']):>10} | Win Rate          : {pct(m['win_rate'])}",
        f"Sharpe Ratio      : {flt(m['sharpe']):>10} | Sortino Ratio     : {flt(m['sortino'])}",
        f"Calmar Ratio      : {flt(m['calmar']):>10} | Max Drawdown      : {pct(m['max_drawdown'])}",
        f"DD Window         : peak={m['dd_peak_date']} trough={m['dd_trough_date']} recovery={m['dd_recovery_date']}",
        f"Hist VaR 95% / 99%: {pct(m['var_95_period'])} / {pct(m['var_99_period'])} (per period)",
        f"Hist CVaR 95%/99% : {pct(m['cvar_95_period'])} / {pct(m['cvar_99_period'])} (per period)",
        f"Cornish-Fisher 95%: {pct(m['cornish_fisher_var_95'])} | Skew={flt(m['skewness'])} ExKurt={flt(m['excess_kurtosis'])}",
    ]
    if "benchmark" in m:
        b = m["benchmark"]
        lines.append("-" * 72)
        lines.append(
            f"Benchmark Beta={flt(b['beta'])} | Alpha(ann)={pct(b['annual_alpha'])} | "
            f"Corr={flt(b['correlation'])} | TE={pct(b['tracking_error'])} | IR={flt(b['information_ratio'])}"
        )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Compute portfolio risk and performance metrics.")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--prices", help="Path to price CSV")
    src.add_argument("--returns", help="Path to return CSV")
    src.add_argument("--demo", action="store_true", help="Run on deterministic synthetic returns")
    parser.add_argument("--weights", help="Comma-separated COL=WEIGHT pairs for multi-asset price CSV")
    parser.add_argument("--return-col", help="Return column name when using --returns")
    parser.add_argument("--benchmark", help="Benchmark column name in CSV")
    parser.add_argument("--rf", type=float, default=0.04, help="Annualized risk-free rate (default: 0.04)")
    parser.add_argument("--periods-per-year", type=int, default=252, help="Periods per year (default: 252)")
    parser.add_argument("--json", action="store_true", help="Output JSON instead of text table")

    args = parser.parse_args()
    if args.demo:
        dates, rets, bench = demo_series()
    elif args.prices:
        cols, rows = load_csv(pathlib.Path(args.prices).expanduser())
        dates, rets, bench = prices_to_returns(cols, rows, args.weights, args.benchmark)
    else:
        cols, rows = load_csv(pathlib.Path(args.returns).expanduser())
        dates, rets, bench = load_returns_csv(cols, rows, args.return_col, args.benchmark)

    metrics = compute_metrics(dates, rets, bench, args.rf, args.periods_per_year)
    if args.json:
        print(json.dumps(metrics, indent=2))
    else:
        print(format_report(metrics))
    return 0


if __name__ == "__main__":
    sys.exit(main())
