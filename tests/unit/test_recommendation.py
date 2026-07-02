from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from market_terminal.core.exceptions import DomainValidationError
from market_terminal.domain.enums import Exchange, InstrumentKind, OptionType, TradeAction
from market_terminal.domain.market import Instrument, OptionContract
from market_terminal.domain.recommendation import Recommendation
from market_terminal.domain.value_objects import Percentage, SignalScore


def test_buy_recommendation_contains_required_contract_fields() -> None:
    recommendation = Recommendation.create_trade(
        action=TradeAction.BUY_CE,
        confidence=Percentage.from_value(72),
        bullish_score=SignalScore.from_value(66),
        bearish_score=SignalScore.from_value(-24),
        entry_price=Decimal("120"),
        stop_loss=Decimal("100"),
        targets=(Decimal("150"), Decimal("170")),
        holding_period="Intraday",
        probability_of_success=Percentage.from_value(61),
        key_reasons=("OI buildup supports bullish bias", "RSI confirms momentum"),
        invalidation_conditions=("Spot closes below VWAP",),
    )

    payload = recommendation.as_dict()

    assert payload["action"] == "BUY CE"
    assert payload["entry_price"] == "120"
    assert payload["risk_reward_ratio"] == "2.50"
    assert payload["underlying_bias"] == "BULLISH"
    assert payload["trade_invalidation_conditions"] == ["Spot closes below VWAP"]


def test_short_premium_recommendation_requires_lower_targets() -> None:
    with pytest.raises(DomainValidationError):
        Recommendation.create_trade(
            action=TradeAction.SELL_CE,
            confidence=Percentage.from_value(58),
            bullish_score=SignalScore.from_value(-12),
            bearish_score=SignalScore.from_value(44),
            entry_price=Decimal("90"),
            stop_loss=Decimal("110"),
            targets=(Decimal("95"),),
            holding_period="Intraday",
            probability_of_success=Percentage.from_value(56),
            key_reasons=("Call writing is not expanding enough",),
            invalidation_conditions=("Premium closes above stop",),
        )


def test_no_trade_recommendation_has_no_trade_levels() -> None:
    recommendation = Recommendation.create_no_trade(
        confidence=Percentage.from_value(64),
        bullish_score=SignalScore.from_value(8),
        bearish_score=SignalScore.from_value(4),
        holding_period="Wait for next 15-minute close",
        probability_of_success=Percentage.from_value(50),
        key_reasons=("Mixed OI and price signals",),
        invalidation_conditions=("Fresh breakout with volume expansion",),
    )

    payload = recommendation.as_dict()

    assert payload["action"] == "NO TRADE"
    assert payload["entry_price"] is None
    assert payload["targets"] == []
    assert payload["risk_reward_ratio"] is None


def test_option_contract_trading_symbol_does_not_use_scientific_notation() -> None:
    instrument = Instrument(
        symbol="NIFTY",
        exchange=Exchange.NSE,
        kind=InstrumentKind.INDEX,
        lot_size=65,
    )
    contract = OptionContract(
        underlying=instrument,
        expiry=date(2026, 7, 7),
        strike=Decimal("21350"),
        option_type=OptionType.CALL,
        lot_size=65,
    )

    assert contract.trading_symbol == "NIFTY-20260707-21350-CE"
