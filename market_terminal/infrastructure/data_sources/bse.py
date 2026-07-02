"""BSE option-chain adapter for SENSEX and BANKEX."""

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
    bse_expiry_param,
    date_from_exchange,
    decimal_from_exchange,
    int_from_exchange,
    normalized_symbol,
    timestamp_from_exchange,
)
from market_terminal.infrastructure.data_sources.symbols import bse_scrip_code, build_instrument


class BSEOptionChainClient(OptionChainProvider):
    """Fetch and normalize option-chain data from BSE's live derivatives endpoints."""

    def __init__(
        self,
        *,
        settings: AppSettings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings
        self._http = AsyncJsonClient(
            HttpSourceConfig(
                base_url=settings.bse.base_url,
                headers=settings.bse.headers,
                timeout_seconds=settings.bse.timeout_seconds,
                max_retries=settings.bse.max_retries,
            ),
            client=client,
        )

    async def __aenter__(self) -> BSEOptionChainClient:
        return self

    async def __aexit__(self, *_exc_info: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._http.aclose()

    async def get_contract_info(self, symbol: str) -> OptionChainMetadata:
        symbol = normalized_symbol(symbol)
        payload = await self._http.get_json(
            self._settings.bse.paths["expiry"],
            params={"scrip_cd": bse_scrip_code(symbol)},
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
        candidate_expiries = (expiry,) if expiry else metadata.expiries
        last_error: MarketDataError | None = None

        for selected_expiry in candidate_expiries:
            payload = await self._http.get_json(
                self._settings.bse.paths["option_chain"],
                params={
                    "scrip_cd": bse_scrip_code(symbol),
                    "Expiry": bse_expiry_param(selected_expiry),
                    "strprice": "0",
                },
            )
            try:
                return self._parse_option_chain(symbol, selected_expiry, payload)
            except MarketDataError as exc:
                if expiry is not None:
                    raise
                last_error = exc

        raise MarketDataError(
            "BSE option-chain response did not contain option rows for available expiries.",
            details={
                "symbol": symbol,
                "expiries": [candidate.isoformat() for candidate in candidate_expiries],
            },
        ) from last_error

    def _parse_contract_info(
        self,
        symbol: str,
        payload: Mapping[str, Any],
    ) -> OptionChainMetadata:
        expiry_rows = payload.get("Table1")
        strike_rows = payload.get("Table")
        reference_rows = payload.get("Table2")
        if not isinstance(expiry_rows, list) or not isinstance(strike_rows, list):
            raise MarketDataError(
                "BSE expiry response is missing expiries or strikes.",
                details={"symbol": symbol},
            )

        underlying = build_instrument(
            symbol,
            lot_sizes=self._settings.lot_sizes,
            default_lot_size=self._settings.risk.default_lot_size,
        )
        expiries = tuple(
            date_from_exchange(row.get("ExpiryDate"), "ExpiryDate")
            for row in expiry_rows
        )
        strikes = tuple(
            decimal_from_exchange(row.get("StrikePrice"), "StrikePrice") for row in strike_rows
        )
        spot_price = None
        if isinstance(reference_rows, list) and reference_rows:
            first_reference = reference_rows[0]
            if isinstance(first_reference, Mapping):
                spot_price = decimal_from_exchange(
                    first_reference.get("UlaValue"),
                    "UlaValue",
                    default=Decimal("0"),
                )
        return OptionChainMetadata(
            underlying=underlying,
            expiries=expiries,
            strikes=strikes,
            spot_price=spot_price if spot_price and spot_price > 0 else None,
        )

    def _parse_option_chain(
        self,
        symbol: str,
        selected_expiry: date,
        payload: Mapping[str, Any],
    ) -> OptionChainSnapshot:
        rows = payload.get("Table")
        if not isinstance(rows, list):
            raise MarketDataError("BSE option-chain response is missing data rows.")

        timestamp = self._timestamp(payload)
        underlying = build_instrument(
            symbol,
            lot_sizes=self._settings.lot_sizes,
            default_lot_size=self._settings.risk.default_lot_size,
        )
        quotes: list[OptionQuote] = []
        spot_price: Decimal | None = None

        for row in rows:
            if not isinstance(row, Mapping):
                continue
            if spot_price is None:
                spot_price = decimal_from_exchange(
                    row.get("UlaValue"),
                    "UlaValue",
                    default=Decimal("0"),
                )
            strike = decimal_from_exchange(
                row.get("Strike_Price") or row.get("Strike_Price1") or row.get("StrikePrice"),
                "Strike_Price",
            )
            quotes.append(
                self._parse_side_quote(
                    row,
                    underlying=underlying,
                    option_type=OptionType.CALL,
                    selected_expiry=selected_expiry,
                    strike=strike,
                    timestamp=timestamp,
                    prefix="C_",
                )
            )
            quotes.append(
                self._parse_side_quote(
                    row,
                    underlying=underlying,
                    option_type=OptionType.PUT,
                    selected_expiry=selected_expiry,
                    strike=strike,
                    timestamp=timestamp,
                    prefix="",
                )
            )

        if not quotes:
            raise MarketDataError("BSE option-chain response did not contain option quotes.")
        if spot_price is None or spot_price <= 0:
            raise MarketDataError("BSE option-chain response did not contain a valid spot value.")

        return OptionChainSnapshot(
            underlying=underlying,
            timestamp=timestamp,
            spot_price=spot_price,
            quotes=tuple(quotes),
        )

    def _parse_side_quote(
        self,
        row: Mapping[str, Any],
        *,
        underlying: Any,
        option_type: OptionType,
        selected_expiry: date,
        strike: Decimal,
        timestamp: Any,
        prefix: str,
    ) -> OptionQuote:
        expiry_value = row.get("End_TimeStamp") or row.get("ExpiryDate")
        expiry = (
            date_from_exchange(expiry_value, "End_TimeStamp")
            if expiry_value
            else selected_expiry
        )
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
                row.get(f"{prefix}Last_Trd_Price"),
                f"{prefix}Last_Trd_Price",
                default=Decimal("0"),
            ),
            bid=decimal_from_exchange(
                row.get(f"{prefix}BidPrice") or row.get(f"{prefix}BIdPrice"),
                f"{prefix}BidPrice",
                default=Decimal("0"),
            ),
            ask=decimal_from_exchange(
                row.get(f"{prefix}OfferPrice"),
                f"{prefix}OfferPrice",
                default=Decimal("0"),
            ),
            volume=int_from_exchange(row.get(f"{prefix}Vol_Traded"), f"{prefix}Vol_Traded"),
            open_interest=int_from_exchange(
                row.get(f"{prefix}Open_Interest"),
                f"{prefix}Open_Interest",
            ),
            implied_volatility=decimal_from_exchange(
                row.get(f"{prefix}IV"),
                f"{prefix}IV",
                default=Decimal("0"),
            ),
        )

    def _timestamp(self, payload: Mapping[str, Any]) -> Any:
        as_on = payload.get("ASON")
        if isinstance(as_on, Mapping):
            return timestamp_from_exchange(as_on.get("DT_TM"))
        return timestamp_from_exchange(None)
