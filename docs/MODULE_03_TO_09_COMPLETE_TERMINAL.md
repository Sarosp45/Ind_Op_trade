# Modules 3-9: Complete Terminal

## Delivered

### Module 3: Options Analytics

- Open-interest totals and strike aggregation.
- OI PCR and volume PCR.
- Max pain.
- Support and resistance from put/call OI concentration.
- Session IV rank and IV percentile.
- Black-Scholes Greeks: Delta, Gamma, Theta, Vega, Rho.
- Smart-money option-chain bias.

### Module 4: Technical Indicators

The indicator engine computes from OHLCV candles:

- EMA.
- VWAP.
- RSI.
- MACD.
- ADX.
- SuperTrend.
- ATR.
- Bollinger Bands.
- Volume profile.

### Module 5: Market Context

- FII/DII flow model and institutional-bias analyzer.
- Support/resistance and trend detection from option-chain structure.
- Multi-module hooks for candle-based multi-timeframe analysis.

### Module 6: Explainable AI Recommendation Engine

The engine generates:

- BUY CE.
- BUY PE.
- SELL CE.
- SELL PE.
- NO TRADE.

Every recommendation includes confidence, bullish/bearish score, entry, stop loss, targets,
risk-reward ratio, holding period, probability of success, key reasons, and invalidation conditions.

The engine does not claim certainty or guaranteed profit. It can reject trades even when the signal is
directional if account risk is too small for the minimum lot size.

### Module 7: Dashboard UI

- FastAPI web app.
- Modern responsive dark dashboard.
- One dashboard for NIFTY, SENSEX, BANKNIFTY, and BANKEX.
- Live refresh through `/api/dashboard`.
- PySide6 desktop shell reusing the same services.

### Module 8: Strategy, Backtesting, Paper Trading, Risk, Alerts

- Strategy-builder primitives.
- Candle-based backtesting.
- Paper order placement and closing.
- Portfolio risk summary.
- Alert rules for high-confidence recommendations.

### Module 9: Persistence and Operations

- SQLite schema via SQLAlchemy.
- Recommendation audit repository.
- Paper-order repository.
- CLI commands for live option-chain checks, recommendation snapshots, web serving, and desktop shell.

## Start Web App

```bash
cd /home/saravana/msc/market
source .venv/bin/activate
market-terminal serve --host 127.0.0.1 --port 8000
```

Open:

```text
http://127.0.0.1:8000
```

## Useful Commands

Live dashboard recommendations for the four dashboard symbols:

```bash
market-terminal dashboard-recommendations --capital 1000000
```

Small-capital risk check:

```bash
market-terminal dashboard-recommendations --capital 1000 --symbols NIFTY
```

Live chain sample:

```bash
market-terminal show-option-chain NIFTY --rows 2
market-terminal show-option-chain SENSEX --rows 2
```

Desktop shell:

```bash
market-terminal desktop
```

## Validation

Validated with:

- `pytest`
- `ruff check market_terminal tests`
- `mypy market_terminal`
- `python -m compileall -q market_terminal tests`
- Live CLI recommendation checks for NIFTY and SENSEX.

## Trading Safety

This is a decision-support terminal. It does not guarantee profit. Live broker execution is not
enabled. Use paper trading and strict risk limits before any manual broker action.

