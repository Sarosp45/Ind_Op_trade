"""Explainable recommendation engine."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from market_terminal.application.services.options_analytics import (
    ChainAnalytics,
    OptionsAnalyticsEngine,
)
from market_terminal.domain import OptionChainSnapshot, OptionQuote, OptionType, Recommendation
from market_terminal.domain.enums import TradeAction, TradePremiumSide
from market_terminal.domain.risk import RiskDecision, RiskProfile, calculate_position_size
from market_terminal.domain.value_objects import Percentage, SignalScore


@dataclass(frozen=True, slots=True)
class RecommendationBundle:
    """Recommendation plus the analytics and risk context that produced it."""

    symbol: str
    analytics: ChainAnalytics
    recommendation: Recommendation
    selected_contract: str | None
    selected_quote_price: Decimal | None
    risk_decision: RiskDecision
    position_quantity: int
    exchange: str | None = None
    candidate_action: TradeAction | None = None
    candidate_entry_price: Decimal | None = None
    candidate_stop_loss: Decimal | None = None
    candidate_targets: tuple[Decimal, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "symbol": self.symbol,
            "exchange": self.exchange,
            "analytics": self.analytics.as_dict(),
            "recommendation": self.recommendation.as_dict(),
            "selected_contract": self.selected_contract,
            "selected_quote_price": (
                str(self.selected_quote_price) if self.selected_quote_price is not None else None
            ),
            "candidate_trade": (
                {
                    "action": self.candidate_action.value,
                    "entry_price": str(self.candidate_entry_price),
                    "stop_loss": str(self.candidate_stop_loss),
                    "targets": [str(target) for target in self.candidate_targets],
                }
                if self.candidate_action
                and self.candidate_entry_price is not None
                and self.candidate_stop_loss is not None
                else None
            ),
            "risk": {
                "approved": self.risk_decision.approved,
                "lots": self.risk_decision.lots,
                "quantity": self.risk_decision.quantity,
                "capital_at_risk": str(self.risk_decision.capital_at_risk),
                "reason": self.risk_decision.reason,
                "per_unit_risk": str(self.risk_decision.per_unit_risk),
                "risk_per_lot": str(self.risk_decision.risk_per_lot),
                "max_risk_allowed": str(self.risk_decision.max_risk_allowed),
            },
            "position_quantity": self.position_quantity,
        }


@dataclass(frozen=True, slots=True)
class QuoteSelection:
    """Selected option quote with precomputed levels and risk sizing."""

    quote: OptionQuote
    entry_price: Decimal
    stop_loss: Decimal
    targets: tuple[Decimal, ...]
    risk_decision: RiskDecision
    capital_fit: bool


class ExplainableRecommendationEngine:
    """Probability-style recommendation engine with hard risk gates."""

    def __init__(
        self,
        *,
        analytics_engine: OptionsAnalyticsEngine | None = None,
        max_risk_per_trade_pct: Decimal = Decimal("2"),
        max_daily_loss_pct: Decimal = Decimal("4"),
        max_lots_per_trade: int = 4,
    ) -> None:
        self._analytics_engine = analytics_engine or OptionsAnalyticsEngine()
        self._max_risk_per_trade_pct = max_risk_per_trade_pct
        self._max_daily_loss_pct = max_daily_loss_pct
        self._max_lots_per_trade = max_lots_per_trade

    def generate(
        self,
        snapshot: OptionChainSnapshot,
        *,
        capital: Decimal,
    ) -> RecommendationBundle:
        analytics = self._analytics_engine.analyze(snapshot)
        raw_action = self._action_from_scores(analytics, capital, snapshot.underlying.lot_size)
        confidence = self._confidence(analytics)
        probability = self._probability(confidence, analytics)

        if raw_action is TradeAction.NO_TRADE or confidence < Decimal("55"):
            return self._no_trade_bundle(
                snapshot,
                analytics,
                confidence=confidence,
                probability=probability,
                reasons=(
                    "Directional edge is below the minimum confidence gate.",
                    *analytics.key_observations,
                ),
            )

        risk_profile = RiskProfile(
            capital=capital,
            max_risk_per_trade_pct=self._max_risk_per_trade_pct,
            max_daily_loss_pct=self._max_daily_loss_pct,
            max_open_positions=4,
            max_lots_per_trade=self._max_lots_per_trade,
        )
        selection = self._select_quote(
            snapshot,
            action=raw_action,
            risk_profile=risk_profile,
        )
        if selection is None:
            return self._no_trade_bundle(
                snapshot,
                analytics,
                confidence=confidence,
                probability=probability,
                reasons=(
                    "No liquid option quote was available for this setup.",
                    *analytics.key_observations,
                ),
            )

        quote = selection.quote
        entry_price = selection.entry_price
        stop_loss = selection.stop_loss
        targets = selection.targets
        risk_decision = selection.risk_decision
        if entry_price <= 0:
            return self._no_trade_bundle(
                snapshot,
                analytics,
                confidence=confidence,
                probability=probability,
                reasons=("Selected contract has no executable bid/ask reference.",),
            )

        if not risk_decision.approved:
            return self._risk_blocked_bundle(
                snapshot,
                analytics,
                confidence=confidence,
                probability=probability,
                action=raw_action,
                quote=quote,
                entry_price=entry_price,
                stop_loss=stop_loss,
                targets=targets,
                risk_decision=risk_decision,
                reasons=(
                    risk_decision.reason,
                    (
                        "Minimum lot risk is "
                        f"{risk_decision.risk_per_lot}, but the configured risk budget is "
                        f"{risk_decision.max_risk_allowed}."
                    ),
                    *analytics.key_observations,
                ),
            )

        recommendation = Recommendation.create_trade(
            action=raw_action,
            confidence=Percentage.from_value(confidence),
            bullish_score=SignalScore.from_value(analytics.bullish_score),
            bearish_score=SignalScore.from_value(analytics.bearish_score),
            entry_price=entry_price,
            stop_loss=stop_loss,
            targets=targets,
            holding_period="Intraday to same-session swing",
            probability_of_success=Percentage.from_value(probability),
            key_reasons=self._trade_reasons(raw_action, analytics, selection),
            invalidation_conditions=self._invalidations(raw_action, analytics, selection),
        )
        return RecommendationBundle(
            symbol=analytics.symbol,
            analytics=analytics,
            recommendation=recommendation,
            selected_contract=quote.contract.trading_symbol,
            selected_quote_price=entry_price,
            risk_decision=risk_decision,
            position_quantity=risk_decision.quantity,
            exchange=snapshot.underlying.exchange.value,
            candidate_action=raw_action,
            candidate_entry_price=entry_price,
            candidate_stop_loss=stop_loss,
            candidate_targets=targets,
        )

    def _action_from_scores(
        self,
        analytics: ChainAnalytics,
        capital: Decimal,
        lot_size: int,
    ) -> TradeAction:
        directional_edge = analytics.bullish_score - analytics.bearish_score
        estimated_margin = analytics.spot_price * Decimal(lot_size) * Decimal("0.12")
        can_sell_premium = capital >= estimated_margin
        high_iv = analytics.iv_rank >= Decimal("60")
        if directional_edge >= Decimal("8"):
            return TradeAction.SELL_PE if can_sell_premium and high_iv else TradeAction.BUY_CE
        if directional_edge <= Decimal("-8"):
            return TradeAction.SELL_CE if can_sell_premium and high_iv else TradeAction.BUY_PE
        return TradeAction.NO_TRADE

    def _confidence(self, analytics: ChainAnalytics) -> Decimal:
        edge = abs(analytics.bullish_score - analytics.bearish_score)
        confidence = Decimal("48") + edge * Decimal("0.55")
        if analytics.smart_money_signal != "MIXED":
            confidence += Decimal("4")
        if analytics.iv_rank > Decimal("70"):
            confidence -= Decimal("4")
        return min(max(confidence, Decimal("35")), Decimal("86")).quantize(Decimal("0.01"))

    def _probability(self, confidence: Decimal, analytics: ChainAnalytics) -> Decimal:
        probability = confidence - Decimal("8")
        if analytics.trend == "SIDEWAYS":
            probability -= Decimal("3")
        return min(max(probability, Decimal("40")), Decimal("78")).quantize(Decimal("0.01"))

    def _select_quote(
        self,
        snapshot: OptionChainSnapshot,
        *,
        action: TradeAction,
        risk_profile: RiskProfile,
    ) -> QuoteSelection | None:
        option_type = action.option_type
        if option_type is None:
            return None
        quotes = tuple(
            quote
            for quote in snapshot.quotes
            if quote.contract.option_type is option_type
            and _entry_price(quote) > 0
            and quote.volume > 0
            and quote.open_interest > 0
        )
        if not quotes:
            return None
        selections = tuple(
            _build_selection(
                quote,
                action=action,
                risk_profile=risk_profile,
                lot_size=snapshot.underlying.lot_size,
                capital_fit=action.premium_side is TradePremiumSide.LONG_PREMIUM,
            )
            for quote in quotes
        )
        if action.premium_side is TradePremiumSide.LONG_PREMIUM:
            approved = tuple(
                selection
                for selection in selections
                if selection.risk_decision.approved and selection.entry_price >= Decimal("1")
            )
            if approved:
                return min(
                    approved,
                    key=lambda selection: _capital_fit_key(selection, snapshot),
                )

        return min(
            selections,
            key=lambda selection: (
                abs(selection.quote.contract.strike - snapshot.spot_price),
                -selection.quote.volume,
                -selection.quote.open_interest,
            ),
        )

    def _trade_reasons(
        self,
        action: TradeAction,
        analytics: ChainAnalytics,
        selection: QuoteSelection,
    ) -> tuple[str, ...]:
        side = "bullish" if action in {TradeAction.BUY_CE, TradeAction.SELL_PE} else "bearish"
        reasons: tuple[str, ...] = (
            f"Option-chain score has a {side} edge.",
            (
                f"Trend state is {analytics.trend}; smart-money signal is "
                f"{analytics.smart_money_signal}."
            ),
            f"PCR OI {analytics.pcr_oi} and PCR volume {analytics.pcr_volume} support the setup.",
            f"Max pain is {analytics.max_pain}, with spot at {analytics.spot_price}.",
        )
        if selection.capital_fit:
            reasons = (
                (
                    "Capital-fit contract selected: one-lot risk "
                    f"{selection.risk_decision.risk_per_lot} is within the risk budget "
                    f"{selection.risk_decision.max_risk_allowed}."
                ),
                *reasons,
            )
        return reasons

    def _invalidations(
        self,
        action: TradeAction,
        analytics: ChainAnalytics,
        selection: QuoteSelection,
    ) -> tuple[str, ...]:
        liquidity_warning = (
            "Selected option spread widens sharply or volume dries up.",
        ) if selection.capital_fit else ()
        if action in {TradeAction.BUY_CE, TradeAction.SELL_PE}:
            support = (
                analytics.support_levels[0] if analytics.support_levels else analytics.max_pain
            )
            return (
                f"Spot sustains below support {support}.",
                "PCR OI drops below 0.90 with rising call OI.",
                "Selected option hits stop loss.",
                *liquidity_warning,
            )
        resistance = (
            analytics.resistance_levels[0] if analytics.resistance_levels else analytics.max_pain
        )
        return (
            f"Spot sustains above resistance {resistance}.",
            "PCR OI rises above 1.10 with rising put OI.",
            "Selected option hits stop loss.",
            *liquidity_warning,
        )

    def _no_trade_bundle(
        self,
        snapshot: OptionChainSnapshot,
        analytics: ChainAnalytics,
        *,
        confidence: Decimal,
        probability: Decimal,
        reasons: tuple[str, ...],
    ) -> RecommendationBundle:
        recommendation = Recommendation.create_no_trade(
            confidence=Percentage.from_value(confidence),
            bullish_score=SignalScore.from_value(analytics.bullish_score),
            bearish_score=SignalScore.from_value(analytics.bearish_score),
            holding_period="Wait for next confirmed setup",
            probability_of_success=Percentage.from_value(probability),
            key_reasons=reasons,
            invalidation_conditions=(
                "Fresh breakout or breakdown with broad option-chain confirmation.",
            ),
        )
        return RecommendationBundle(
            symbol=analytics.symbol,
            analytics=analytics,
            recommendation=recommendation,
            selected_contract=None,
            selected_quote_price=None,
            risk_decision=RiskDecision(
                approved=False,
                lots=0,
                quantity=0,
                capital_at_risk=Decimal("0"),
                reason="No executable trade passed recommendation and risk gates.",
            ),
            position_quantity=0,
            exchange=snapshot.underlying.exchange.value,
        )

    def _risk_blocked_bundle(
        self,
        snapshot: OptionChainSnapshot,
        analytics: ChainAnalytics,
        *,
        confidence: Decimal,
        probability: Decimal,
        action: TradeAction,
        quote: OptionQuote,
        entry_price: Decimal,
        stop_loss: Decimal,
        targets: tuple[Decimal, ...],
        risk_decision: RiskDecision,
        reasons: tuple[str, ...],
    ) -> RecommendationBundle:
        recommendation = Recommendation.create_no_trade(
            confidence=Percentage.from_value(confidence),
            bullish_score=SignalScore.from_value(analytics.bullish_score),
            bearish_score=SignalScore.from_value(analytics.bearish_score),
            holding_period="Wait: setup exists, but account risk is too small",
            probability_of_success=Percentage.from_value(probability),
            key_reasons=reasons,
            invalidation_conditions=(
                "Increase paper capital or reduce lot/risk settings before simulating.",
                "Fresh breakout or breakdown changes the selected option contract.",
            ),
        )
        return RecommendationBundle(
            symbol=analytics.symbol,
            analytics=analytics,
            recommendation=recommendation,
            selected_contract=quote.contract.trading_symbol,
            selected_quote_price=entry_price,
            risk_decision=risk_decision,
            position_quantity=0,
            exchange=snapshot.underlying.exchange.value,
            candidate_action=action,
            candidate_entry_price=entry_price,
            candidate_stop_loss=stop_loss,
            candidate_targets=targets,
        )


def _entry_price(quote: OptionQuote) -> Decimal:
    if quote.last_price > 0:
        return quote.last_price
    if quote.bid > 0 and quote.ask > 0:
        return quote.mid_price
    return max(quote.bid, quote.ask, Decimal("0"))


def _build_selection(
    quote: OptionQuote,
    *,
    action: TradeAction,
    risk_profile: RiskProfile,
    lot_size: int,
    capital_fit: bool,
) -> QuoteSelection:
    entry_price = _entry_price(quote)
    stop_loss, targets = _levels(action, entry_price)
    risk_decision = calculate_position_size(
        profile=risk_profile,
        action=action,
        entry_price=entry_price,
        stop_loss=stop_loss,
        lot_size=lot_size,
    )
    return QuoteSelection(
        quote=quote,
        entry_price=entry_price,
        stop_loss=stop_loss,
        targets=targets,
        risk_decision=risk_decision,
        capital_fit=capital_fit,
    )


def _capital_fit_key(
    selection: QuoteSelection,
    snapshot: OptionChainSnapshot,
) -> tuple[object, ...]:
    strike = selection.quote.contract.strike
    distance = abs(strike - snapshot.spot_price)
    if selection.quote.contract.option_type is OptionType.CALL:
        wrong_side = 0 if strike >= snapshot.spot_price else 1
    else:
        wrong_side = 0 if strike <= snapshot.spot_price else 1

    max_risk_allowed = selection.risk_decision.max_risk_allowed
    utilization = (
        selection.risk_decision.risk_per_lot / max_risk_allowed
        if max_risk_allowed > 0
        else Decimal("0")
    )
    utilization_gap = abs(Decimal("0.95") - min(utilization, Decimal("1")))
    return (
        wrong_side,
        distance,
        utilization_gap,
        -selection.quote.volume,
        -selection.quote.open_interest,
    )


def _levels(action: TradeAction, entry: Decimal) -> tuple[Decimal, tuple[Decimal, ...]]:
    if action.premium_side is TradePremiumSide.LONG_PREMIUM:
        stop_loss = _rupee(entry * Decimal("0.75"))
        targets = (
            _rupee(entry * Decimal("1.25")),
            _rupee(entry * Decimal("1.50")),
            _rupee(entry * Decimal("1.80")),
        )
        return stop_loss, targets
    stop_loss = _rupee(entry * Decimal("1.35"))
    targets = (
        _rupee(entry * Decimal("0.75")),
        _rupee(entry * Decimal("0.55")),
        _rupee(entry * Decimal("0.35")),
    )
    return stop_loss, targets


def _rupee(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.05"), rounding=ROUND_HALF_UP)
