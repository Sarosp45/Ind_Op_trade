"""Application ports for market-data providers."""

from __future__ import annotations

from datetime import date
from typing import Protocol

from market_terminal.domain import OptionChainMetadata, OptionChainSnapshot


class OptionChainProvider(Protocol):
    """Port implemented by exchange-specific option-chain data sources."""

    async def get_contract_info(self, symbol: str) -> OptionChainMetadata:
        """Return available expiries and strikes for a derivatives symbol."""

    async def get_option_chain(
        self,
        symbol: str,
        *,
        expiry: date | None = None,
    ) -> OptionChainSnapshot:
        """Return a normalized option-chain snapshot for the requested symbol."""

