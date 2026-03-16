#!/usr/bin/env python3
"""Enrich merged CSV with IBKR historical bid/ask and borrow fee series.

Requires:
- ib_insync package
- running and authenticated TWS/IB Gateway session
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime
from pathlib import Path

from ib_insync import IB, Stock


def _parse_ib_date(value: object) -> str:
    return datetime.strptime(str(value), "%Y%m%d").date().isoformat()


def enrich_csv_with_ibkr(
    input_csv: Path,
    output_csv: Path,
    host: str = "127.0.0.1",
    port: int = 7497,
    client_id: int = 37,
    duration: str = "1 Y",
    bar_size: str = "1 day",
) -> None:
    ib = IB()
    ib.connect(host, port, clientId=client_id)

    with input_csv.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        ib.disconnect()
        return

    symbol = rows[0]["ticker"]
    contract = Stock(symbol, "SMART", "USD")
    ib.qualifyContracts(contract)

    bars = ib.reqHistoricalData(
        contract,
        endDateTime="",
        durationStr=duration,
        barSizeSetting=bar_size,
        whatToShow="BID_ASK",
        useRTH=True,
        formatDate=1,
    )
    bid_ask_by_date = {_parse_ib_date(b.date): (float(b.open), float(b.close)) for b in bars}

    fee_rate_by_date = {}
    try:
        fee_bars = ib.reqHistoricalData(
            contract,
            endDateTime="",
            durationStr=duration,
            barSizeSetting=bar_size,
            whatToShow="FEE_RATE",
            useRTH=True,
            formatDate=1,
        )
        fee_rate_by_date = {_parse_ib_date(b.date): float(b.close) for b in fee_bars}
    except Exception:
        fee_rate_by_date = {}

    for row in rows:
        dt = row["date"]
        if dt in bid_ask_by_date:
            bid_val, ask_val = bid_ask_by_date[dt]
            row["bid"] = bid_val
            row["ask"] = ask_val
        if dt in fee_rate_by_date:
            row["borrow_fee_rate"] = fee_rate_by_date[dt]
            row["borrow_source"] = "IBKR"

    with output_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    ib.disconnect()


def main() -> None:
    parser = argparse.ArgumentParser(description="Enrich merged CSV with IBKR historical bid/ask and borrow fee")
    parser.add_argument("input_csv")
    parser.add_argument("output_csv")
    parser.add_argument("--host", default="127.0.0.1", help="TWS/IB Gateway host")
    parser.add_argument("--port", type=int, default=7497, help="TWS/IB Gateway port (paper default 7497)")
    parser.add_argument("--client-id", type=int, default=37, help="IB API client id")
    parser.add_argument("--duration", default="1 Y", help="IB historical duration string")
    parser.add_argument("--bar-size", default="1 day", help="IB bar size setting")
    args = parser.parse_args()

    enrich_csv_with_ibkr(
        input_csv=Path(args.input_csv),
        output_csv=Path(args.output_csv),
        host=args.host,
        port=args.port,
        client_id=args.client_id,
        duration=args.duration,
        bar_size=args.bar_size,
    )


if __name__ == "__main__":
    main()
