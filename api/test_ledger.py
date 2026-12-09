"""Offline checks for market sessions, prospective records and published daily results."""
import hashlib
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

import ledger
from main import app
from market_calendar import calendar, issue_window, next_sessions

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from aapl_backtest import examples, forecasts


class LedgerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "ledger.sqlite3"
        self.conn = ledger.open_ledger(self.db)
        self.addCleanup(self.conn.close)
        days = calendar("NASDAQ").valid_days("2026-10-01", "2026-11-25").tz_localize(None)
        self.frame = pd.DataFrame({"adj_close": np.arange(len(days), dtype=float) + 90,
                                   "volume": np.arange(len(days)) + 600}, index=days)
        self.series = {"AAPL": self.frame}
        self.artifact = {"train_targets_through": "2025-12-31", "models": {"AAPL": {"method": "naive"}}}
        self.audit = {"as_of_utc": "2026-11-25T21:30:00Z", "retrieved_at_utc": "2026-11-25T21:30:10Z",
                      "csv_sha256": "fake-test-input", "tickers": {"AAPL": {"last_observation": "2026-11-25"}}}

    def issue(self):
        with patch("ledger.now_utc", return_value=pd.Timestamp("2026-11-25T21:31Z")):
            return ledger.record(self.conn, self.audit, self.series, self.artifact)

    def test_exchange_holidays_and_short_close(self):
        self.assertEqual(next_sessions("IBM","2022-12-23",2).strftime("%Y-%m-%d").tolist(),
                         ["2022-12-27", "2022-12-28"])
        self.assertEqual(issue_window("AAPL","2026-11-27")[0], pd.Timestamp("2026-11-27T18:00Z"))
        with patch("main.fiyatlar",return_value=pd.DataFrame({"stock_symbol":["AAPL"]})), patch("main.arima_model") as arima:
            arima.return_value = (arima, pd.Timestamp("2022-12-23"))
            arima.get_forecast.return_value.predicted_mean = [10.]
            arima.get_forecast.return_value.conf_int.return_value = [[9.,11.]]
            client = TestClient(app)
            self.addCleanup(client.close)
            self.assertEqual(client.get("/forecast/AAPL?days=1").json()["tahminler"][0]["tarih"], "2022-12-27")

    def test_record_retry_conflict_and_readonly_endpoint(self):
        self.assertEqual(self.issue(), 1)
        self.assertEqual(self.issue(), 0)
        row = self.conn.execute("SELECT * FROM forecasts").fetchone()
        self.assertEqual(row["target"], "2026-11-27")
        with self.assertRaises(sqlite3.IntegrityError), self.conn:
            self.conn.execute("UPDATE forecasts SET prediction=0")
        self.audit["csv_sha256"] = "different-input"
        with self.assertRaises(ValueError):
            self.issue()
        with patch.dict("os.environ", {"FORECAST_LEDGER_DB": str(self.db)}):
            client = TestClient(app)
            self.addCleanup(client.close)
            response = client.get("/ledger?limit=2")
            self.assertEqual(response.status_code,200)
            self.assertIsNone(response.json()["records"][0]["actual"])

    def test_late_issue_rejected(self):
        with patch("ledger.now_utc",return_value=pd.Timestamp("2026-11-27T14:30Z")), self.assertRaises(ValueError):
            ledger.record(self.conn,self.audit,self.series,self.artifact)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM forecasts").fetchone()[0],0)

    def test_settlement_after_close_is_rebased_and_immutable(self):
        self.issue()
        new = self.frame.copy()
        new["adj_close"] = new.adj_close * .5
        new.loc[pd.Timestamp("2026-11-27")] = [new.adj_close.iloc[-1] * 1.007, 1020]
        audit = {**self.audit,"as_of_utc":"2026-11-27T17:59Z","csv_sha256":"settlement-hash"}
        with patch("ledger.now_utc",return_value=pd.Timestamp("2026-11-27T17:59Z")), self.assertRaises(ValueError):
            ledger.settle(self.conn,audit,{"AAPL":new})
        audit["as_of_utc"] = "2026-11-27T18:01Z"
        with patch("ledger.now_utc",return_value=pd.Timestamp("2026-11-27T18:02Z")):
            self.assertEqual(ledger.settle(self.conn,audit,{"AAPL":new}),1)
            self.assertEqual(ledger.settle(self.conn,audit,{"AAPL":new}),0)
        row = self.conn.execute("SELECT * FROM outcomes").fetchone()
        self.assertAlmostEqual(row["actual"], self.frame.adj_close.iloc[-1] * 1.007)
        self.assertEqual(row["hit_within_1pct"],1)
        with self.assertRaises(sqlite3.IntegrityError), self.conn:
            self.conn.execute("DELETE FROM outcomes")

    def test_tampered_snapshot_rejected(self):
        folder=self.db.parent
        (folder/"daily_panel.csv").write_bytes(b"tampered")
        (folder/"panel_audit.json").write_text(json.dumps(self.audit))
        with self.assertRaisesRegex(ValueError, "checksum"):
            ledger.snapshot(folder)


class ReproducibilityTests(unittest.TestCase):
    def test_committed_hashes_and_holdout_cutoff(self):
        summary=json.loads((ROOT/"analysis/panel/summary.json").read_bytes())
        model=json.loads(ledger.MODELS.read_bytes())
        hashes = (ROOT/"analysis/panel/summary.json").read_bytes().replace(b"\r\n", b"\n")
        self.assertEqual(hashlib.sha256(hashes).hexdigest(), model["selection_sha256"])
        old=(ROOT/"data/big_tech_stock_prices.csv").read_bytes().replace(b"\r\n",b"\n")
        self.assertEqual(hashlib.sha256(old).hexdigest(),summary["pilot_input_sha256"])
        audit=json.loads((ROOT/"analysis/panel/panel_audit.json").read_bytes())
        self.assertEqual(audit["csv_sha256"],model["training_snapshot_sha256"])
        self.assertEqual(audit["csv_sha256"],summary["current_input_sha256"])
        self.assertEqual(model["train_targets_through"],"2025-12-31")
        self.assertEqual({c["symbol"]: c["selected_method"] for c in summary["companies"]},
                         {symbol: reg["method"] for symbol, reg in model["models"].items()})

    def test_future_perturbation_cannot_affect_first_predictions(self):
        days = pd.bdate_range("2024-01-01",periods=95)
        def run(change):
            rng=np.random.default_rng(2457)
            price=np.exp(4 + np.cumsum(rng.normal(0,.012,len(days))))
            price[80:] *= change
            frame=pd.DataFrame({"adj_close":price, "volume":rng.integers(1000,1200,len(days))},index=days)
            out=forecasts(frame,examples(frame),str(days[70].date()),str(days[-1].date()),
                          ["naive","ridge","arima"],{})
            return out.loc[out.target_date<=days[80],["naive","ridge","arima"]]
        np.testing.assert_allclose(run(1),run(1.25),atol=1e-8)


if __name__ == "__main__":
    unittest.main()
