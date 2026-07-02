from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from market_terminal.application.services.alerts import AlertService
from market_terminal.application.services.backtesting import BacktestEngine
from market_terminal.application.services.indicators import Candle, TechnicalIndicatorEngine
from market_terminal.application.services.paper_trading import PaperOrderStatus, PaperTradingEngine
from market_terminal.application.services.strategy import default_momentum_strategy
from market_terminal.domain.enums import TradeAction


def test_technical_indicator_engine_returns_complete_snapshot() -> None:
    indicators = TechnicalIndicatorEngine().analyze(_candles())

    assert indicators.ema_fast > 0
    assert indicators.vwap > 0
    assert indicators.atr > 0
    assert indicators.volume_profile
    assert indicators.trend in {"BULLISH", "BEARISH", "SIDEWAYS"}


def test_backtest_engine_runs_default_strategy() -> None:
    report = BacktestEngine().run(
        candles=_candles(),
        strategy=default_momentum_strategy(),
        initial_capital=Decimal("100000"),
        quantity=10,
    )

    assert report.initial_capital == Decimal("100000")
    assert report.total_trades >= 0
    assert report.win_rate >= 0


def test_paper_trading_engine_places_and_closes_order() -> None:
    engine = PaperTradingEngine(capital=Decimal("100000"))
    order = engine.place_order(
        symbol="NIFTY",
        action=TradeAction.BUY_CE,
        contract="NIFTY-20260707-24000-CE",
        quantity=65,
        entry_price=Decimal("100"),
        stop_loss=Decimal("90"),
        targets=(Decimal("120"), Decimal("140")),
    )

    assert order.status is PaperOrderStatus.OPEN
    closed = engine.close_order(order.order_id, exit_price=Decimal("125"))
    assert closed.status is PaperOrderStatus.CLOSED
    assert closed.realized_pnl == Decimal("1625")
    assert engine.snapshot().realized_pnl == Decimal("1625")


def test_alert_service_has_no_alert_for_no_bundles() -> None:
    assert AlertService().evaluate(()) == ()


def _candles() -> tuple[Candle, ...]:
    start = datetime(2026, 7, 1, 9, 15, tzinfo=UTC)
    candles: list[Candle] = []
    price = Decimal("100")
    for index in range(70):
        price += Decimal("0.35")
        high = price + Decimal("1.2")
        low = price - Decimal("1.0")
        candles.append(
            Candle(
                timestamp=start + timedelta(minutes=5 * index),
                open=price - Decimal("0.4"),
                high=high,
                low=low,
                close=price,
                volume=1000 + index * 10,
            )
        )
    return tuple(candles)

