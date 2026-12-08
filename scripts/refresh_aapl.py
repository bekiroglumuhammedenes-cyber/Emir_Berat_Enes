"""Build and audit an immutable AAPL end-of-day snapshot for the project."""
import argparse
import hashlib
import io
import json
import os
import tempfile
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd
import pandas_market_calendars as mcal
import requests

START = "2010-01-04"
CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/AAPL"
LEGACY_URL = (
    "https://raw.githubusercontent.com/bekiroglumuhammedenes-cyber/Emir_Berat_Enes/"
    "d1d6e34bcbb863e03e1f88e2104527d67ae609c2/data/big_tech_stock_prices.csv"
)
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json, */*"}
COLUMNS = ["stock_symbol", "date", "open", "high", "low", "close", "adj_close", "volume"]


def download(as_of):
    """Read Yahoo daily OHLCV and the separate adjusted close series."""
    params = {
        "period1": int(pd.Timestamp(START, tz="America/New_York").timestamp()),
        "period2": int(as_of.timestamp()), "interval": "1d",
        "includeAdjustedClose": "true", "events": "div,split",
    }
    response = requests.get(CHART_URL, params=params, headers=HEADERS, timeout=45)
    response.raise_for_status()
    payload = response.json()["chart"]
    if payload["error"] or not payload["result"]:
        raise ValueError(f"Provider error: {payload['error']}")
    chart = payload["result"][0]
    meta = chart["meta"]
    if (meta["symbol"], meta["currency"], meta["exchangeTimezoneName"]) != (
        "AAPL", "USD", "America/New_York"
    ):
        raise ValueError("Unexpected ticker, currency or timezone")
    dates = pd.to_datetime(chart["timestamp"], unit="s", utc=True).tz_convert(
        "America/New_York"
    ).normalize().tz_localize(None)
    frame = pd.DataFrame(chart["indicators"]["quote"][0], index=dates)
    frame["adj_close"] = chart["indicators"]["adjclose"][0]["adjclose"]
    frame.index.name = "date"
    return frame, response.url


def validate(frame, as_of):
    """Require exactly one valid observation for every completed Nasdaq session."""
    schedule = mcal.get_calendar("NASDAQ").schedule(
        start_date=START, end_date=as_of.tz_convert("America/New_York").date()
    )
    sessions = schedule.index[schedule["market_close"] <= as_of]
    partial_dates = schedule.index[schedule["market_close"] > as_of]
    dropped = frame.index.intersection(partial_dates).strftime("%Y-%m-%d").tolist()
    frame = frame.loc[~frame.index.isin(partial_dates)].sort_index().copy()
    missing = sessions.difference(frame.index)
    extra = frame.index.difference(sessions)
    if len(missing) or len(extra) or frame.index.has_duplicates:
        raise ValueError(f"Calendar mismatch: missing={missing.tolist()}, extra={extra.tolist()}, "
                         f"duplicates={int(frame.index.duplicated().sum())}")
    prices = frame[["open", "high", "low", "close", "adj_close"]]
    volume = frame["volume"]
    if not np.isfinite(frame.to_numpy()).all() or (prices <= 0).any().any():
        raise ValueError("Null, nonfinite or nonpositive price")
    if (volume <= 0).any() or (volume != np.floor(volume)).any():
        raise ValueError("Invalid daily volume")
    if ((frame["low"] > frame[["open", "close"]].min(axis=1)) |
            (frame["high"] < frame[["open", "close"]].max(axis=1))).any():
        raise ValueError("Inconsistent daily OHLC bounds")
    frame["volume"] = volume.astype("int64")
    frame["stock_symbol"] = "AAPL"
    return frame, schedule.loc[sessions[-1], "market_close"], dropped


def overlap_audit(frame, legacy_file):
    """Compare price levels and within-month daily returns on common dates."""
    if legacy_file:
        data = Path(legacy_file).read_bytes()
    else:
        response = requests.get(LEGACY_URL, timeout=45)
        response.raise_for_status()
        data = response.content
    old = pd.read_csv(io.BytesIO(data), parse_dates=["date"]).query("stock_symbol == 'AAPL'")
    old = old.set_index("date").sort_index().loc["2022-12"]
    if old.empty or old.index.has_duplicates:
        raise ValueError("Legacy overlap has missing or duplicate AAPL observations")
    current = frame.loc["2022-12"]
    common = old.index.intersection(current.index)
    if not old.index.difference(current.index).empty or len(common) < 2:
        raise ValueError("Incomplete December 2022 overlap")
    raw_difference = current.loc[common, "close"] - old.loc[common, "close"]
    adj_ratio = current.loc[common, "adj_close"] / old.loc[common, "adj_close"]
    ret_difference = (current.loc[common, "adj_close"].pct_change()
                      - old.loc[common, "adj_close"].pct_change()).dropna()
    return {
        "legacy_reference": LEGACY_URL if not legacy_file else str(legacy_file),
        "legacy_sha256": hashlib.sha256(data).hexdigest(),
        "first": str(common.min().date()), "last": str(common.max().date()),
        "common_sessions": len(common), "return_pairs": len(ret_difference),
        "new_only_dates": current.index.difference(old.index).strftime("%Y-%m-%d").tolist(),
        "max_abs_close_difference_usd": float(raw_difference.abs().max()),
        "median_adjusted_price_ratio_new_over_old": float(adj_ratio.median()),
        "max_abs_adjusted_return_difference_bp": float(ret_difference.abs().max() * 10000),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("aapl-snapshots"))
    parser.add_argument("--legacy-csv", type=Path, help="Optional local copy of the legacy project CSV")
    args = parser.parse_args()
    as_of = pd.Timestamp.now(tz="UTC")
    raw, url = download(as_of)
    frame, closing_time, dropped = validate(raw, as_of)
    overlap = overlap_audit(frame, args.legacy_csv)
    data = frame.reset_index()[COLUMNS].to_csv(index=False, lineterminator="\n",
                                                float_format="%.8f").encode("utf-8")
    checksum = hashlib.sha256(data).hexdigest()
    audit = {
        "as_of_utc": as_of.isoformat(), "as_of_istanbul": as_of.tz_convert("Europe/Istanbul").isoformat(),
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "provider": "Yahoo Finance chart API", "source_url": url,
        "symbol": "AAPL", "currency": "USD", "bar": "regular session 1d",
        "first_session": str(frame.index.min().date()), "last_completed_session": str(frame.index.max().date()),
        "last_session_close_utc": closing_time.isoformat(), "last_raw_close_usd": float(frame["close"].iloc[-1]),
        "rows": len(frame), "rows_2026": int((frame.index.year == 2026).sum()),
        "columns": COLUMNS, "calendar": "NASDAQ", "calendar_version": version("pandas_market_calendars"),
        "missing_sessions": 0, "unexpected_sessions": 0, "duplicate_dates": 0, "null_cells": 0,
        "unfinished_provider_dates_excluded": dropped, "december_2022": overlap,
        "csv_sha256": checksum,
    }
    args.output.mkdir(parents=True, exist_ok=True)
    stamp = as_of.strftime("%Y%m%dT%H%M%S%fZ")
    target = args.output / stamp
    with tempfile.TemporaryDirectory(dir=args.output) as tmp:
        staged = Path(tmp) / "snapshot"
        staged.mkdir()
        (staged / "aapl_daily.csv").write_bytes(data)
        (staged / "aapl_data_audit.json").write_text(
            json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        os.rename(staged, target)
    print(target.resolve())
    print(json.dumps(audit, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

