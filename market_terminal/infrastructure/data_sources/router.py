"""Exchange router for option-chain providers."""

from __future__ import annotations

from datetime import date

from market_terminal.application.ports.market_data import OptionChainProvider
from market_terminal.core.config import AppSettings
from market_terminal.domain import Exchange, OptionChainMetadata, OptionChainSnapshot
from market_terminal.infrastructure.data_sources.bse import BSEOptionChainClient
from market_terminal.infrastructure.data_sources.nse import NSEOptionChainClient
from market_terminal.infrastructure.data_sources.symbols import exchange_for_symbol


class OptionChainRouter(OptionChainProvider):
    """Route option-chain requests to NSE or BSE based on symbol ownership."""

    def __init__(self, *, nse: OptionChainProvider, bse: OptionChainProvider) -> None:
        self._nse = nse
        self._bse = bse

    async def get_contract_info(self, symbol: str) -> OptionChainMetadata:
        return await self._provider(symbol).get_contract_info(symbol)

    async def get_option_chain(
        self,
        symbol: str,
        *,
        expiry: date | None = None,
    ) -> OptionChainSnapshot:
        return await self._provider(symbol).get_option_chain(symbol, expiry=expiry)

    def _provider(self, symbol: str) -> OptionChainProvider:
        return self._bse if exchange_for_symbol(symbol) is Exchange.BSE else self._nse


class LiveOptionChainProvider(OptionChainRouter):
    """Context-managed live NSE/BSE option-chain provider."""

    def __init__(self, settings: AppSettings) -> None:
        self._nse_client = NSEOptionChainClient(settings=settings)
        self._bse_client = BSEOptionChainClient(settings=settings)
        super().__init__(nse=self._nse_client, bse=self._bse_client)

    async def __aenter__(self) -> LiveOptionChainProvider:
        return self

    async def __aexit__(self, *_exc_info: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._nse_client.aclose()
        await self._bse_client.aclose()

