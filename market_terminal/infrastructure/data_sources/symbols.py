"""Instrument registry and exchange routing for derivatives symbols."""

from __future__ import annotations

from collections.abc import Mapping

from market_terminal.core.exceptions import MarketDataError
from market_terminal.domain import Exchange, Instrument, InstrumentKind
from market_terminal.infrastructure.data_sources.normalization import normalized_symbol

NSE_INDEX_SYMBOLS = frozenset({"NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "NIFTYNXT50"})
BSE_INDEX_SYMBOLS = frozenset({"SENSEX", "BANKEX"})
BSE_INDEX_SCRIP_CODES: Mapping[str, str] = {
    "SENSEX": "1",
    "BANKEX": "12",
}


def exchange_for_symbol(symbol: str) -> Exchange:
    normalized = normalized_symbol(symbol)
    if normalized in BSE_INDEX_SYMBOLS:
        return Exchange.BSE
    return Exchange.NSE


def bse_scrip_code(symbol: str) -> str:
    normalized = normalized_symbol(symbol)
    try:
        return BSE_INDEX_SCRIP_CODES[normalized]
    except KeyError as exc:
        raise MarketDataError(
            "BSE option-chain symbol is not supported by the live adapter.",
            details={"symbol": normalized, "supported": sorted(BSE_INDEX_SCRIP_CODES)},
        ) from exc


def build_instrument(
    symbol: str,
    *,
    lot_sizes: Mapping[str, int],
    default_lot_size: int,
) -> Instrument:
    normalized = normalized_symbol(symbol)
    exchange = exchange_for_symbol(normalized)
    kind = (
        InstrumentKind.INDEX
        if normalized in NSE_INDEX_SYMBOLS or normalized in BSE_INDEX_SYMBOLS
        else InstrumentKind.STOCK
    )
    lot_size = lot_sizes.get(normalized, default_lot_size)
    return Instrument(symbol=normalized, exchange=exchange, kind=kind, lot_size=lot_size)

