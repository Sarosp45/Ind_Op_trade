"""Backtesting engine for candle-based strategy validation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from market_terminal.application.services.indicators import Candle, TechnicalIndicatorEngine
from market_terminal.application.services.strategy import StrategyDefinition
from market_terminal.core.exceptions import DomainValidationError


@dataclass(frozen=True, slots=True)
class BacktestTrade:
    """Completed backtest trade."""

    entry_time: datetime
    exit_time: datetime
    entry_price: Decimal
    exit_price: Decimal
    quantity: int
    pnl: Decimal


@dataclass(frozen=True, slots=True)
class BacktestReport:
    """Aggregate backtest result."""

    strategy_name: str
    initial_capital: Decimal
    ending_capital: Decimal
    total_pnl: Decimal
    total_trades: int
    win_rate: Decimal
    max_drawdown: Decimal
    trades: tuple[BacktestTrade, ...]

    def as_dict(self) -> dict[str, object]:
        return {
            "strategy_name": self.strategy_name,
            "initial_capital": str(self.initial_capital),
            "ending_capital": str(self.ending_capital),
            "total_pnl": str(self.total_pnl),
            "total_trades": self.total_trades,
            "win_rate": str(self.win_rate),
            "max_drawdown": str(self.max_drawdown),
            "trades": [
                {
                    "entry_time": trade.entry_time.isoformat(),
                    "exit_time": trade.exit_time.isoformat(),
                    "entry_price": str(trade.entry_price),
                    "exit_price": str(trade.exit_price),
                    "quantity": trade.quantity,
                    "pnl": str(trade.pnl),
                }
                for trade in self.trades
            ],
        }


class BacktestEngine:
    """Run deterministic candle-based backtests with explicit position sizing."""

    def __init__(self, indicator_engine: TechnicalIndicatorEngine | None = None) -> None:
        self._indicator_engine = indicator_engine or TechnicalIndicatorEngine()

    def run(
        self,
        *,
        candles: tuple[Candle, ...],
        strategy: StrategyDefinition,
        initial_capital: Decimal,
        quantity: int,
    ) -> BacktestReport:
        if len(candles) < 40:
            raise DomainValidationError("At least 40 candles are required for backtesting.")
        if initial_capital <= 0:
            raise DomainValidationError("Initial capital must be positive.")
        if quantity <= 0:
            raise DomainValidationError("Backtest quantity must be positive.")

        capital = initial_capital
        peak = initial_capital
        max_drawdown = Decimal("0")
        open_entry: Candle | None = None
        trades: list[BacktestTrade] = []

        for index in range(30, len(candles)):
            window = candles[: index + 1]
            indicators = self._indicator_engine.analyze(window)
            current = candles[index]
            if open_entry is None and strategy.should_enter(indicators):
                open_entry = current
                continue
            if open_entry is not None and strategy.should_exit(indicators):
                pnl = (current.close - open_entry.close) * quantity
                capital += pnl
                trades.append(
                    BacktestTrade(
                        entry_time=open_entry.timestamp,
                        exit_time=current.timestamp,
                        entry_price=open_entry.close,
                        exit_price=current.close,
                        quantity=quantity,
                        pnl=pnl,
                    )
                )
                open_entry = None
            peak = max(peak, capital)
            drawdown = peak - capital
            max_drawdown = max(max_drawdown, drawdown)

        if open_entry is not None:
            final = candles[-1]
            pnl = (final.close - open_entry.close) * quantity
            capital += pnl
            trades.append(
                BacktestTrade(
                    entry_time=open_entry.timestamp,
                    exit_time=final.timestamp,
                    entry_price=open_entry.close,
                    exit_price=final.close,
                    quantity=quantity,
                    pnl=pnl,
                )
            )

        wins = sum(1 for trade in trades if trade.pnl > 0)
        win_rate = Decimal("0") if not trades else Decimal(wins) / Decimal(len(trades)) * 100
        return BacktestReport(
            strategy_name=strategy.name,
            initial_capital=initial_capital,
            ending_capital=capital,
            total_pnl=capital - initial_capital,
            total_trades=len(trades),
            win_rate=win_rate.quantize(Decimal("0.01")),
            max_drawdown=max_drawdown.quantize(Decimal("0.01")),
            trades=tuple(trades),
        )

