"""Market instruments, option contracts, and option-chain snapshots."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from market_terminal.core.exceptions import DomainValidationError
from market_terminal.domain.enums import Exchange, InstrumentKind, OptionType
from market_terminal.domain.value_objects import non_negative_decimal, positive_decimal


@dataclass(frozen=True, slots=True)
class Instrument:
    """Tradable underlying instrument."""

    symbol: str
    exchange: Exchange
    kind: InstrumentKind
    lot_size: int

    def __post_init__(self) -> None:
        symbol = self.symbol.strip().upper()
        if not symbol:
            raise DomainValidationError("Instrument symbol cannot be empty.")
        if self.lot_size <= 0:
            raise DomainValidationError("Instrument lot size must be greater than zero.")
        object.__setattr__(self, "symbol", symbol)


@dataclass(frozen=True, slots=True)
class OptionContract:
    """Exchange option contract for an underlying instrument."""

    underlying: Instrument
    expiry: date
    strike: Decimal
    option_type: OptionType
    lot_size: int

    def __post_init__(self) -> None:
        strike = positive_decimal(self.strike, "strike")
        if self.lot_size <= 0:
            raise DomainValidationError("Option lot size must be greater than zero.")
        object.__setattr__(self, "strike", strike)

    @property
    def trading_symbol(self) -> str:
        strike = format(self.strike.quantize(Decimal("0.01")).normalize(), "f")
        return f"{self.underlying.symbol}-{self.expiry:%Y%m%d}-{strike}-{self.option_type.value}"


@dataclass(frozen=True, slots=True)
class OptionQuote:
    """Normalized option quote from an exchange data source."""

    contract: OptionContract
    timestamp: datetime
    last_price: Decimal
    bid: Decimal
    ask: Decimal
    volume: int
    open_interest: int
    implied_volatility: Decimal

    def __post_init__(self) -> None:
        last_price = non_negative_decimal(self.last_price, "last_price")
        bid = non_negative_decimal(self.bid, "bid")
        ask = non_negative_decimal(self.ask, "ask")
        implied_volatility = non_negative_decimal(self.implied_volatility, "implied_volatility")
        if ask > 0 and bid > 0 and ask < bid:
            raise DomainValidationError("Ask price cannot be below bid price.")
        if self.volume < 0:
            raise DomainValidationError("Volume cannot be negative.")
        if self.open_interest < 0:
            raise DomainValidationError("Open interest cannot be negative.")
        object.__setattr__(self, "last_price", last_price)
        object.__setattr__(self, "bid", bid)
        object.__setattr__(self, "ask", ask)
        object.__setattr__(self, "implied_volatility", implied_volatility)

    @property
    def mid_price(self) -> Decimal:
        return (self.bid + self.ask) / Decimal("2")


@dataclass(frozen=True, slots=True)
class OptionChainSnapshot:
    """Point-in-time option chain for one underlying."""

    underlying: Instrument
    timestamp: datetime
    spot_price: Decimal
    quotes: tuple[OptionQuote, ...]

    def __post_init__(self) -> None:
        spot_price = positive_decimal(self.spot_price, "spot_price")
        if not self.quotes:
            raise DomainValidationError("Option-chain snapshot must contain at least one quote.")
        for quote in self.quotes:
            if quote.contract.underlying != self.underlying:
                raise DomainValidationError(
                    "All option quotes must belong to the snapshot underlying."
                )
        object.__setattr__(self, "spot_price", spot_price)

    @property
    def calls(self) -> tuple[OptionQuote, ...]:
        return tuple(
            quote for quote in self.quotes if quote.contract.option_type is OptionType.CALL
        )

    @property
    def puts(self) -> tuple[OptionQuote, ...]:
        return tuple(quote for quote in self.quotes if quote.contract.option_type is OptionType.PUT)

    def quotes_by_strike(self) -> dict[Decimal, tuple[OptionQuote, ...]]:
        grouped: dict[Decimal, list[OptionQuote]] = defaultdict(list)
        for quote in self.quotes:
            grouped[quote.contract.strike].append(quote)
        return {strike: tuple(strike_quotes) for strike, strike_quotes in grouped.items()}


@dataclass(frozen=True, slots=True)
class OptionChainMetadata:
    """Available expiries, strikes, and spot reference for an option-chain symbol."""

    underlying: Instrument
    expiries: tuple[date, ...]
    strikes: tuple[Decimal, ...]
    spot_price: Decimal | None = None

    def __post_init__(self) -> None:
        if not self.expiries:
            raise DomainValidationError("Option-chain metadata must contain at least one expiry.")
        if not self.strikes:
            raise DomainValidationError("Option-chain metadata must contain at least one strike.")
        strikes = tuple(positive_decimal(strike, "strike") for strike in self.strikes)
        spot_price = (
            None
            if self.spot_price is None
            else positive_decimal(self.spot_price, "spot_price")
        )
        object.__setattr__(self, "expiries", tuple(sorted(set(self.expiries))))
        object.__setattr__(self, "strikes", tuple(sorted(set(strikes))))
        object.__setattr__(self, "spot_price", spot_price)
