"""Record prospective forecasts and append realized outcomes to a local SQLite ledger."""
import argparse
from contextlib import closing
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3

import numpy as np
import pandas as pd

from market_calendar import calendar, exchange, issue_window

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "analysis/panel/ledger_models.json"
SCHEMA = """
CREATE TABLE IF NOT EXISTS forecasts (
  id INTEGER PRIMARY KEY, symbol TEXT NOT NULL, origin TEXT NOT NULL, target TEXT NOT NULL,
  issued_utc TEXT NOT NULL, as_of_utc TEXT NOT NULL, retrieved_utc TEXT NOT NULL,
  snapshot_sha256 TEXT NOT NULL, model_sha256 TEXT NOT NULL, method TEXT NOT NULL,
  origin_adj REAL NOT NULL, prediction REAL NOT NULL, UNIQUE(symbol,target)
);
CREATE TABLE IF NOT EXISTS outcomes (
  forecast_id INTEGER PRIMARY KEY REFERENCES forecasts(id), settled_utc TEXT NOT NULL,
  snapshot_sha256 TEXT NOT NULL, actual REAL NOT NULL, absolute_error REAL NOT NULL,
  baseline_error REAL NOT NULL, hit_within_1pct INTEGER NOT NULL
);
"""
READ = """SELECT f.*, o.settled_utc,o.actual,o.absolute_error,o.baseline_error,o.hit_within_1pct
          FROM forecasts f LEFT JOIN outcomes o ON f.id=o.forecast_id"""


def default_db():
    return Path(os.getenv("FORECAST_LEDGER_DB", str(Path.home() / ".big-tech-analysis" / "forecasts.sqlite3")))


def now_utc():
    return pd.Timestamp.now(tz="UTC")


