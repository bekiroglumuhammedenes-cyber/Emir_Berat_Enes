"""Build monthly 2027 AAPL/peer scenarios and evaluate the same rule on earlier years."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pandas_market_calendars as mcal

PATHS = 10_000
BLOCK = 20
YEARS = 5
CALENDAR = mcal.get_calendar("NYSE")


def scenarios(symbol, prices, origin, targets):
    """Return the 10th, 50th and 90th simulated percentiles at trading-session targets."""
    history = prices.loc[:origin]
    returns = np.log(history).diff().dropna()
    returns = returns.loc[returns.index > origin - pd.DateOffset(years=YEARS)]
    if len(returns) < 1100 or history.index[-1] != origin:
        raise ValueError(f"Insufficient history for {symbol} on {origin.date()}")
    horizon = CALENDAR.valid_days(origin + pd.Timedelta(days=1), targets[-1]).tz_localize(None)
    steps = horizon.get_indexer(targets) + 1
    if (steps <= 0).any():
        raise ValueError("Requested horizon is not an exchange session")
    seed = int.from_bytes(hashlib.sha256(f"v1/{symbol}/{origin.date()}".encode()).digest()[:8], "big")
    rng = np.random.default_rng(seed)
    n = len(returns)
    starts = rng.integers(0, n - BLOCK + 1, size=(PATHS, (len(horizon) + BLOCK - 1) // BLOCK))
    # Cumulative returns make it possible to compute each block without allocating daily paths.
    cumul = np.r_[0., returns.cumsum().to_numpy()]
    block_ends = np.c_[np.zeros(PATHS), (cumul[starts + BLOCK] - cumul[starts]).cumsum(axis=1)]
    values = []
    for step in steps:
        full, left = divmod(int(step), BLOCK)
        change = block_ends[:, full].copy()
        if left:
            change += cumul[starts[:, full] + left] - cumul[starts[:, full]]
        levels = float(history.iloc[-1]) * np.exp(change)
        values.append(np.quantile(levels, [0.1, 0.5, 0.9]))
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prices", required=True, type=Path)
    parser.add_argument("--summary", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    panel = pd.read_csv(args.prices, parse_dates=["date"])
    summary = json.loads(args.summary.read_text(encoding="utf-8-sig"))
    if hashlib.sha256(args.prices.read_bytes()).hexdigest() != summary["current_input_sha256"]:
        raise ValueError("Scenario prices and daily backtest must use the same frozen input")
    scores = pd.read_csv(args.summary.with_name("metrics.csv"))
    validation_n = scores.loc[
        scores["window"].eq("validation_2023_2025") & scores["method"].eq("naive")
    ].set_index("symbol")["sessions"]
    targets = CALENDAR.valid_days("2027-01-01", "2027-12-31").tz_localize(None)
    targets = targets.to_series().groupby(targets.to_period("M")).last().tolist()
    rows, checks, companies = [], [], []
    for company in sorted(summary["companies"], key=lambda x: x["symbol"]):
        symbol = company["symbol"]
        final = company["final"]
        origin = pd.Timestamp(final["last_target"])
        prices = panel.loc[panel.stock_symbol.eq(symbol)].set_index("date").sort_index().adj_close
        if origin != prices.index[-1] or origin.year != 2026 or len(prices) != prices.index.nunique():
            raise ValueError(f"Unexpected data cutoff or duplicate session for {symbol}")
        if not np.isfinite(prices).all() or (prices <= 0).any():
            raise ValueError(f"Invalid prices for {symbol}")
        anchor = float(prices.loc[origin])
        months = []
        for day, (low, median, high) in zip(targets, scenarios(symbol, prices, origin, targets)):
            entry = {"month": day.strftime("%Y-%m"),"target_session": str(day.date()),
                     "low": round(low, 2), "median": round(median, 2), "high": round(high, 2)}
            months.append(entry)
            rows.append({"symbol": symbol, "origin": str(origin.date()), "anchor": round(anchor, 2), **entry})
        for year in (2023, 2024, 2025):
            old_start = prices.loc[:f"{year - 1}-12-08"].index[-1]
            old_end = prices.loc[:f"{year}-12-31"].index[-1]
            low, median, high = scenarios(symbol, prices, old_start, [old_end])[0]
            actual = float(prices.loc[old_end])
            checks.append({"symbol": symbol, "year": year, "origin": str(old_start.date()),
                           "target": str(old_end.date()),"in_band": bool(low <= actual <= high),
                           "median_ape_pct": round(abs(median / actual - 1) * 100, 3),
                           "flat_ape_pct": round(abs(prices.loc[old_start] / actual - 1) * 100, 3)})
        companies.append({"symbol": symbol, "last_session": str(origin.date()), "selected": company["selected_method"],
                          "validation_n": int(validation_n[symbol]), "test_n": int(final["sessions"]),
                          "mae": final["mae_usd"], "mape": final["mape_pct"], "hit_pct": final["within_1pct_rate_pct"],
                          "scenario": {"anchor": round(anchor, 2), "months": months}})
    dates = {c["last_session"] for c in companies}
    if len(dates) != 1 or len(companies) != 14:
        raise ValueError("Expected the same last completed session across the original 14 symbols")
    args.out.mkdir(parents=True, exist_ok=True)
    dashboard = {"as_of": dates.pop(), "scenario_paths": PATHS, "block_sessions": BLOCK, "companies": companies}
    (args.out/"dashboard.json").write_text(json.dumps(dashboard,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    pd.DataFrame(rows).to_csv(args.out/"forecast_2027.csv",index=False)
    pd.DataFrame(checks).to_csv(args.out/"scenario_backcheck.csv",index=False)


if __name__ == "__main__":
    main()
