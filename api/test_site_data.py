"""Guard the published 14-company scenario inputs and site references."""
import csv
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SYMBOLS = {
    "AAPL", "ADBE", "AMZN", "CRM", "CSCO", "GOOGL", "IBM", "INTC",
    "META", "MSFT", "NFLX", "NVDA", "ORCL", "TSLA",
}
TARGETS = {"2027-03-08", "2027-12-08", "2030-12-31"}


class PublishedScenarioTests(unittest.TestCase):
    def test_three_horizons_cover_all_companies(self):
        path = ROOT / "analysis/panel/scenarios_to_2030.csv"
        with path.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 42)
        self.assertEqual({row["symbol"] for row in rows}, SYMBOLS)
        self.assertTrue(all(row["origin"] == "2026-12-08" for row in rows))
        for symbol in SYMBOLS:
            group = [row for row in rows if row["symbol"] == symbol]
            self.assertEqual({row["target"] for row in group}, TARGETS, symbol)
            anchors = {float(row["anchor"]) for row in group}
            self.assertEqual(len(anchors), 1, symbol)
            for row in group:
                low, median, high = (float(row[key]) for key in ("low", "median", "high"))
                self.assertGreater(low, 0)
                self.assertLessEqual(low, median)
                self.assertLessEqual(median, high)

    def test_site_shows_three_horizons_and_long_horizon_limit(self):
        page = (ROOT / "panel-14.html").read_text(encoding="utf-8")
        self.assertIn("analysis/panel/scenarios_to_2030.csv", page)
        self.assertIn('id="horizons"', page)
        self.assertIn("2030 aralığı · P10–P90", page)
        self.assertIn("Yatırım tavsiyesi değildir.", page)
        self.assertIn("%104,48", page)
        homepage = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn("3 ay, 1 yıl ve 2030 senaryoları", homepage)
        self.assertIn("5,0982 $", homepage)
        self.assertIn("5,0654 $", homepage)

    def test_long_horizon_backtest_is_transparent(self):
        summary = json.loads((ROOT / "analysis/panel/four_year_summary.json").read_text(encoding="utf-8"))
        overall = summary["overall"]
        self.assertEqual(overall["cases"], 70)
        self.assertEqual(overall["inside_band"], 44)
        self.assertAlmostEqual(overall["median_mape_pct"], 104.4767, places=3)
        self.assertAlmostEqual(overall["flat_mape_pct"], 48.4514, places=3)


if __name__ == "__main__":
    unittest.main()