def model_version(models):
    return hashlib.sha256(json.dumps(models, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def snapshot(folder):
    audit = json.loads((folder / "panel_audit.json").read_text(encoding="utf-8"))
    raw = (folder / "daily_panel.csv").read_bytes()
    if hashlib.sha256(raw).hexdigest() != audit["csv_sha256"]:
        raise ValueError("Panel checksum does not match the audit")
    prices = pd.read_csv(io.BytesIO(raw), parse_dates=["date"])
    if prices.duplicated(["stock_symbol", "date"]).any():
        raise ValueError("Duplicate symbol/date in snapshot")
    cutoff, retrieved = (pd.Timestamp(audit[k]) for k in ["as_of_utc", "retrieved_at_utc"])
    if cutoff.tz is None or retrieved.tz is None or not cutoff <= retrieved <= now_utc():
        raise ValueError("Invalid snapshot timestamps")
    return audit, {s: g.set_index("date").sort_index() for s, g in prices.groupby("stock_symbol")}


def predict(h, model):
    price = h.adj_close
    volume = h.volume
    if (len(h) < 21 or not np.isfinite(h[["adj_close", "volume"]]).all().all()
            or min(price) <= 0 or min(volume) <= 0):
        raise ValueError("Invalid daily history")
    if model["method"] == "naive":
        return float(price.iloc[-1])
    if model["method"] != "ridge":
        raise ValueError("Unsupported model")
    x = np.array([*(price.iloc[-1] / price.iloc[-1-i] - 1 for i in [1, 5, 20]),
                  price.pct_change().tail(20).std(), volume.iloc[-1] / volume.tail(20).mean()])
    change = ((x - model["mean"]) / model["scale"]) @ model["coef"] + model["intercept"]
    value = float(price.iloc[-1] * (1 + change))
    if not np.isfinite(value) or value <= 0:
        raise ValueError("Invalid forecast")
    return value


def open_ledger(db):
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db, timeout=20)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(SCHEMA)
    for table in ("forecasts", "outcomes"):
        for op in ("UPDATE", "DELETE"):
            conn.execute(f"""CREATE TRIGGER IF NOT EXISTS immutable_{table}_{op} BEFORE {op} ON {table}
                BEGIN SELECT RAISE(ABORT,'Ledger entries are immutable'); END""")
    return conn


def record(conn, audit, series, artifact):
    if set(series) != set(artifact["models"]):
        raise ValueError("Snapshot/model symbol mismatch")
    version = model_version(artifact)
    rows, clocks = [], []
    for symbol, model in artifact["models"].items():
        h = series[symbol].tail(21)
        origin = h.index[-1].date().isoformat()
        if origin != audit["tickers"][symbol]["last_observation"] or origin <= artifact["train_targets_through"]:
            raise ValueError(f"Invalid cutoff for {symbol}")
        start, target, end = issue_window(symbol, origin)
        expected = calendar(exchange(symbol)).valid_days(h.index[0], h.index[-1]).tz_localize(None)
        if not h.index.equals(expected) or pd.Timestamp(audit["as_of_utc"]) < start:
            raise ValueError(f"Incomplete sessions for {symbol}")
        clocks.append((start, end))
        rows.append((symbol, origin, target, audit["as_of_utc"], audit["retrieved_at_utc"],
                     audit["csv_sha256"], version, model["method"], float(h.adj_close.iloc[-1]), predict(h, model)))
    conn.execute("BEGIN IMMEDIATE")
    with conn:
        issued = now_utc()
        if not all(start <= issued < end for start, end in clocks):
            raise ValueError("Issue after the origin close and before the target opens; no backfilling")
        inserted = 0
        for row in rows:
            existing = conn.execute("SELECT * FROM forecasts WHERE symbol=? AND target=?",
                                     (row[0], row[2])).fetchone()
            if existing:
                if (existing["snapshot_sha256"], existing["model_sha256"]) != row[5:7]:
                    raise ValueError("Conflicting forecast for this target")
                continue
            conn.execute("""INSERT INTO forecasts(symbol,origin,target,as_of_utc,retrieved_utc,snapshot_sha256,
                         model_sha256,method,origin_adj,prediction,issued_utc) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                         (*row, issued.isoformat()))
            inserted += 1
    return inserted


def settle(conn, audit, series):
    conn.execute("BEGIN IMMEDIATE")
    with conn:
        inserted = 0
        for r in conn.execute(READ + " WHERE o.forecast_id IS NULL").fetchall():
            frame = series[r["symbol"]].adj_close
            target = pd.Timestamp(r["target"])
            if target not in frame.index:
                continue
            close = calendar(exchange(r["symbol"])).schedule(target, target).iloc[0].market_close
            if pd.Timestamp(audit["as_of_utc"]) < close or now_utc() < close:
                raise ValueError("Cannot settle before the target session closes")
            # Rebase today's adjusted observations to the scale saved at issue time.
            actual = r["origin_adj"] * float(frame.loc[target] / frame.loc[r["origin"]])
            if not np.isfinite(actual) or actual <= 0:
                raise ValueError("Invalid realized adjusted close")
            error = abs(r["prediction"] - actual)
            conn.execute("INSERT INTO outcomes VALUES(?,?,?,?,?,?,?)",
                         (r["id"], now_utc().isoformat(), audit["csv_sha256"], actual, error,
                          abs(r["origin_adj"] - actual), int(error <= 0.01 * actual)))
            inserted += 1
    return inserted


def recent(limit=100):
    db = default_db()
    if not db.is_file():
        return []
    with closing(sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(row) for row in conn.execute(READ + " ORDER BY f.target DESC, f.symbol LIMIT ?", (limit,))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["record", "settle"])
    parser.add_argument("--snapshot", type=Path, required=True, help="refresh_daily_panel output directory")
    parser.add_argument("--db", type=Path, default=default_db())
    args = parser.parse_args()
    audit, series = snapshot(args.snapshot)
    with closing(open_ledger(args.db)) as conn:
        if args.action == "record":
            count = record(conn, audit, series, json.loads(MODELS.read_text()))
        else:
            count = settle(conn, audit, series)
    print(f"{args.action}: {count} new rows")


if __name__ == "__main__":
    main()
