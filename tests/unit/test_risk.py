from __future__ import annotations

from decimal import Decimal

from market_terminal.domain.enums import TradeAction
from market_terminal.domain.risk import RiskProfile, calculate_position_size


def test_position_size_is_capped_by_configured_max_lots() -> None:
    profile = RiskProfile(
        capital=Decimal("1000000"),
        max_risk_per_trade_pct=Decimal("1"),
        max_daily_loss_pct=Decimal("3"),
        max_open_positions=4,
        max_lots_per_trade=3,
    )

    decision = calculate_position_size(
        profile=profile,
        action=TradeAction.BUY_PE,
        entry_price=Decimal("120"),
        stop_loss=Decimal("100"),
        lot_size=50,
    )

    assert decision.approved is True
    assert decision.lots == 3
    assert decision.quantity == 150
    assert decision.capital_at_risk == Decimal("3000")


def test_position_size_rejects_trade_when_one_lot_exceeds_risk() -> None:
    profile = RiskProfile(
        capital=Decimal("100000"),
        max_risk_per_trade_pct=Decimal("1"),
        max_daily_loss_pct=Decimal("3"),
        max_open_positions=4,
        max_lots_per_trade=10,
    )

    decision = calculate_position_size(
        profile=profile,
        action=TradeAction.SELL_PE,
        entry_price=Decimal("50"),
        stop_loss=Decimal("90"),
        lot_size=50,
    )

    assert decision.approved is False
    assert decision.lots == 0
    assert decision.capital_at_risk == Decimal("0")

