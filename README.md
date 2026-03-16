## CEF historical data exporter

Exports historical CEF data to CSV files in your repo (default folder: `github_data/`).

### Sources
- **CEFConnect**: NAV, market price, discount (`/api/v3/pricinghistory/{ticker}/{period}`)
- **Robinhood**: daily OHLC + volume
- **IBKR enrichment**: historical `BID_ASK` and `FEE_RATE` bars via `ib_insync` + TWS/IB Gateway

## IBKR setup (requested)

Install Python package + download IB Gateway installer:

```bash
bash scripts/setup_ibkr.sh
```

This script:
1. Installs `ib_insync`
2. Downloads Interactive Brokers Gateway installer from:
   `https://download2.interactivebrokers.com/installers/ibgateway/latest-standalone/ibgateway-latest-standalone-linux-x64.sh`
3. Saves it to `tools/ibgateway-latest-standalone-linux-x64.sh`

> Security: do **not** store your IB username/password in code. Log in to TWS/Gateway interactively.

## 1) Export merged historical CSVs

```bash
python cef_data.py PHYS PSLV --period 1Y --span year --output-dir github_data
```

Creates:
- `github_data/PHYS_merged_history.csv`
- `github_data/PSLV_merged_history.csv`

## 2) Enrich with IBKR historical bid/ask + borrow fee

After launching and logging into TWS/IB Gateway (paper account usually on `127.0.0.1:7497`):

```bash
python ibkr_enrich.py github_data/PHYS_merged_history.csv github_data/PHYS_merged_history_ibkr.csv --host 127.0.0.1 --port 7497 --client-id 37
```

If supported for your account/instrument, `borrow_fee_rate` is populated from `whatToShow=FEE_RATE`.

## 3) Search the CEF universe by strategy / ticker list

Find all funds in a strategy (substring match):

```bash
python cef_data.py --universe-strategy Commodities
```

Strategy for a list of tickers (and optional CSV output):

```bash
python cef_data.py --universe-from-tickers PHYS PSLV --universe-output-csv github_data/universe_phys_pslv.csv
```

Exact strategy match example:

```bash
python cef_data.py --universe-strategy "Equity-Commodities" --universe-strategy-exact
```

### Tests (live endpoint checks)

```bash
python -m unittest discover -s tests -v
```
