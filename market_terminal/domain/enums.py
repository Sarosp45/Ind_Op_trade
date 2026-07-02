"""Domain enumerations for Indian options markets."""

from __future__ import annotations

from enum import StrEnum


class Exchange(StrEnum):
    NSE = "NSE"
    BSE = "BSE"


class InstrumentKind(StrEnum):
    INDEX = "INDEX"
    STOCK = "STOCK"


class OptionType(StrEnum):
    CALL = "CE"
    PUT = "PE"


class TradePremiumSide(StrEnum):
    LONG_PREMIUM = "LONG_PREMIUM"
    SHORT_PREMIUM = "SHORT_PREMIUM"
    FLAT = "FLAT"


class TradeAction(StrEnum):
    BUY_CE = "BUY CE"
    BUY_PE = "BUY PE"
    SELL_CE = "SELL CE"
    SELL_PE = "SELL PE"
    NO_TRADE = "NO TRADE"

    @property
    def is_trade(self) -> bool:
        return self is not TradeAction.NO_TRADE

    @property
    def option_type(self) -> OptionType | None:
        if self in {TradeAction.BUY_CE, TradeAction.SELL_CE}:
            return OptionType.CALL
        if self in {TradeAction.BUY_PE, TradeAction.SELL_PE}:
            return OptionType.PUT
        return None

    @property
    def premium_side(self) -> TradePremiumSide:
        if self in {TradeAction.BUY_CE, TradeAction.BUY_PE}:
            return TradePremiumSide.LONG_PREMIUM
        if self in {TradeAction.SELL_CE, TradeAction.SELL_PE}:
            return TradePremiumSide.SHORT_PREMIUM
        return TradePremiumSide.FLAT

    @property
    def underlying_bias(self) -> str:
        if self in {TradeAction.BUY_CE, TradeAction.SELL_PE}:
            return "BULLISH"
        if self in {TradeAction.BUY_PE, TradeAction.SELL_CE}:
            return "BEARISH"
        return "NEUTRAL"


class MarketIndex(StrEnum):
    NIFTY = "NIFTY"
    BANKNIFTY = "BANKNIFTY"
    FINNIFTY = "FINNIFTY"
    MIDCPNIFTY = "MIDCPNIFTY"
    SENSEX = "SENSEX"
    BANKEX = "BANKEX"

    @property
    def exchange(self) -> Exchange:
        return INDEX_EXCHANGES[self]

    @property
    def instrument_kind(self) -> InstrumentKind:
        return InstrumentKind.INDEX


INDEX_EXCHANGES: dict[MarketIndex, Exchange] = {
    MarketIndex.NIFTY: Exchange.NSE,
    MarketIndex.BANKNIFTY: Exchange.NSE,
    MarketIndex.FINNIFTY: Exchange.NSE,
    MarketIndex.MIDCPNIFTY: Exchange.NSE,
    MarketIndex.SENSEX: Exchange.BSE,
    MarketIndex.BANKEX: Exchange.BSE,
}

DEFAULT_DASHBOARD_INDICES: tuple[MarketIndex, ...] = (
    MarketIndex.NIFTY,
    MarketIndex.SENSEX,
    MarketIndex.BANKNIFTY,
    MarketIndex.BANKEX,
)
