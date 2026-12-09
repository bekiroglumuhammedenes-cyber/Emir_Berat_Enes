"""Evaluate 14 individual one-session forecasting experiments using the AAPL protocol."""

import argparse
import hashlib
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd

from aapl_backtest import METHODS, examples, forecasts, scores

ROOT = Path(__file__).resolve().parents[1]
SYMBOLS = "AAPL ADBE AMZN CRM CSCO GOOGL IBM INTC META MSFT NFLX NVDA ORCL TSLA".split()


def read_panel(path):
    raw = path.read_bytes()
    panel = pd.read_csv(io.BytesIO(raw), parse_dates=["date"])
    needed = {"stock_symbol", "date", "adj_close", "volume"}
    if not needed.issubset(panel):
        raise ValueError(f"{path}: missing fields {sorted(needed - set(panel))}")
    if set(panel.stock_symbol) != set(SYMBOLS):
        raise ValueError(f"{path}: expected the 14 project symbols; received {sorted(set(panel.stock_symbol))}")
    if panel.duplicated(["stock_symbol", "date"]).any() or panel["date"].isna().any():
        raise ValueError(f"{path}: duplicate symbol / date or missing date")
    values = panel[["adj_close", "volume"]].to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values <= 0).any():
        raise ValueError(f"{path}: expected strictly positive, finite prices and volumes")
    by_symbol = {
        sym: rows.set_index("date").sort_index()[["adj_close", "volume"]]
        for sym, rows in panel.groupby("stock_symbol")
    }
    return by_symbol, hashlib.sha256(raw).hexdigest()


def compare(pred, stage, methods):
    result = scores(pred, stage, methods)
    within = {
        m: int(((pred[m] - pred.actual).abs() <= 0.01 * pred.actual).sum())
        for m in methods
    }
    result["within_1pct_count"] = result["method"].map(within)
    result["within_1pct_rate_pct"] = 100 * result["within_1pct_count"] / result["sessions"]
    return result


def metrics_record(frame, method):
    """Keep JSON types compatible with the public web display."""
    row = frame.loc[frame.method.eq(method)].iloc[0].to_dict()
    for name in ("first_target", "last_target"):
        row[name] = str(row[name])
    return row


def evaluate_symbol(symbol, archive, current):
    metadata = {"pilot": {}, "current": {}}
    archive_cases = examples(archive)
    pilot = forecasts(archive, archive_cases, "2020-01-01", "2022-12-31", METHODS, metadata["pilot"])
    observations = [pilot.assign(stage="pilot")]
    summaries = [compare(pilot, "pilot", METHODS)]
    current_cases = examples(current)
    validation_parts = []
    for year in (2023, 2024, 2025):
        fold = forecasts(current, current_cases, f"{year}-01-01", f"{year}-12-31",
                         METHODS, metadata["current"])
        if len(fold) < 245 or fold["target_date"].max().month != 12:
            raise ValueError(f"{symbol}: incomplete validation year {year}")
        validation_parts.append(fold)
        summaries.append(compare(fold, str(year), METHODS))
    validation = pd.concat(validation_parts)
    validation_metrics = compare(validation, "validation_2023_2025", METHODS)
    selected = validation_metrics.loc[validation_metrics.mae_usd.idxmin(), "method"]
    finalists = list(dict.fromkeys(["naive", selected]))
    final = forecasts(current, current_cases, "2026-01-01", "2026-12-31", finalists, metadata["current"])
    final_metrics = compare(final, "final_2026_to_last_observed", finalists)
    summaries.extend([validation_metrics, final_metrics])
    observations.extend([validation.assign(stage="validation"), final.assign(stage="final")])
    summary = {
        "symbol": symbol, "selected_method": selected,
        "validation_mae_usd": float(validation_metrics.mae_usd.min()),
        "final": metrics_record(final_metrics, selected),
        "baseline": metrics_record(final_metrics, "naive"),
    }
    combined = pd.concat(observations)
    combined.insert(0, "symbol", symbol)
    tables = pd.concat(summaries, ignore_index=True)
    tables.insert(0, "symbol", symbol)
    final_comparison = final[["target_date", "actual", "naive"]].assign(selected=final[selected])
    return summary, tables, combined, metadata, final_comparison


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pilot-prices", type=Path, default=ROOT / "data/big_tech_stock_prices.csv")
    ap.add_argument("--prices", required=True, type=Path, help="Validated 14-company daily snapshot")
    ap.add_argument("--out", type=Path, default=ROOT / "analysis/panel")
    ap.add_argument("--private-predictions", required=True, type=Path,
                    help="Local daily output path; keep outside the public repo")
    args = ap.parse_args()
    old, old_hash = read_panel(args.pilot_prices)
    current, current_hash = read_panel(args.prices)
    # All 14 companies were listed throughout the scoring years. Require equal target coverage.
    reference = current["AAPL"].loc["2023":].index
    for symbol, frame in current.items():
        if not reference.equals(frame.loc["2023":].index):
            raise ValueError(f"{symbol}: current scoring sessions differ from AAPL")
    stats, predictions, companies, finals, runs = [], [], [], [], {}
    for symbol in SYMBOLS:
        company, metrics, dated, run, final = evaluate_symbol(symbol, old[symbol], current[symbol])
        companies.append(company)
        stats.append(metrics)
        predictions.append(dated)
        runs[symbol] = run
        finals.append(final)
        print(f"{symbol}: {company['selected_method']}; {company['final']['sessions']} final targets", flush=True)
    final = compare(pd.concat(finals), "final_2026_company_sessions", ["naive", "selected"])
    overview = {
        "forecast_horizon": "one next observed market session after close",
        "price_unit": "adjusted USD", "tolerance": "abs(prediction - actual) <= 0.01 * actual",
        "selection_rule": "Per-symbol lowest pooled 2023-2025 validation MAE; ties: naive, ridge, arima.",
        "pilot_input_sha256": old_hash, "current_input_sha256": current_hash,
        "panel": {name: metrics_record(final, name) for name in ["naive", "selected"]},
        "companies": companies,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    args.private_predictions.parent.mkdir(parents=True, exist_ok=True)
    pd.concat(predictions).to_csv(args.private_predictions, float_format="%.9f")
    pd.concat(stats).to_csv(args.out / "metrics.csv", index=False, float_format="%.9f")
    for name, data in [("summary", overview), ("folds", runs)]:
        (args.out / f"{name}.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                                              encoding="utf-8")
    print(final.to_string(index=False))


if __name__ == "__main__":
    main()
