"""Recommendation contract used by AI, UI, alerts, and audit logs."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from market_terminal.core.exceptions import DomainValidationError
from market_terminal.domain.enums import TradeAction, TradePremiumSide
from market_terminal.domain.value_objects import Percentage, SignalScore, positive_decimal


@dataclass(frozen=True, slots=True)
class Recommendation:
    """Transparent, probability-based options recommendation."""

    action: TradeAction
    confidence: Percentage
    bullish_score: SignalScore
    bearish_score: SignalScore
    entry_price: Decimal | None
    stop_loss: Decimal | None
    targets: tuple[Decimal, ...]
    risk_reward_ratio: Decimal | None
    holding_period: str
    probability_of_success: Percentage
    key_reasons: tuple[str, ...]
    invalidation_conditions: tuple[str, ...]
    generated_at: datetime = field(default_factory=lambda: datetime.now(tz=UTC))

    def __post_init__(self) -> None:
        if not self.holding_period.strip():
            raise DomainValidationError("Holding period cannot be empty.")
        if not self.key_reasons:
            raise DomainValidationError("At least one key reason is required.")
        if not self.invalidation_conditions:
            raise DomainValidationError("At least one invalidation condition is required.")

        cleaned_reasons = _clean_text_tuple(self.key_reasons, "key_reasons")
        cleaned_invalidations = _clean_text_tuple(
            self.invalidation_conditions, "invalidation_conditions"
        )
        object.__setattr__(self, "key_reasons", cleaned_reasons)
        object.__setattr__(self, "invalidation_conditions", cleaned_invalidations)

        if self.action is TradeAction.NO_TRADE:
            if self.entry_price is not None or self.stop_loss is not None or self.targets:
                raise DomainValidationError("NO TRADE recommendations cannot carry trade levels.")
            if self.risk_reward_ratio is not None:
                raise DomainValidationError("NO TRADE recommendations cannot carry risk-reward.")
            return

        if self.entry_price is None or self.stop_loss is None:
            raise DomainValidationError("Trade recommendations require entry and stop-loss prices.")
        if not self.targets:
            raise DomainValidationError("Trade recommendations require at least one target.")

        entry_price = positive_decimal(self.entry_price, "entry_price")
        stop_loss = positive_decimal(self.stop_loss, "stop_loss")
        targets = tuple(positive_decimal(target, "target") for target in self.targets)
        _validate_price_levels(self.action, entry_price, stop_loss, targets)

        risk_reward_ratio = positive_decimal(self.risk_reward_ratio, "risk_reward_ratio")
        object.__setattr__(self, "entry_price", entry_price)
        object.__setattr__(self, "stop_loss", stop_loss)
        object.__setattr__(self, "targets", targets)
        object.__setattr__(self, "risk_reward_ratio", risk_reward_ratio)

    @classmethod
    def create_trade(
        cls,
        *,
        action: TradeAction,
        confidence: Percentage,
        bullish_score: SignalScore,
        bearish_score: SignalScore,
        entry_price: Decimal,
        stop_loss: Decimal,
        targets: tuple[Decimal, ...],
        holding_period: str,
        probability_of_success: Percentage,
        key_reasons: tuple[str, ...],
        invalidation_conditions: tuple[str, ...],
    ) -> Recommendation:
        if action is TradeAction.NO_TRADE:
            raise DomainValidationError("Use create_no_trade for NO TRADE recommendations.")
        risk_reward_ratio = calculate_risk_reward_ratio(action, entry_price, stop_loss, targets)
        return cls(
            action=action,
            confidence=confidence,
            bullish_score=bullish_score,
            bearish_score=bearish_score,
            entry_price=entry_price,
            stop_loss=stop_loss,
            targets=targets,
            risk_reward_ratio=risk_reward_ratio,
            holding_period=holding_period,
            probability_of_success=probability_of_success,
            key_reasons=key_reasons,
            invalidation_conditions=invalidation_conditions,
        )

    @classmethod
    def create_no_trade(
        cls,
        *,
        confidence: Percentage,
        bullish_score: SignalScore,
        bearish_score: SignalScore,
        holding_period: str,
        probability_of_success: Percentage,
        key_reasons: tuple[str, ...],
        invalidation_conditions: tuple[str, ...],
    ) -> Recommendation:
        return cls(
            action=TradeAction.NO_TRADE,
            confidence=confidence,
            bullish_score=bullish_score,
            bearish_score=bearish_score,
            entry_price=None,
            stop_loss=None,
            targets=(),
            risk_reward_ratio=None,
            holding_period=holding_period,
            probability_of_success=probability_of_success,
            key_reasons=key_reasons,
            invalidation_conditions=invalidation_conditions,
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "action": self.action.value,
            "confidence_pct": str(self.confidence.value),
            "bullish_score": str(self.bullish_score.value),
            "bearish_score": str(self.bearish_score.value),
            "entry_price": str(self.entry_price) if self.entry_price is not None else None,
            "stop_loss": str(self.stop_loss) if self.stop_loss is not None else None,
            "targets": [str(target) for target in self.targets],
            "risk_reward_ratio": (
                str(self.risk_reward_ratio) if self.risk_reward_ratio is not None else None
            ),
            "holding_period": self.holding_period,
            "probability_of_success_pct": str(self.probability_of_success.value),
            "key_reasons": list(self.key_reasons),
            "trade_invalidation_conditions": list(self.invalidation_conditions),
            "underlying_bias": self.action.underlying_bias,
            "generated_at": self.generated_at.isoformat(),
        }


def calculate_risk_reward_ratio(
    action: TradeAction,
    entry_price: Decimal,
    stop_loss: Decimal,
    targets: tuple[Decimal, ...],
) -> Decimal:
    """Calculate reward-to-risk against the farthest target."""

    if action is TradeAction.NO_TRADE:
        raise DomainValidationError("NO TRADE has no risk-reward ratio.")
    if not targets:
        raise DomainValidationError("At least one target is required.")

    entry = positive_decimal(entry_price, "entry_price")
    stop = positive_decimal(stop_loss, "stop_loss")
    parsed_targets = tuple(positive_decimal(target, "target") for target in targets)
    _validate_price_levels(action, entry, stop, parsed_targets)

    if action.premium_side is TradePremiumSide.LONG_PREMIUM:
        risk = entry - stop
        reward = max(parsed_targets) - entry
    else:
        risk = stop - entry
        reward = entry - min(parsed_targets)

    if risk <= 0 or reward <= 0:
        raise DomainValidationError("Risk and reward must be positive.")
    return (reward / risk).quantize(Decimal("0.01"))


def _validate_price_levels(
    action: TradeAction,
    entry_price: Decimal,
    stop_loss: Decimal,
    targets: tuple[Decimal, ...],
) -> None:
    if action.premium_side is TradePremiumSide.LONG_PREMIUM:
        if stop_loss >= entry_price:
            raise DomainValidationError("Long-premium trades require stop loss below entry.")
        if any(target <= entry_price for target in targets):
            raise DomainValidationError("Long-premium targets must be above entry.")
    elif action.premium_side is TradePremiumSide.SHORT_PREMIUM:
        if stop_loss <= entry_price:
            raise DomainValidationError("Short-premium trades require stop loss above entry.")
        if any(target >= entry_price for target in targets):
            raise DomainValidationError("Short-premium targets must be below entry.")
    else:
        raise DomainValidationError("Price levels are not valid for NO TRADE.")


def _clean_text_tuple(values: tuple[str, ...], field_name: str) -> tuple[str, ...]:
    cleaned = tuple(value.strip() for value in values if value.strip())
    if not cleaned:
        raise DomainValidationError("Text list cannot be empty.", details={"field": field_name})
    return cleaned

