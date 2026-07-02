from __future__ import annotations

from decimal import Decimal

import httpx
import pytest

from market_terminal.core.config import load_settings
from market_terminal.domain import Exchange, OptionType
from market_terminal.infrastructure.data_sources.bse import BSEOptionChainClient


@pytest.mark.asyncio
async def test_bse_option_chain_client_normalizes_sensex_payload() -> None:
    settings = load_settings()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/BseIndiaAPI/api/ddlExpiry_New/w":
            assert request.url.params["scrip_cd"] == "1"
            return httpx.Response(
                200,
                json={
                    "Table": [{"StrikePrice": "76,900.00"}, {"StrikePrice": "77,000.00"}],
                    "Table1": [{"ExpiryDate": "02 Jul 2026"}],
                    "Table2": [
                        {
                            "DisplayIndexName": "BSE SENSEX",
                            "AssetTokenNumber": "1",
                            "UlaValue": "76,922.64",
                        }
                    ],
                },
            )
        if request.url.path == "/BseIndiaAPI/api/DerivOptionChain_IV/w":
            assert request.url.params["scrip_cd"] == "1"
            assert request.url.params["Expiry"] == "02 Jul 2026"
            assert request.url.params["strprice"] == "0"
            return httpx.Response(200, json=_bse_chain_payload())
        return httpx.Response(404)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url=settings.bse.base_url,
    ) as http_client:
        client = BSEOptionChainClient(settings=settings, client=http_client)
        snapshot = await client.get_option_chain("SENSEX")

    assert snapshot.underlying.symbol == "SENSEX"
    assert snapshot.underlying.exchange is Exchange.BSE
    assert snapshot.underlying.lot_size == 20
    assert snapshot.spot_price == Decimal("76922.64")
    assert len(snapshot.quotes) == 4
    assert len(snapshot.calls) == 2
    assert len(snapshot.puts) == 2
    first_call = snapshot.calls[0]
    assert first_call.contract.option_type is OptionType.CALL
    assert first_call.contract.strike == Decimal("76900.00")
    assert first_call.last_price == Decimal("155.25")
    assert first_call.bid == Decimal("154.75")
    assert first_call.ask == Decimal("156.00")
    assert first_call.volume == 4200
    assert first_call.open_interest == 13600
    first_put = snapshot.puts[0]
    assert first_put.last_price == Decimal("121.80")
    assert first_put.bid == Decimal("121.00")
    assert first_put.ask == Decimal("122.20")


@pytest.mark.asyncio
async def test_bse_option_chain_client_falls_back_when_nearest_expiry_has_no_rows() -> None:
    settings = load_settings()
    chain_requests: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/BseIndiaAPI/api/ddlExpiry_New/w":
            return httpx.Response(
                200,
                json={
                    "Table": [{"StrikePrice": "65,400.00"}],
                    "Table1": [
                        {"ExpiryDate": "30 Jul 2026"},
                        {"ExpiryDate": "27 Aug 2026"},
                    ],
                    "Table2": [{"UlaValue": "65,461.77"}],
                },
            )
        if request.url.path == "/BseIndiaAPI/api/DerivOptionChain_IV/w":
            chain_requests.append(request.url.params["Expiry"])
            if request.url.params["Expiry"] == "30 Jul 2026":
                return httpx.Response(
                    200,
                    json={"Table": [], "ASON": {"DT_TM": "02 Jul 2026 15:30:00"}},
                )
            return httpx.Response(200, json=_bse_chain_payload(expiry="27 Aug 2026"))
        return httpx.Response(404)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url=settings.bse.base_url,
    ) as http_client:
        client = BSEOptionChainClient(settings=settings, client=http_client)
        snapshot = await client.get_option_chain("BANKEX")

    assert chain_requests == ["30 Jul 2026", "27 Aug 2026"]
    assert snapshot.underlying.symbol == "BANKEX"
    assert snapshot.quotes[0].contract.expiry.isoformat() == "2026-08-27"


def _bse_chain_payload(expiry: str = "02 Jul 2026") -> dict[str, object]:
    return {
        "ASON": {"DT_TM": "02 Jul 2026 15:30:00"},
        "Table": [
            {
                "UlaValue": "76,922.64",
                "Strike_Price": "76,900.00",
                "End_TimeStamp": expiry,
                "C_Last_Trd_Price": "155.25",
                "C_BidPrice": "154.75",
                "C_OfferPrice": "156.00",
                "C_Vol_Traded": "4,200",
                "C_Open_Interest": "13,600",
                "C_IV": "10.25",
                "Last_Trd_Price": "121.80",
                "BidPrice": "121.00",
                "OfferPrice": "122.20",
                "Vol_Traded": "3,500",
                "Open_Interest": "11,950",
                "IV": "11.40",
            },
            {
                "UlaValue": "76,922.64",
                "Strike_Price": "77,000.00",
                "End_TimeStamp": expiry,
                "C_Last_Trd_Price": "98.40",
                "C_BidPrice": "98.00",
                "C_OfferPrice": "99.10",
                "C_Vol_Traded": "5,050",
                "C_Open_Interest": "15,200",
                "C_IV": "10.80",
                "Last_Trd_Price": "166.30",
                "BidPrice": "165.80",
                "OfferPrice": "167.20",
                "Vol_Traded": "2,900",
                "Open_Interest": "9,450",
                "IV": "11.85",
            },
        ],
    }
