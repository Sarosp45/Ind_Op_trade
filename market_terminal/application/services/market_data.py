"""Market-data application services."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import date

from market_terminal.application.ports.market_data import OptionChainProvider
from market_terminal.domain import OptionChainSnapshot


@dataclass(frozen=True, slots=True)
class OptionChainResult:
    """Per-symbol result for dashboard option-chain refreshes."""

    symbol: str
    snapshot: OptionChainSnapshot | None
    error: str | None

    @property
    def ok(self) -> bool:
        return self.snapshot is not None and self.error is None


class DashboardMarketDataService:
    """Fetch option-chain snapshots for the configured dashboard symbols."""

    def __init__(self, provider: OptionChainProvider) -> None:
        self._provider = provider

    async def fetch_dashboard_chains(
        self,
        symbols: tuple[str, ...],
        *,
        expiry_by_symbol: dict[str, date] | None = None,
    ) -> tuple[OptionChainResult, ...]:
        expiry_by_symbol = expiry_by_symbol or {}
        tasks = [
            self._fetch_one(symbol, expiry=expiry_by_symbol.get(symbol.upper()))
            for symbol in symbols
        ]
        return tuple(await asyncio.gather(*tasks))

    async def _fetch_one(
        self,
        symbol: str,
        *,
        expiry: date | None,
    ) -> OptionChainResult:
        normalized_symbol = symbol.strip().upper()
        try:
            snapshot = await self._provider.get_option_chain(normalized_symbol, expiry=expiry)
        except Exception as exc:
            return OptionChainResult(symbol=normalized_symbol, snapshot=None, error=str(exc))
        return OptionChainResult(symbol=normalized_symbol, snapshot=snapshot, error=None)

