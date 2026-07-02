# Module 1: Foundation

## Delivered

- Python package skeleton with clean architecture boundaries.
- Typed configuration loader with environment overrides.
- Structured logging setup.
- Shared exception hierarchy.
- Domain models for indices, exchanges, instruments, option contracts, option-chain snapshots,
  recommendations, and risk sizing.
- Tests for configuration, recommendation validation, and position sizing.

## Dashboard Symbols

The default dashboard is configured for:

- NIFTY
- SENSEX
- BANKNIFTY
- BANKEX

FINNIFTY, MIDCPNIFTY, and stock options remain supported by the domain layer and can be added to
dashboards through configuration when the corresponding data-source module is active.

## Risk Rules Implemented

The foundation computes deterministic position size from:

- Account capital.
- Maximum risk per trade percentage.
- Entry price.
- Stop-loss price.
- Lot size.
- Maximum lots per trade.

This module does not place orders. Execution belongs to the future paper-trading and broker adapter
modules.

