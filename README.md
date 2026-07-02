# AI Indian Options Trading Terminal

Production-grade Python architecture for an AI-powered Indian options trading terminal.
The terminal is designed to analyze index and stock options, explain its reasoning, and produce
probability-based recommendations without claiming certainty or guaranteed profit.

## Current Modules

Modules completed:

- Module 1: project foundation, clean architecture layout, configuration, structured logging,
  domain contracts, recommendation validation, and risk sizing.
- Module 2: market-data contracts plus live NSE/BSE option-chain ingestion adapters.
- Modules 3-9: options analytics, Greeks, technical indicators, explainable recommendations,
  backtesting, paper trading, risk, alerts, persistence, FastAPI web dashboard, and PySide6 shell.

## Target Dashboard

The first recommendation dashboard is scoped to:

- NIFTY
- SENSEX
- BANKNIFTY
- BANKEX

The architecture also supports FINNIFTY, MIDCPNIFTY, and stock options for later modules.

## Architecture

```text
market_terminal/
  core/                 Configuration, logging, shared exceptions
  domain/               Pure trading domain models and validation
  application/          Use cases, service orchestration, ports
  infrastructure/       NSE/BSE adapters, SQLite repositories, ML adapters
  presentation/         FastAPI routes, PySide6 UI, dashboard components
tests/
  unit/
  integration/
docs/
  ARCHITECTURE.md
  MODULE_01_FOUNDATION.md
  MODULE_02_MARKET_DATA.md
  MODULE_03_TO_09_COMPLETE_TERMINAL.md
config/
  default.toml
```

## Quickstart

Python 3.12 is required for the production environment.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev,ui,indicators,ml]"
pytest
```

To inspect the resolved runtime configuration:

```bash
market-terminal show-config
```

To run live option-chain smoke checks:

```bash
market-terminal show-option-chain NIFTY --rows 2
market-terminal show-option-chain SENSEX --rows 2
```

To generate live recommendations:

```bash
market-terminal dashboard-recommendations --capital 1000000
```

To start the web dashboard:

```bash
market-terminal serve --host 127.0.0.1 --port 8000
```

Then open `http://127.0.0.1:8000`.

## Safety Boundary

This project generates probabilistic analytics for decision support. It is not investment advice,
does not guarantee returns, and must be used with risk limits, paper trading validation, and
operator review before any live execution workflow.
