"""Rebuild the three 2030-table horizons and backcheck the December-to-December rule."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd

from panel_scenario import BLOCK, CALENDAR, PATHS, YEARS, scenarios

ROOT = Path(__file__).resolve().parents[1]
AS_OF = pd.Timestamp("2026-12-08")
TARGETS = pd.to_datetime(["2027-03-08", "2027-12-08", "2030-12-31"])


def last_session_on_or_before(date):
    days = CALENDAR.valid_days(date - pd.Timedelta(days=10), date)
    return days[-1].tz_localize(None)


def summarize(frame):
    return {
        "cases": len(frame),
        "inside_band": int(frame.inside_band.sum()),
        "coverage_pct": float(100 * frame.inside_band.mean()),
        "median_mape_pct": float(frame.scenario_ape_pct.mean()),
        "flat_mape_pct": float(frame.flat_ape_pct.mean()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prices", type=Path, required=True)
    parser.add_argument("--summary", type=Path, default=ROOT / "analysis/panel/summary.json")
    parser.add_argument("--out", type=Path, default=ROOT / "analysis/panel")
    args = parser.parse_args()
    metadata = json.loads(args.summary.read_text(encoding="utf-8-sig"))
    digest = sha256(args.prices.read_bytes()).hexdigest()
    if digest != metadata["current_input_sha256"]:
        raise ValueError("Input differs from the daily-model evaluation snapshot")
    df = pd.read_csv(args.prices, usecols=["stock_symbol", "date", "adj_close"], parse_dates=["date"])
    prices = df.pivot(index="date", columns="stock_symbol", values="adj_close").sort_index()
    symbols = sorted(company["symbol"] for company in metadata["companies"])
    if sorted(prices.columns) != symbols or prices.index[-1] != AS_OF:
        raise ValueError("Unexpected panel symbols or last observed session")
    # Use only origins with a complete five-year lookback for every company. Start at
    # the first session shared by all symbols (META joined the sample in May 2012).
    common_start = prices.dropna().index[0]
    cases, projections = [], []
    for symbol in symbols:
        series = prices[symbol].dropna()
        for day, bounds in zip(TARGETS, scenarios(symbol, series, AS_OF, TARGETS)):
            low, median, high = bounds
            projections.append({"symbol":symbol, "origin":AS_OF.date(), "target":day.date(),
                                "anchor":series.at[AS_OF], "low":low, "median":median, "high":high})
        for year in range(common_start.year, AS_OF.year - 3):
            origin = last_session_on_or_before(pd.Timestamp(year, 12, 8))
            end = last_session_on_or_before(pd.Timestamp(year + 4, 12, 31))
            if origin - pd.DateOffset(years=YEARS) < common_start or end > AS_OF:
                continue
            # Physically truncate at origin; held-out prices cannot enter the simulator.
            low, median, high = scenarios(symbol, series.loc[:origin], origin, [end])[0]
            actual = series.at[end]
            cases.append({"symbol":symbol, "origin":str(origin.date()), "target":str(end.date()),
                          "inside_band":bool(low <= actual <= high),
                          "scenario_ape_pct":100 * abs(median / actual - 1),
                          "flat_ape_pct":100 * abs(series.at[origin] / actual - 1)})
    scored = pd.DataFrame(cases)
    by_origin = scored.groupby("origin", sort=True)
    if scored.empty or not by_origin.symbol.nunique().eq(len(symbols)).all():
        raise ValueError("Incomplete four-year backcheck")
    stats = {"as_of":str(AS_OF.date()), "source_sha256":digest, "paths":PATHS,
             "block_sessions":BLOCK, "lookback_years":YEARS, "overall":summarize(scored),
             "by_origin":{origin:summarize(fold) for origin,fold in by_origin}}
    args.out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(projections).to_csv(args.out/"scenarios_to_2030.csv", index=False, float_format="%.2f")
    scored.to_csv(args.out/"four_year_backcheck.csv", index=False, float_format="%.6f")
    (args.out/"four_year_summary.json").write_text(json.dumps(stats,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps(stats["overall"], indent=2))


if __name__ == "__main__":
    main()
