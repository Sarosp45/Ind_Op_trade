# Architecture

## Product Boundary

The terminal analyzes Indian options markets and presents explainable, probability-based trade
recommendations. It must always expose uncertainty, risk, invalidation conditions, and the reasons
behind every recommendation.

The primary dashboard covers NIFTY, SENSEX, BANKNIFTY, and BANKEX. The data-source layer is designed
for both NSE and BSE so SENSEX and BANKEX can be handled without forcing them through NSE-specific
contracts.

## Clean Architecture Layers

### Domain

Pure Python models with no infrastructure dependency. This layer defines instruments, option
contracts, market snapshots, recommendations, and risk decisions.

### Application

Use cases and service orchestration. Later modules will add market analysis, strategy evaluation,
recommendation generation, backtesting, paper trading, and alert workflows here.

### Infrastructure

Adapters for live market data, persistence, machine learning models, broker or paper-trading
execution, and external economic datasets.

### Presentation

User-facing surfaces:

- FastAPI service endpoints for web/mobile integrations.
- PySide6 desktop shell for trader workstations.
- Dashboard components for the recommendation board, explainable AI panel, charts, and alerts.

## Module Roadmap

1. Foundation, domain contracts, config, logging, and tests. Completed.
2. Market data contracts and option-chain ingestion adapters. Completed.
3. Options analytics: OI, PCR, max pain, IV rank, IV percentile, and Greeks. Completed.
4. Technical-analysis engine: EMA, VWAP, RSI, MACD, ADX, SuperTrend, ATR, Bollinger Bands, and volume profile. Completed.
5. Smart-money, FII/DII, support/resistance, trend, and multi-timeframe analysis. Completed.
6. Explainable AI recommendation engine. Completed.
7. Dashboard UI for NIFTY, SENSEX, BANKNIFTY, and BANKEX. Completed.
8. Strategy builder, backtesting, paper trading, portfolio risk, and alerts. Completed.
9. Packaging, deployment, observability, and operator documentation. Completed.

Each module must be functional, tested, and documented before the next one begins.

## Market Data Flow

```text
CLI/UI/API
  -> DashboardMarketDataService
  -> OptionChainRouter
  -> NSEOptionChainClient or BSEOptionChainClient
  -> AsyncJsonClient
  -> Exchange website JSON endpoint
  -> OptionChainSnapshot
```

The rest of the application consumes `OptionChainSnapshot` and `OptionChainMetadata`, never raw NSE or
BSE JSON. This keeps future analytics and UI work stable even if exchange payload details change.

## Recommendation Flow

```text
LiveOptionChainProvider
  -> RecommendationDashboardService
  -> OptionsAnalyticsEngine
  -> ExplainableRecommendationEngine
  -> RiskProfile and position sizing
  -> RecommendationBundle
  -> API, web dashboard, desktop shell, audit repository, alerts
```

The recommendation engine uses deterministic, inspectable scoring rather than opaque certainty claims.
If the capital is too small for the lot-size risk, the engine returns `NO TRADE`.

## Recommendation Contract

Every trade recommendation carries:

- Action: BUY CE, BUY PE, SELL CE, SELL PE, or NO TRADE.
- Confidence percentage.
- Bullish and bearish scores.
- Entry price.
- Stop loss.
- Multiple targets.
- Risk-reward ratio.
- Holding period.
- Probability of success.
- Key reasons.
- Trade invalidation conditions.

NO TRADE recommendations use the same explanation contract but intentionally omit trade levels.
