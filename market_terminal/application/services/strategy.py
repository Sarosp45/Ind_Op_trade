"""Strategy-builder primitives."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from market_terminal.application.services.indicators import IndicatorSnapshot
from market_terminal.core.exceptions import DomainValidationError


class ComparisonOperator(StrEnum):
    GREATER_THAN = ">"
    GREATER_THAN_OR_EQUAL = ">="
    LESS_THAN = "<"
    LESS_THAN_OR_EQUAL = "<="


@dataclass(frozen=True, slots=True)
class StrategyCondition:
    """One indicator condition, such as RSI > 55."""

    field: str
    operator: ComparisonOperator
    value: Decimal

    def evaluate(self, indicators: IndicatorSnapshot) -> bool:
        actual = getattr(indicators, self.field, None)
        if not isinstance(actual, Decimal):
            raise DomainValidationError(
                "Strategy condition field is not available as a Decimal indicator.",
                details={"field": self.field},
            )
        if self.operator is ComparisonOperator.GREATER_THAN:
            return actual > self.value
        if self.operator is ComparisonOperator.GREATER_THAN_OR_EQUAL:
            return actual >= self.value
        if self.operator is ComparisonOperator.LESS_THAN:
            return actual < self.value
        return actual <= self.value


@dataclass(frozen=True, slots=True)
class StrategyDefinition:
    """Composable strategy definition used by backtesting and alerts."""

    name: str
    entry_conditions: tuple[StrategyCondition, ...]
    exit_conditions: tuple[StrategyCondition, ...]

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise DomainValidationError("Strategy name cannot be empty.")
        if not self.entry_conditions:
            raise DomainValidationError("Strategy requires at least one entry condition.")

    def should_enter(self, indicators: IndicatorSnapshot) -> bool:
        return all(condition.evaluate(indicators) for condition in self.entry_conditions)

    def should_exit(self, indicators: IndicatorSnapshot) -> bool:
        return bool(self.exit_conditions) and any(
            condition.evaluate(indicators) for condition in self.exit_conditions
        )


def default_momentum_strategy() -> StrategyDefinition:
    """Return a conservative default momentum strategy for backtesting."""

    return StrategyDefinition(
        name="EMA RSI Momentum",
        entry_conditions=(
            StrategyCondition("rsi", ComparisonOperator.GREATER_THAN_OR_EQUAL, Decimal("55")),
            StrategyCondition("macd", ComparisonOperator.GREATER_THAN, Decimal("0")),
        ),
        exit_conditions=(
            StrategyCondition("rsi", ComparisonOperator.LESS_THAN_OR_EQUAL, Decimal("48")),
        ),
    )

