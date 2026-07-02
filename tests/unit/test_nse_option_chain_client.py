from __future__ import annotations

from decimal import Decimal

import httpx
import pytest

from market_terminal.core.config import load_settings
from market_terminal.core.exceptions import MarketDataError
from market_terminal.domain import Exchange, OptionType
from market_terminal.infrastructure.data_sources.nse import NSEOptionChainClient


@pytest.mark.asyncio
async def test_nse_option_chain_client_normalizes_current_v3_payload() -> None:
    settings = load_settings()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/option-chain":
            return httpx.Response(200, text="<html>NSE option chain</html>")
        if request.url.path == "/api/option-chain-contract-info":
            return httpx.Response(
                200,
                json={
                    "expiryDates": ["07-Jul-2026"],
                    "strikePrice": ["24000", "24100"],
                },
            )
        if request.url.path == "/api/option-chain-v3":
            assert request.url.params["type"] == "Indices"
            assert request.url.params["symbol"] == "NIFTY"
            assert request.url.params["expiry"] == "07-Jul-2026"
            return httpx.Response(200, json=_nse_chain_payload())
        return httpx.Response(404)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url=settings.nse.base_url,
    ) as http_client:
        client = NSEOptionChainClient(settings=settings, client=http_client)
        snapshot = await client.get_option_chain("NIFTY")

    assert snapshot.underlying.symbol == "NIFTY"
    assert snapshot.underlying.exchange is Exchange.NSE
    assert snapshot.spot_price == Decimal("24005.85")
    assert len(snapshot.quotes) == 4
    assert len(snapshot.calls) == 2
    assert len(snapshot.puts) == 2
    first_call = snapshot.calls[0]
    assert first_call.contract.option_type is OptionType.CALL
    assert first_call.contract.expiry.isoformat() == "2026-07-07"
    assert first_call.contract.strike == Decimal("24000")
    assert first_call.last_price == Decimal("110.5")
    assert first_call.bid == Decimal("109.75")
    assert first_call.ask == Decimal("110.95")
    assert first_call.open_interest == 125000
    assert first_call.implied_volatility == Decimal("12.34")


@pytest.mark.asyncio
async def test_nse_option_chain_client_rejects_empty_records() -> None:
    settings = load_settings()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/option-chain":
            return httpx.Response(200, text="<html>NSE option chain</html>")
        if request.url.path == "/api/option-chain-contract-info":
            return httpx.Response(
                200,
                json={"expiryDates": ["07-Jul-2026"], "strikePrice": ["24000"]},
            )
        if request.url.path == "/api/option-chain-v3":
            return httpx.Response(200, json={"records": {"data": []}})
        return httpx.Response(404)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url=settings.nse.base_url,
    ) as http_client:
        client = NSEOptionChainClient(settings=settings, client=http_client)
        with pytest.raises(MarketDataError):
            await client.get_option_chain("NIFTY")


def _nse_chain_payload() -> dict[str, object]:
    return {
        "records": {
            "timestamp": "02-Jul-2026 15:30:00",
            "data": [
                {
                    "strikePrice": 24000,
                    "CE": {
                        "expiryDate": "07-07-2026",
                        "strikePrice": 24000,
                        "lastPrice": 110.5,
                        "buyPrice1": 109.75,
                        "sellPrice1": 110.95,
                        "totalTradedVolume": 35000,
                        "openInterest": 125000,
                        "impliedVolatility": 12.34,
                        "underlying": "NIFTY",
                        "underlyingValue": 24005.85,
                    },
                    "PE": {
                        "expiryDate": "07-07-2026",
                        "strikePrice": 24000,
                        "lastPrice": 96.2,
                        "buyPrice1": 95.9,
                        "sellPrice1": 96.55,
                        "totalTradedVolume": 28000,
                        "openInterest": 118500,
                        "impliedVolatility": 13.05,
                        "underlying": "NIFTY",
                        "underlyingValue": 24005.85,
                    },
                },
                {
                    "strikePrice": 24100,
                    "CE": {
                        "expiryDate": "07-07-2026",
                        "strikePrice": 24100,
                        "lastPrice": 68.5,
                        "buyPrice1": 68.25,
                        "sellPrice1": 68.7,
                        "totalTradedVolume": 18500,
                        "openInterest": 89000,
                        "impliedVolatility": 11.95,
                        "underlying": "NIFTY",
                        "underlyingValue": 24005.85,
                    },
                    "PE": {
                        "expiryDate": "07-07-2026",
                        "strikePrice": 24100,
                        "lastPrice": 153.9,
                        "buyPrice1": 153.1,
                        "sellPrice1": 154.25,
                        "totalTradedVolume": 16200,
                        "openInterest": 77100,
                        "impliedVolatility": 13.45,
                        "underlying": "NIFTY",
                        "underlyingValue": 24005.85,
                    },
                },
            ],
        }
    }

