"""Alert evaluation for recommendation streams."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from market_terminal.application.services.recommendations import RecommendationBundle
from market_terminal.domain.enums import TradeAction


class AlertSeverity(StrEnum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


@dataclass(frozen=True, slots=True)
class AlertRule:
    """Recommendation alert rule."""

    name: str
    min_confidence: Decimal
    actions: tuple[TradeAction, ...]
    severity: AlertSeverity

    def matches(self, bundle: RecommendationBundle) -> bool:
        recommendation = bundle.recommendation
        return (
            recommendation.action in self.actions
            and recommendation.confidence.value >= self.min_confidence
        )


@dataclass(frozen=True, slots=True)
class Alert:
    """Triggered alert."""

    rule_name: str
    symbol: str
    action: TradeAction
    confidence: Decimal
    severity: AlertSeverity
    message: str


class AlertService:
    """Evaluate alert rules against recommendation bundles."""

    def __init__(self, rules: tuple[AlertRule, ...] | None = None) -> None:
        self._rules = rules or default_alert_rules()

    def evaluate(self, bundles: tuple[RecommendationBundle, ...]) -> tuple[Alert, ...]:
        alerts: list[Alert] = []
        for bundle in bundles:
            for rule in self._rules:
                if rule.matches(bundle):
                    alerts.append(
                        Alert(
                            rule_name=rule.name,
                            symbol=bundle.symbol,
                            action=bundle.recommendation.action,
                            confidence=bundle.recommendation.confidence.value,
                            severity=rule.severity,
                            message=(
                                f"{bundle.symbol} {bundle.recommendation.action.value} "
                                f"confidence {bundle.recommendation.confidence.value}%"
                            ),
                        )
                    )
        return tuple(alerts)


def default_alert_rules() -> tuple[AlertRule, ...]:
    trade_actions = (
        TradeAction.BUY_CE,
        TradeAction.BUY_PE,
        TradeAction.SELL_CE,
        TradeAction.SELL_PE,
    )
    return (
        AlertRule(
            name="High Confidence Trade",
            min_confidence=Decimal("70"),
            actions=trade_actions,
            severity=AlertSeverity.WARNING,
        ),
    )

