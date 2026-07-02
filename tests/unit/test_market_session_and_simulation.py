from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from market_terminal.application.services.market_session import MarketPhase, MarketSessionClock
from market_terminal.application.services.options_analytics import OptionsAnalyticsEngine
from market_terminal.application.services.recommendations import RecommendationBundle
from market_terminal.application.services.simulation import (
    SimulationGameEngine,
    SimulationPositionStatus,
)
from market_terminal.domain import (
    Exchange,
    Instrument,
    InstrumentKind,
    OptionChainSnapshot,
    OptionContract,
    OptionQuote,
    OptionType,
    Recommendation,
    RiskDecision,
)
from market_terminal.domain.enums import TradeAction
from market_terminal.domain.value_objects import Percentage, SignalScore

INDIA_TZ = ZoneInfo("Asia/Kolkata")


def test_market_session_clock_reports_live_regular_session() -> None:
    snapshot = MarketSessionClock().snapshot(datetime(2026, 7, 2, 10, 0, tzinfo=INDIA_TZ))

    assert snapshot.phase is MarketPhase.OPEN
    assert snapshot.is_live is True
    assert snapshot.market_open.hour == 9
    assert snapshot.market_close.hour == 15


def test_market_session_clock_reports_post_market_after_close() -> None:
    snapshot = MarketSessionClock().snapshot(datetime(2026, 7, 2, 15, 45, tzinfo=INDIA_TZ))

    assert snapshot.phase is MarketPhase.POST_MARKET
    assert snapshot.is_live is False


def test_simulation_marks_targets_and_stop_loss_from_live_prices() -> None:
    clock = MarketSessionClock()
    session = clock.snapshot(datetime(2026, 7, 2, 10, 0, tzinfo=INDIA_TZ))
    engine = SimulationGameEngine(capital=Decimal("100000"))
    bundle = _bundle(
        entry=Decimal("100"),
        stop=Decimal("80"),
        targets=(Decimal("110"), Decimal("120")),
    )
    position = engine.open_from_recommendation(bundle, opened_at=session.now)

    target_snapshot = _snapshot(last_price=Decimal("115"))
    marked = engine.mark_to_market(snapshots=(target_snapshot,), session=session)

    assert marked.positions[0].position_id == position.position_id
    assert marked.positions[0].target_hits == 1
    assert marked.unrealized_pnl == Decimal("975")

    stop_snapshot = _snapshot(last_price=Decimal("75"))
    stopped = engine.mark_to_market(snapshots=(stop_snapshot,), session=session)

    assert stopped.positions[0].status is SimulationPositionStatus.CLOSED
    assert stopped.positions[0].exit_reason == "STOP_LOSS"


def test_simulation_close_all_moves_open_positions_to_history() -> None:
    session = MarketSessionClock().snapshot(datetime(2026, 7, 2, 10, 0, tzinfo=INDIA_TZ))
    engine = SimulationGameEngine(capital=Decimal("100000"))

    engine.open_from_recommendation(
        _bundle(
            entry=Decimal("100"),
            stop=Decimal("80"),
            targets=(Decimal("110"), Decimal("120")),
        ),
        opened_at=session.now,
    )
    engine.open_from_recommendation(
        _bundle(
            entry=Decimal("105"),
            stop=Decimal("85"),
            targets=(Decimal("115"), Decimal("125")),
        ),
        opened_at=session.now,
    )

    closed = engine.close_all_positions(closed_at=session.now)
    snapshot = engine.snapshot(session=session)

    assert len(closed) == 2
    assert snapshot.open_positions == 0
    assert snapshot.closed_positions == 2
    assert {position.exit_reason for position in snapshot.positions} == {"MANUAL_EXIT"}


def _bundle(
    *,
    entry: Decimal,
    stop: Decimal,
    targets: tuple[Decimal, ...],
) -> RecommendationBundle:
    snapshot = _snapshot(last_price=entry)
    recommendation = Recommendation.create_trade(
        action=TradeAction.BUY_CE,
        confidence=Percentage.from_value(70),
        bullish_score=SignalScore.from_value(70),
        bearish_score=SignalScore.from_value(40),
        entry_price=entry,
        stop_loss=stop,
        targets=targets,
        holding_period="Intraday simulation",
        probability_of_success=Percentage.from_value(58),
        key_reasons=("Test bullish setup",),
        invalidation_conditions=("Test stop loss",),
    )
    return RecommendationBundle(
        symbol="NIFTY",
        analytics=OptionsAnalyticsEngine().analyze(snapshot),
        recommendation=recommendation,
        selected_contract="NIFTY-20260707-24000-CE",
        selected_quote_price=entry,
        risk_decision=RiskDecision(
            approved=True,
            lots=1,
            quantity=65,
            capital_at_risk=Decimal("1300"),
            reason="Test risk approved.",
        ),
        position_quantity=65,
    )


def _snapshot(*, last_price: Decimal) -> OptionChainSnapshot:
    instrument = Instrument(
        symbol="NIFTY",
        exchange=Exchange.NSE,
        kind=InstrumentKind.INDEX,
        lot_size=65,
    )
    contract = OptionContract(
        underlying=instrument,
        expiry=datetime(2026, 7, 7).date(),
        strike=Decimal("24000"),
        option_type=OptionType.CALL,
        lot_size=65,
    )
    quote = OptionQuote(
        contract=contract,
        timestamp=datetime(2026, 7, 2, 10, 0, tzinfo=INDIA_TZ),
        last_price=last_price,
        bid=last_price - Decimal("0.5"),
        ask=last_price + Decimal("0.5"),
        volume=1000,
        open_interest=2000,
        implied_volatility=Decimal("12"),
    )
    put_contract = OptionContract(
        underlying=instrument,
        expiry=datetime(2026, 7, 7).date(),
        strike=Decimal("24000"),
        option_type=OptionType.PUT,
        lot_size=65,
    )
    put_quote = OptionQuote(
        contract=put_contract,
        timestamp=datetime(2026, 7, 2, 10, 0, tzinfo=INDIA_TZ),
        last_price=Decimal("90"),
        bid=Decimal("89.5"),
        ask=Decimal("90.5"),
        volume=1000,
        open_interest=2000,
        implied_volatility=Decimal("13"),
    )
    return OptionChainSnapshot(
        underlying=instrument,
        timestamp=datetime(2026, 7, 2, 10, 0, tzinfo=INDIA_TZ),
        spot_price=Decimal("24020"),
        quotes=(quote, put_quote),
    )
