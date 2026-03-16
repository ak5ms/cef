import csv
import tempfile
import unittest
from pathlib import Path

from cef_data import (
    fetch_cefconnect_history,
    fetch_cefconnect_universe,
    fetch_robinhood_daily_history,
    merge_daily_data,
    search_universe,
    write_csv,
)


class LiveEndpointTests(unittest.TestCase):
    def test_cefconnect_history(self):
        rows = fetch_cefconnect_history("PHYS", period="1Y")
        self.assertGreater(len(rows), 1)
        self.assertGreater(rows[-1].nav, 0)

    def test_robinhood_history(self):
        rows = fetch_robinhood_daily_history("PSLV", span="year")
        self.assertGreater(len(rows), 1)
        sample = next(iter(rows.values()))
        self.assertGreater(sample["rh_close"], 0)

    def test_merge_and_csv_output(self):
        merged = merge_daily_data("PHYS", period="1Y", span="year")
        self.assertGreater(len(merged), 1)

        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "PHYS_merged_history.csv"
            write_csv(merged, out)
            self.assertTrue(out.exists())
            with out.open("r", encoding="utf-8") as f:
                data = list(csv.DictReader(f))
            self.assertEqual(len(data), len(merged))
            self.assertIn("date", data[0])
            self.assertIn("nav", data[0])
            self.assertIn("volume", data[0])

    def test_cefconnect_universe(self):
        rows = fetch_cefconnect_universe()
        self.assertGreater(len(rows), 100)
        self.assertIn("Ticker", rows[0])
        self.assertIn("CategoryName", rows[0])

    def test_strategy_and_ticker_search(self):
        commodity_rows = search_universe(strategy="Commodities")
        self.assertGreater(len(commodity_rows), 0)
        self.assertTrue(any("Commodities" in str(r.get("CategoryName", "")) for r in commodity_rows))

        ticker_rows = search_universe(tickers=["PHYS", "PSLV"])
        tickers = {r["Ticker"] for r in ticker_rows}
        self.assertTrue({"PHYS", "PSLV"}.issubset(tickers))


if __name__ == "__main__":
    unittest.main()
