"""Integrated dashboard recommendation service."""

from __future__ import annotations

from decimal import Decimal

from market_terminal.application.ports.market_data import OptionChainProvider
from market_terminal.application.services.market_data import DashboardMarketDataService
from market_terminal.application.services.recommendations import (
    ExplainableRecommendationEngine,
    RecommendationBundle,
)


class RecommendationDashboardService:
    """Fetch live chains and produce explainable recommendations."""

    def __init__(
        self,
        *,
        provider: OptionChainProvider,
        recommendation_engine: ExplainableRecommendationEngine | None = None,
    ) -> None:
        self._market_data_service = DashboardMarketDataService(provider)
        self._recommendation_engine = recommendation_engine or ExplainableRecommendationEngine()

    async def recommendations(
        self,
        symbols: tuple[str, ...],
        *,
        capital: Decimal,
    ) -> tuple[RecommendationBundle, ...]:
        results = await self._market_data_service.fetch_dashboard_chains(symbols)
        bundles: list[RecommendationBundle] = []
        for result in results:
            if result.snapshot is None:
                continue
            bundles.append(
                self._recommendation_engine.generate(
                    result.snapshot,
                    capital=capital,
                )
            )
        return tuple(bundles)

