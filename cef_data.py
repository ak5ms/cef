#!/usr/bin/env python3
"""Export CEF historical NAV/price data and search CEF universe strategy data."""

from __future__ import annotations

import argparse
import csv
import json
import sys
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

CEFCONNECT_URL = "https://www.cefconnect.com/api/v3/pricinghistory/{ticker}/{period}"
CEFCONNECT_DAILY_PRICING_URL = (
    "https://www.cefconnect.com/api/v3/DailyPricing"
    "?props=Ticker,Name,DistributionRateNAV,LastUpdated,Discount,DistributionRatePrice,"
    "ReturnOnNAV,CategoryId,CategoryName,IsManagedDistribution,Price,PriceChange,NAV,NAVPublished,Cusip/"
)
ROBINHOOD_HISTORICALS_URL = (
    "https://api.robinhood.com/marketdata/historicals/{ticker}/"
    "?interval=day&span={span}&bounds=regular"
)


@dataclass
class CEFPoint:
    date: str  # YYYY-MM-DD
    nav: float
    market_price: float
    discount_pct: float


def _get_json(url: str) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json, text/plain, */*",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def _to_iso_date(any_date: str) -> str:
    if "T" in any_date:
        return datetime.fromisoformat(any_date.replace("Z", "+00:00")).date().isoformat()
    return datetime.strptime(any_date, "%m/%d/%Y").date().isoformat()


def fetch_cefconnect_history(ticker: str, period: str = "1Y") -> list[CEFPoint]:
    payload = _get_json(CEFCONNECT_URL.format(ticker=ticker.upper(), period=period))
    rows = payload["Data"]["PriceHistory"]
    return [
        CEFPoint(
            date=_to_iso_date(r["DataDate"]),
            nav=float(r["NAVData"]),
            market_price=float(r["Data"]),
            discount_pct=float(r["DiscountData"]),
        )
        for r in rows
    ]


def fetch_cefconnect_universe() -> list[dict[str, Any]]:
    payload = _get_json(CEFCONNECT_DAILY_PRICING_URL)
    if not isinstance(payload, list):
        raise ValueError("Unexpected CEFConnect DailyPricing response; expected list")
    return payload


def search_universe(
    strategy: str | None = None,
    tickers: list[str] | None = None,
    exact_strategy: bool = False,
) -> list[dict[str, Any]]:
    rows = fetch_cefconnect_universe()
    if strategy:
        strategy_query = strategy.strip().lower()
        if exact_strategy:
            rows = [r for r in rows if str(r.get("CategoryName", "")).lower() == strategy_query]
        else:
            rows = [r for r in rows if strategy_query in str(r.get("CategoryName", "")).lower()]

    if tickers:
        wanted = {t.upper() for t in tickers}
        rows = [r for r in rows if str(r.get("Ticker", "")).upper() in wanted]

    return sorted(rows, key=lambda r: str(r.get("Ticker", "")))


def fetch_robinhood_daily_history(ticker: str, span: str = "year") -> dict[str, dict[str, Any]]:
    payload = _get_json(ROBINHOOD_HISTORICALS_URL.format(ticker=ticker.upper(), span=span))
    out: dict[str, dict[str, Any]] = {}
    for bar in payload.get("historicals", []):
        out[_to_iso_date(bar["begins_at"])] = {
            "rh_open": float(bar["open_price"]),
            "rh_high": float(bar["high_price"]),
            "rh_low": float(bar["low_price"]),
            "rh_close": float(bar["close_price"]),
            "rh_volume": int(bar["volume"]),
        }
    return out


def merge_daily_data(ticker: str, period: str = "1Y", span: str = "year") -> list[dict[str, Any]]:
    cef_points = fetch_cefconnect_history(ticker, period=period)
    rh_by_date = fetch_robinhood_daily_history(ticker, span=span)
    rows: list[dict[str, Any]] = []
    for p in cef_points:
        rh = rh_by_date.get(p.date, {})
        rows.append(
            {
                "ticker": ticker.upper(),
                "date": p.date,
                "nav": p.nav,
                "cef_market_price": p.market_price,
                "cef_discount_pct": p.discount_pct,
                # NOTE: Daily historical bid/ask is unavailable from free public endpoints used here.
                # These fields are left empty unless filled by an IBKR pipeline.
                "bid": "",
                "ask": "",
                "volume": rh.get("rh_volume", ""),
                "rh_open": rh.get("rh_open", ""),
                "rh_high": rh.get("rh_high", ""),
                "rh_low": rh.get("rh_low", ""),
                "rh_close": rh.get("rh_close", ""),
                "borrow_fee_rate": "",
                "borrow_source": "",
            }
        )
    return rows


def write_csv(rows: list[dict[str, Any]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    with output_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Export merged historical CEF data to CSV and search CEF universe")
    parser.add_argument("tickers", nargs="*", help="Examples: PHYS PSLV")
    parser.add_argument("--period", default="1Y", help="CEFConnect period: 5D, 1M, YTD, 1Y, 3Y, 5Y, All")
    parser.add_argument("--span", default="year", help="Robinhood span: week, year, 5year")
    parser.add_argument(
        "--output-dir",
        default="github_data",
        help="Directory where CSVs are written (default: ./github_data)",
    )
    parser.add_argument(
        "--universe-strategy",
        help="Search universe by strategy text (example: 'Commodities' or 'Equity-Commodities')",
    )
    parser.add_argument(
        "--universe-strategy-exact",
        action="store_true",
        help="Require exact strategy match for --universe-strategy",
    )
    parser.add_argument(
        "--universe-from-tickers",
        nargs="+",
        help="Return universe rows for specific tickers and their strategies",
    )
    parser.add_argument(
        "--universe-output-csv",
        help="Optional CSV output path for universe search results",
    )
    args = parser.parse_args()

    universe_mode = bool(args.universe_strategy or args.universe_from_tickers)
    if universe_mode:
        rows = search_universe(
            strategy=args.universe_strategy,
            tickers=args.universe_from_tickers,
            exact_strategy=args.universe_strategy_exact,
        )
        print(json.dumps(rows, indent=2))
        if args.universe_output_csv:
            write_csv(rows, Path(args.universe_output_csv))
        return

    if not args.tickers:
        parser.error("tickers are required unless using universe search flags")

    output_dir = Path(args.output_dir)
    manifest: list[dict[str, str]] = []
    for ticker in args.tickers:
        rows = merge_daily_data(ticker=ticker, period=args.period, span=args.span)
        out_file = output_dir / f"{ticker.upper()}_merged_history.csv"
        write_csv(rows, out_file)
        manifest.append({"ticker": ticker.upper(), "rows": str(len(rows)), "csv": str(out_file)})

    print(json.dumps(manifest, indent=2))
    print(
        "\nNote: historical bid/ask and borrow fee are blank by default. "
        "For those fields, use IBKR/TWS-based enrichment with authenticated market data.",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
