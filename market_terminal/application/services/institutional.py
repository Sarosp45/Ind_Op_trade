"""Institutional-flow and smart-money scoring helpers."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class InstitutionalFlow:
    """FII/DII cash and derivatives flow snapshot in crore rupees."""

    fii_cash: Decimal
    dii_cash: Decimal
    fii_index_futures: Decimal
    fii_index_options: Decimal

    @property
    def net_flow(self) -> Decimal:
        return self.fii_cash + self.dii_cash + self.fii_index_futures + self.fii_index_options


@dataclass(frozen=True, slots=True)
class InstitutionalBias:
    """Directional bias derived from institutional flow."""

    label: str
    score: Decimal
    reason: str


class InstitutionalFlowAnalyzer:
    """Convert FII/DII flow data into a bounded directional score."""

    def analyze(self, flow: InstitutionalFlow) -> InstitutionalBias:
        net_flow = flow.net_flow
        if net_flow > Decimal("1000"):
            return InstitutionalBias(
                "BULLISH",
                Decimal("70"),
                "Institutional net flow is positive.",
            )
        if net_flow < Decimal("-1000"):
            return InstitutionalBias(
                "BEARISH",
                Decimal("70"),
                "Institutional net flow is negative.",
            )
        return InstitutionalBias("NEUTRAL", Decimal("50"), "Institutional net flow is mixed.")
