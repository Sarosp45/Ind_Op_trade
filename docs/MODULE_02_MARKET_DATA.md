# Module 2: Market Data

## Delivered

- Async market-data port for option-chain providers.
- NSE live adapter for index and stock option chains.
- BSE live adapter for SENSEX and BANKEX option chains.
- Exchange router that sends NSE symbols to NSE and BSE symbols to BSE.
- Dashboard fetch service that isolates per-symbol failures.
- Normalization for exchange number, date, timestamp, bid, ask, OI, volume, and IV fields.
- CLI smoke command for live option-chain checks.
- Unit tests using deterministic mocked NSE/BSE payloads.

## Dashboard Coverage

The configured dashboard symbols are:

- NIFTY through NSE.
- BANKNIFTY through NSE.
- SENSEX through BSE.
- BANKEX through BSE.

FINNIFTY and MIDCPNIFTY are configured for NSE support but are not part of the first dashboard set.
Stock option symbols route through NSE by default.

## Live Endpoints

NSE:

- Bootstrap page: `/option-chain`
- Contract info: `/api/option-chain-contract-info`
- Option chain: `/api/option-chain-v3`

BSE:

- Expiry/strike metadata: `/ddlExpiry_New/w`
- Option chain: `/DerivOptionChain_IV/w`
- Scrip codes used by the dashboard:
  - SENSEX: `1`
  - BANKEX: `12`

These endpoints are treated as exchange website APIs. They can be rate-limited, temporarily changed,
or blocked by exchange-side controls. The adapters isolate parsing and retries so later modules do not
depend on raw exchange payload shapes.

## Commands

Install or refresh the package in the Python 3.12 virtual environment:

```bash
cd /home/saravana/msc/market
source .venv/bin/activate
pip install -e .
```

Show configuration:

```bash
market-terminal show-config
```

Fetch a live NSE option-chain summary:

```bash
market-terminal show-option-chain NIFTY --rows 2
```

Fetch a live BSE option-chain summary:

```bash
market-terminal show-option-chain SENSEX --rows 2
```

Run tests:

```bash
pytest
```

## Validation

Validated in Python 3.12.13:

- `python -m compileall -q market_terminal tests`
- `pytest`
- `market-terminal show-option-chain NIFTY --rows 1`
- `market-terminal show-option-chain SENSEX --rows 2`

The live smoke tests are operational checks. They may fail outside market availability or during
exchange-side throttling even when the code is correct.

## Boundary

This module only ingests and normalizes market data. It does not compute Greeks, OI analytics,
technical indicators, recommendations, backtests, alerts, or order placement.

