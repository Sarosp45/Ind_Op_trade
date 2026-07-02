"""NSE option-chain adapter."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from decimal import Decimal
from typing import Any

import httpx

from market_terminal.application.ports.market_data import OptionChainProvider
from market_terminal.core.config import AppSettings
from market_terminal.core.exceptions import MarketDataError
from market_terminal.domain import (
    OptionChainMetadata,
    OptionChainSnapshot,
    OptionContract,
    OptionQuote,
    OptionType,
)
from market_terminal.infrastructure.data_sources.http import AsyncJsonClient, HttpSourceConfig
from market_terminal.infrastructure.data_sources.normalization import (
    date_from_exchange,
    decimal_from_exchange,
    int_from_exchange,
    normalized_symbol,
    nse_expiry_param,
    timestamp_from_exchange,
)
from market_terminal.infrastructure.data_sources.symbols import (
    NSE_INDEX_SYMBOLS,
    build_instrument,
)


class NSEOptionChainClient(OptionChainProvider):
    """Fetch and normalize option-chain data from NSE's current public JSON endpoints."""

    def __init__(
        self,
        *,
        settings: AppSettings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings
        self._http = AsyncJsonClient(
            HttpSourceConfig(
                base_url=settings.nse.base_url,
                headers=settings.nse.headers,
                timeout_seconds=settings.nse.timeout_seconds,
                max_retries=settings.nse.max_retries,
            ),
            client=client,
        )
        self._bootstrapped = False

    async def __aenter__(self) -> NSEOptionChainClient:
        return self

    async def __aexit__(self, *_exc_info: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._http.aclose()

    async def get_contract_info(self, symbol: str) -> OptionChainMetadata:
        symbol = normalized_symbol(symbol)
        await self._bootstrap()
        payload = await self._http.get_json(
            self._settings.nse.paths["contract_info"],
            params={"symbol": symbol},
        )
        return self._parse_contract_info(symbol, payload)

    async def get_option_chain(
        self,
        symbol: str,
        *,
        expiry: date | None = None,
    ) -> OptionChainSnapshot:
        symbol = normalized_symbol(symbol)
        metadata = await self.get_contract_info(symbol)
        selected_expiry = expiry or metadata.expiries[0]
        chain_type = "Indices" if symbol in NSE_INDEX_SYMBOLS else "Equity"

        payload = await self._http.get_json(
            self._settings.nse.paths["option_chain"],
            params={
                "type": chain_type,
                "symbol": symbol,
                "expiry": nse_expiry_param(selected_expiry),
            },
        )
        return self._parse_option_chain(symbol, selected_expiry, payload)

    async def _bootstrap(self) -> None:
        if self._bootstrapped:
            return
        await self._http.get_text(self._settings.nse.paths["bootstrap"])
        self._bootstrapped = True

    def _parse_contract_info(
        self,
        symbol: str,
        payload: Mapping[str, Any],
    ) -> OptionChainMetadata:
        expiries_payload = payload.get("expiryDates")
        strikes_payload = payload.get("strikePrice")
        if not isinstance(expiries_payload, list) or not isinstance(strikes_payload, list):
            raise MarketDataError(
                "NSE contract-info response is missing expiries or strikes.",
                details={"symbol": symbol},
            )

        underlying = build_instrument(
            symbol,
            lot_sizes=self._settings.lot_sizes,
            default_lot_size=self._settings.risk.default_lot_size,
        )
        expiries = tuple(date_from_exchange(value, "expiryDates") for value in expiries_payload)
        strikes = tuple(
            decimal_from_exchange(value, "strikePrice") for value in strikes_payload
        )
        return OptionChainMetadata(underlying=underlying, expiries=expiries, strikes=strikes)

    def _parse_option_chain(
        self,
        symbol: str,
        selected_expiry: date,
        payload: Mapping[str, Any],
    ) -> OptionChainSnapshot:
        records = payload.get("records")
        if not isinstance(records, Mapping):
            raise MarketDataError("NSE option-chain response is missing records.")

        rows = records.get("data")
        if not isinstance(rows, list):
            raise MarketDataError("NSE option-chain records are missing data rows.")

        underlying = build_instrument(
            symbol,
            lot_sizes=self._settings.lot_sizes,
            default_lot_size=self._settings.risk.default_lot_size,
        )
        timestamp = timestamp_from_exchange(records.get("timestamp"))
        quotes: list[OptionQuote] = []
        spot_price: Decimal | None = None

        for row in rows:
            if not isinstance(row, Mapping):
                continue
            for key, option_type in (("CE", OptionType.CALL), ("PE", OptionType.PUT)):
                side_payload = row.get(key)
                if not isinstance(side_payload, Mapping):
                    continue
                side_quote = self._parse_side_quote(
                    side_payload,
                    underlying=underlying,
                    option_type=option_type,
                    selected_expiry=selected_expiry,
                    timestamp=timestamp,
                )
                quotes.append(side_quote)
                if spot_price is None:
                    spot_price = decimal_from_exchange(
                        side_payload.get("underlyingValue"),
                        "underlyingValue",
                        default=Decimal("0"),
                    )

        if not quotes:
            raise MarketDataError("NSE option-chain response did not contain option quotes.")
        if spot_price is None or spot_price <= 0:
            spot_price = decimal_from_exchange(records.get("underlyingValue"), "underlyingValue")

        return OptionChainSnapshot(
            underlying=underlying,
            timestamp=timestamp,
            spot_price=spot_price,
            quotes=tuple(quotes),
        )

    def _parse_side_quote(
        self,
        payload: Mapping[str, Any],
        *,
        underlying: Any,
        option_type: OptionType,
        selected_expiry: date,
        timestamp: Any,
    ) -> OptionQuote:
        expiry_value = payload.get("expiryDate")
        expiry = date_from_exchange(expiry_value, "expiryDate") if expiry_value else selected_expiry
        strike = decimal_from_exchange(payload.get("strikePrice"), "strikePrice")
        contract = OptionContract(
            underlying=underlying,
            expiry=expiry,
            strike=strike,
            option_type=option_type,
            lot_size=underlying.lot_size,
        )
        return OptionQuote(
            contract=contract,
            timestamp=timestamp,
            last_price=decimal_from_exchange(
                payload.get("lastPrice"),
                "lastPrice",
                default=Decimal("0"),
            ),
            bid=decimal_from_exchange(
                payload.get("buyPrice1"),
                "buyPrice1",
                default=Decimal("0"),
            ),
            ask=decimal_from_exchange(
                payload.get("sellPrice1"),
                "sellPrice1",
                default=Decimal("0"),
            ),
            volume=int_from_exchange(payload.get("totalTradedVolume"), "totalTradedVolume"),
            open_interest=int_from_exchange(payload.get("openInterest"), "openInterest"),
            implied_volatility=decimal_from_exchange(
                payload.get("impliedVolatility"),
                "impliedVolatility",
                default=Decimal("0"),
            ),
        )
