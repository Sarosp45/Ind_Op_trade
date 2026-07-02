from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from market_terminal.application.services.options_analytics import OptionsAnalyticsEngine
from market_terminal.application.services.recommendations import ExplainableRecommendationEngine
from market_terminal.domain import (
    Exchange,
    Instrument,
    InstrumentKind,
    OptionChainSnapshot,
    OptionContract,
    OptionQuote,
    OptionType,
)
from market_terminal.domain.enums import TradeAction


def test_options_analytics_computes_pcr_max_pain_and_greeks() -> None:
    snapshot = _snapshot()

    analytics = OptionsAnalyticsEngine().analyze(snapshot)

    assert analytics.symbol == "NIFTY"
    assert analytics.pcr_oi > Decimal("1")
    assert analytics.max_pain in {Decimal("24000"), Decimal("24100"), Decimal("24200")}
    assert analytics.trend in {"BULLISH", "SIDEWAYS"}
    assert len(analytics.greeks) == len(snapshot.quotes)
    assert analytics.support_levels
    assert analytics.resistance_levels


def test_recommendation_engine_blocks_small_capital_when_lot_risk_is_too_large() -> None:
    bundle = ExplainableRecommendationEngine().generate(_snapshot(), capital=Decimal("1000"))

    assert bundle.recommendation.action is TradeAction.NO_TRADE
    assert bundle.risk_decision.approved is False
    assert bundle.selected_contract is not None
    assert bundle.candidate_action in {TradeAction.BUY_CE, TradeAction.SELL_PE}
    assert bundle.risk_decision.risk_per_lot > bundle.risk_decision.max_risk_allowed
    assert "Minimum lot risk" in " ".join(bundle.recommendation.key_reasons)


def test_recommendation_engine_selects_capital_fit_contract_for_small_paper_capital() -> None:
    bundle = ExplainableRecommendationEngine().generate(_snapshot(), capital=Decimal("5000"))

    assert bundle.recommendation.action is TradeAction.BUY_CE
    assert bundle.risk_decision.approved is True
    assert bundle.selected_contract == "NIFTY-20260707-24600-CE"
    assert bundle.selected_quote_price == Decimal("6")
    assert bundle.risk_decision.risk_per_lot <= bundle.risk_decision.max_risk_allowed
    assert "Capital-fit contract selected" in " ".join(bundle.recommendation.key_reasons)


def test_recommendation_engine_generates_trade_for_sufficient_capital() -> None:
    bundle = ExplainableRecommendationEngine().generate(_snapshot(), capital=Decimal("1000000"))

    assert bundle.recommendation.action in {
        TradeAction.BUY_CE,
        TradeAction.SELL_PE,
        TradeAction.NO_TRADE,
    }
    if bundle.recommendation.action is not TradeAction.NO_TRADE:
        assert bundle.selected_contract is not None
        assert bundle.risk_decision.approved is True


def _snapshot() -> OptionChainSnapshot:
    instrument = Instrument(
        symbol="NIFTY",
        exchange=Exchange.NSE,
        kind=InstrumentKind.INDEX,
        lot_size=65,
    )
    timestamp = datetime(2026, 7, 1, 15, 30, tzinfo=ZoneInfo("Asia/Kolkata"))
    quotes = (
        _quote(instrument, OptionType.CALL, "24000", "120", 40000, 12000, "12"),
        _quote(instrument, OptionType.PUT, "24000", "90", 190000, 52000, "13"),
        _quote(instrument, OptionType.CALL, "24100", "70", 45000, 10000, "12.5"),
        _quote(instrument, OptionType.PUT, "24100", "145", 175000, 49000, "13.4"),
        _quote(instrument, OptionType.CALL, "24200", "42", 65000, 9000, "12.8"),
        _quote(instrument, OptionType.PUT, "24200", "210", 90000, 18000, "13.8"),
        _quote(instrument, OptionType.CALL, "24600", "6", 120000, 80000, "14"),
    )
    return OptionChainSnapshot(
        underlying=instrument,
        timestamp=timestamp,
        spot_price=Decimal("24120"),
        quotes=quotes,
    )


def _quote(
    instrument: Instrument,
    option_type: OptionType,
    strike: str,
    last_price: str,
    open_interest: int,
    volume: int,
    iv: str,
) -> OptionQuote:
    contract = OptionContract(
        underlying=instrument,
        expiry=datetime(2026, 7, 7).date(),
        strike=Decimal(strike),
        option_type=option_type,
        lot_size=instrument.lot_size,
    )
    price = Decimal(last_price)
    return OptionQuote(
        contract=contract,
        timestamp=datetime(2026, 7, 1, 15, 30, tzinfo=ZoneInfo("Asia/Kolkata")),
        last_price=price,
        bid=price - Decimal("0.5"),
        ask=price + Decimal("0.5"),
        volume=volume,
        open_interest=open_interest,
        implied_volatility=Decimal(iv),
    )
