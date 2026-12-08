"""AAPL uçları için pilot eşitliği, veri doğrulama ve sağlayıcı sözleşmesi."""
import json
import os
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import pandas as pd
from fastapi.testclient import TestClient

from main import app

ROOT = Path(__file__).resolve().parents[1]


class AppleTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_pilot_card(self):
        df = pd.read_csv(ROOT / "data/big_tech_stock_prices.csv")
        history = df[(df.stock_symbol == "AAPL") & (df.date <= "2022-12-23")].sort_values("date").tail(21)
        card = json.loads((ROOT / "analysis/aapl/pilot/card_2022-12-23.json").read_text())
        response = self.client.post("/predict/aapl/next-session", json={
            "duzeltilmis_kapanis": history.adj_close.tolist(), "hacim": history.volume.tolist(),
        })
        self.assertEqual(response.status_code, 200)
        self.assertAlmostEqual(response.json()["ridge_tahmin"], card["ridge"], places=6)

    def test_bad_price_and_short_sequence(self):
        for prices in [[1] * 20, [0] * 21]:
            response = self.client.post("/predict/aapl/next-session", json={
                "duzeltilmis_kapanis": prices, "hacim": [1] * 21,
            })
            self.assertEqual(response.status_code, 422)

    def test_quote_without_credentials(self):
        with patch.dict(os.environ, {"ALPHAVANTAGE_API_KEY": ""}):
            self.assertEqual(self.client.get("/quote/AAPL").status_code, 503)

    def test_quote_provider_contract(self):
        provider = Mock()
        provider.json.return_value = {
            "Time Series (1min)": {"2026-12-07 15:59:00": {"4. close": "301"}},
            "Meta Data": {"6. Time Zone": "US/Eastern"},
        }
        with patch.dict(os.environ, {"ALPHAVANTAGE_API_KEY": "test", "ALPHAVANTAGE_ENTITLEMENT": "delayed"}), patch("main.requests.get", return_value=provider):
            response = self.client.get("/quote/AAPL")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["market_time"], "2026-12-07T15:59:00-05:00")
            self.assertEqual(response.json()["entitlement"], "delayed")
            provider.json.return_value = {"Information": "limit"}
            self.assertEqual(self.client.get("/quote/AAPL").status_code, 503)


if __name__ == "__main__":
    unittest.main()
