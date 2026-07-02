"""Risk profile and position-sizing calculations."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_FLOOR, Decimal

from market_terminal.core.exceptions import DomainValidationError
from market_terminal.domain.enums import TradeAction
from market_terminal.domain.value_objects import positive_decimal


@dataclass(frozen=True, slots=True)
class RiskProfile:
    """Operator risk limits used before a recommendation is tradable."""

    capital: Decimal
    max_risk_per_trade_pct: Decimal
    max_daily_loss_pct: Decimal
    max_open_positions: int
    max_lots_per_trade: int

    def __post_init__(self) -> None:
        capital = positive_decimal(self.capital, "capital")
        risk_pct = positive_decimal(self.max_risk_per_trade_pct, "max_risk_per_trade_pct")
        daily_loss_pct = positive_decimal(self.max_daily_loss_pct, "max_daily_loss_pct")
        if risk_pct > 100 or daily_loss_pct > 100:
            raise DomainValidationError("Risk percentages cannot exceed 100.")
        if self.max_open_positions <= 0:
            raise DomainValidationError("Max open positions must be greater than zero.")
        if self.max_lots_per_trade <= 0:
            raise DomainValidationError("Max lots per trade must be greater than zero.")
        object.__setattr__(self, "capital", capital)
        object.__setattr__(self, "max_risk_per_trade_pct", risk_pct)
        object.__setattr__(self, "max_daily_loss_pct", daily_loss_pct)

    @property
    def max_risk_per_trade_amount(self) -> Decimal:
        return self.capital * self.max_risk_per_trade_pct / Decimal("100")

    @property
    def max_daily_loss_amount(self) -> Decimal:
        return self.capital * self.max_daily_loss_pct / Decimal("100")


@dataclass(frozen=True, slots=True)
class RiskDecision:
    """Result of applying position-sizing rules to a candidate trade."""

    approved: bool
    lots: int
    quantity: int
    capital_at_risk: Decimal
    reason: str
    per_unit_risk: Decimal = Decimal("0")
    risk_per_lot: Decimal = Decimal("0")
    max_risk_allowed: Decimal = Decimal("0")


def calculate_position_size(
    *,
    profile: RiskProfile,
    action: TradeAction,
    entry_price: Decimal,
    stop_loss: Decimal,
    lot_size: int,
) -> RiskDecision:
    """Return the allowed lot size for an option trade under the risk profile."""

    if action is TradeAction.NO_TRADE:
        return RiskDecision(
            approved=False,
            lots=0,
            quantity=0,
            capital_at_risk=Decimal("0"),
            reason="No position is allowed for NO TRADE.",
            max_risk_allowed=profile.max_risk_per_trade_amount,
        )
    if lot_size <= 0:
        raise DomainValidationError("Lot size must be greater than zero.")

    entry = positive_decimal(entry_price, "entry_price")
    stop = positive_decimal(stop_loss, "stop_loss")
    per_unit_risk = abs(entry - stop)
    if per_unit_risk <= 0:
        raise DomainValidationError("Entry and stop-loss cannot be equal.")

    risk_per_lot = per_unit_risk * Decimal(lot_size)
    raw_lots = (profile.max_risk_per_trade_amount / risk_per_lot).to_integral_value(
        rounding=ROUND_FLOOR
    )
    allowed_lots = min(int(raw_lots), profile.max_lots_per_trade)

    if allowed_lots <= 0:
        return RiskDecision(
            approved=False,
            lots=0,
            quantity=0,
            capital_at_risk=Decimal("0"),
            reason="Trade risk exceeds configured maximum risk per trade.",
            per_unit_risk=per_unit_risk,
            risk_per_lot=risk_per_lot,
            max_risk_allowed=profile.max_risk_per_trade_amount,
        )

    capital_at_risk = risk_per_lot * Decimal(allowed_lots)
    return RiskDecision(
        approved=True,
        lots=allowed_lots,
        quantity=allowed_lots * lot_size,
        capital_at_risk=capital_at_risk,
        reason="Position size is within configured risk limits.",
        per_unit_risk=per_unit_risk,
        risk_per_lot=risk_per_lot,
        max_risk_allowed=profile.max_risk_per_trade_amount,
    )
