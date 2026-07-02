from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from market_terminal.application.services.market_data import DashboardMarketDataService
from market_terminal.domain import (
    Exchange,
    Instrument,
    InstrumentKind,
    OptionChainMetadata,
    OptionChainSnapshot,
)


@pytest.mark.asyncio
async def test_dashboard_market_data_service_isolates_per_symbol_failures() -> None:
    service = DashboardMarketDataService(FakeProvider(failing_symbol="BANKEX"))

    results = await service.fetch_dashboard_chains(("NIFTY", "BANKEX"))

    assert len(results) == 2
    assert results[0].ok is True
    assert results[0].snapshot is not None
    assert results[0].snapshot.underlying.symbol == "NIFTY"
    assert results[1].ok is False
    assert results[1].symbol == "BANKEX"
    assert results[1].error == "simulated BANKEX failure"


@dataclass(frozen=True, slots=True)
class FakeProvider:
    failing_symbol: str

    async def get_contract_info(self, symbol: str) -> OptionChainMetadata:
        instrument = Instrument(
            symbol=symbol,
            exchange=Exchange.NSE,
            kind=InstrumentKind.INDEX,
            lot_size=50,
        )
        return OptionChainMetadata(
            underlying=instrument,
            expiries=(date(2026, 7, 7),),
            strikes=(Decimal("24000"),),
        )

    async def get_option_chain(
        self,
        symbol: str,
        *,
        expiry: date | None = None,
    ) -> OptionChainSnapshot:
        if symbol == self.failing_symbol:
            raise RuntimeError(f"simulated {symbol} failure")
        instrument = Instrument(
            symbol=symbol,
            exchange=Exchange.NSE,
            kind=InstrumentKind.INDEX,
            lot_size=50,
        )
        return OptionChainSnapshot(
            underlying=instrument,
            timestamp=datetime.now(tz=UTC),
            spot_price=Decimal("24000"),
            quotes=(
                _quote_fixture(instrument),
            ),
        )


def _quote_fixture(instrument: Instrument):
    from market_terminal.domain import OptionContract, OptionQuote, OptionType

    contract = OptionContract(
        underlying=instrument,
        expiry=date(2026, 7, 7),
        strike=Decimal("24000"),
        option_type=OptionType.CALL,
        lot_size=instrument.lot_size,
    )
    return OptionQuote(
        contract=contract,
        timestamp=datetime.now(tz=UTC),
        last_price=Decimal("100"),
        bid=Decimal("99"),
        ask=Decimal("101"),
        volume=1000,
        open_interest=5000,
        implied_volatility=Decimal("12"),
    )

