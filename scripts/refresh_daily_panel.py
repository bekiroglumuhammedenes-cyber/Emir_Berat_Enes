"""Download the project's 14-symbol US daily panel and verify complete sessions."""
import argparse
import hashlib
import io
import json
import os
import tempfile
from concurrent.futures import ThreadPoolExecutor
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd
import pandas_market_calendars as mcal
import requests

START = pd.Timestamp("2010-01-04")
SYMBOLS = "AAPL ADBE AMZN CRM CSCO GOOGL IBM INTC META MSFT NFLX NVDA ORCL TSLA".split()
NEW_LISTINGS = {"TSLA": pd.Timestamp("2010-06-29"), "META": pd.Timestamp("2012-05-18")}
EXCHANGES = {"NMS": "NASDAQ", "NYQ": "NYSE"}
COLUMNS = ["stock_symbol", "date", "open", "high", "low", "close", "adj_close", "volume"]
LEGACY_URL = (
    "https://raw.githubusercontent.com/bekiroglumuhammedenes-cyber/Emir_Berat_Enes/"
    "d1d6e34bcbb863e03e1f88e2104527d67ae609c2/data/big_tech_stock_prices.csv"
)
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json, */*"}


def fetch_symbol(symbol, as_of):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
    params = {"interval": "1d", "period1": int(START.tz_localize("America/New_York").timestamp()),
              "period2": int(as_of.timestamp()), "includeAdjustedClose": "true", "events": "div,split"}
    response = requests.get(url, params=params, headers=HEADERS, timeout=45)
    response.raise_for_status()
    payload = response.json()["chart"]
    if payload["error"] or not payload["result"]:
        raise ValueError(f"{symbol} provider error: {payload['error']}")
    chart = payload["result"][0]
    meta = chart["meta"]
    if (meta["symbol"], meta["currency"], meta["exchangeTimezoneName"]) != (
        symbol, "USD", "America/New_York"
    ):
        raise ValueError(f"{symbol}: unexpected instrument metadata")
    dates = pd.to_datetime(chart["timestamp"], unit="s", utc=True).tz_convert(
        "America/New_York"
    ).normalize().tz_localize(None)
    frame = pd.DataFrame(chart["indicators"]["quote"][0], index=dates)
    frame["adj_close"] = chart["indicators"]["adjclose"][0]["adjclose"]
    frame.index.name = "date"
    return frame, meta, response.url


def validate_symbol(frame, symbol, schedule, as_of):
    """Reject gaps after listing, bad fields and invalid OHLC envelopes."""
    listing = NEW_LISTINGS.get(symbol, START)
    expected = schedule.loc[schedule["market_close"] <= as_of].loc[listing:]
    partial = schedule.index[schedule["market_close"] > as_of]
    excluded = frame.index.intersection(partial).strftime("%Y-%m-%d").tolist()
    frame = frame.loc[~frame.index.isin(partial)].sort_index().copy()
    missing = expected.index.difference(frame.index)
    extra = frame.index.difference(expected.index)
    if len(missing) or len(extra) or frame.index.has_duplicates:
        raise ValueError(f"{symbol}: missing={missing.tolist()}, unexpected={extra.tolist()}, "
                         f"duplicate={frame.index.duplicated().sum()}")
    prices = frame[["open", "high", "low", "close", "adj_close"]]
    volume = frame["volume"]
    if not np.isfinite(frame.to_numpy()).all() or (prices <= 0).any().any():
        raise ValueError(f"{symbol}: invalid price or missing values")
    if (volume <= 0).any() or (volume != np.floor(volume)).any():
        raise ValueError(f"{symbol}: invalid volume")
    if ((frame["low"] > frame[["open", "close"]].min(axis=1)) |
            (frame["high"] < frame[["open", "close"]].max(axis=1))).any():
        raise ValueError(f"{symbol}: invalid daily OHLC range")
    frame["volume"] = volume.astype("int64")
    frame["stock_symbol"] = symbol
    return frame, excluded


def overlap(frame, old):
    current = frame.loc["2022-12"]
    previous = old.loc["2022-12"]
    shared = current.index.intersection(previous.index)
    if len(shared) < 2 or previous.index.has_duplicates or len(previous.index.difference(shared)):
        raise ValueError("Invalid December 2022 reference")
    current, previous = current.loc[shared], previous.loc[shared]
    ret_diff = (current.adj_close.pct_change() - previous.adj_close.pct_change()).dropna()
    return {
        "common_sessions": len(shared), "return_pairs": len(ret_diff),
        "first": str(shared.min().date()), "last": str(shared.max().date()),
        "median_close_ratio_new_over_old": float((current.close / previous.close).median()),
        "median_adj_close_ratio_new_over_old": float((current.adj_close / previous.adj_close).median()),
        "max_abs_adj_return_difference_bp": float(ret_diff.abs().max() * 10000),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("panel-snapshots"))
    parser.add_argument("--legacy-csv", type=Path)
    args = parser.parse_args()
    as_of = pd.Timestamp.now(tz="UTC")
    end_date = as_of.tz_convert("America/New_York").date()
    schedules = {calendar: mcal.get_calendar(calendar).schedule(START, end_date)
                 for calendar in EXCHANGES.values()}
    if args.legacy_csv:
        legacy_bytes = args.legacy_csv.read_bytes()
    else:
        response = requests.get(LEGACY_URL, headers=HEADERS, timeout=45)
        response.raise_for_status()
        legacy_bytes = response.content
    legacy = pd.read_csv(io.BytesIO(legacy_bytes), parse_dates=["date"]).set_index("date")
    if set(legacy.stock_symbol.unique()) != set(SYMBOLS):
        raise ValueError("Legacy ticker list changed")
    frames, audits = [], {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        responses = {ticker: pool.submit(fetch_symbol, ticker, as_of) for ticker in SYMBOLS}
        for ticker, future in responses.items():
            raw, meta, url = future.result()
            calendar = EXCHANGES[meta["exchangeName"]]
            first_trade = pd.to_datetime(meta["firstTradeDate"], unit="s", utc=True).tz_convert(
                "America/New_York"
            ).normalize().tz_localize(None)
            if max(START, first_trade) != NEW_LISTINGS.get(ticker, START):
                raise ValueError(f"{ticker}: provider first trade disagrees with expected start")
            frame, excluded = validate_symbol(raw, ticker, schedules[calendar], as_of)
            frames.append(frame.reset_index()[COLUMNS])
            audits[ticker] = {
                "source_url": url, "listing_exchange": meta["exchangeName"], "calendar": calendar,
                "first_observation": str(frame.index.min().date()), "last_observation": str(frame.index.max().date()),
                "last_session_closed_utc": schedules[calendar].at[frame.index.max(), "market_close"].isoformat(),
                "rows": len(frame), "rows_2026": int((frame.index.year == 2026).sum()),
                "prelisting_sessions_excluded": int((schedules[calendar].index < frame.index.min()).sum()),
                "missing_sessions": 0, "unexpected_sessions": 0, "duplicates": 0, "null_cells": 0,
                "unfinished_provider_dates_excluded": excluded,
                "legacy_overlap": overlap(frame, legacy.loc[legacy.stock_symbol == ticker].sort_index()),
            }
    panel = pd.concat(frames, ignore_index=True)
    data = panel.to_csv(index=False, lineterminator="\n", float_format="%.8f").encode("utf-8")
    audit = {
        "as_of_utc": as_of.isoformat(), "as_of_istanbul": as_of.tz_convert("Europe/Istanbul").isoformat(),
        "retrieved_at_utc": pd.Timestamp.now(tz="UTC").isoformat(), "calendar_version": version("pandas_market_calendars"),
        "provider": "Yahoo Finance chart, regular daily bars", "currency": "USD",
        "legacy_source": LEGACY_URL, "legacy_sha256": hashlib.sha256(legacy_bytes).hexdigest(),
        "columns": COLUMNS, "symbols": len(SYMBOLS), "rows": len(panel),
        "rows_2026": int((panel.date.dt.year == 2026).sum()),
        "csv_sha256": hashlib.sha256(data).hexdigest(), "tickers": audits,
    }
    args.output.mkdir(parents=True, exist_ok=True)
    target = args.output / as_of.strftime("%Y%m%dT%H%M%S%fZ")
    with tempfile.TemporaryDirectory(dir=args.output) as tmp:
        staged = Path(tmp) / "snapshot"
        staged.mkdir()
        (staged / "daily_panel.csv").write_bytes(data)
        (staged / "panel_audit.json").write_text(
            json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        os.rename(staged, target)
    print(f"{target.resolve()} | {len(panel):,} observations | {len(SYMBOLS)} symbols")


if __name__ == "__main__":
    main()
