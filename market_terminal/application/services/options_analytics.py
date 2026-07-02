"""Option-chain analytics, Greeks, and market-structure signals."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime, time
from decimal import Decimal
from math import erf, exp, log, pi, sqrt
from statistics import median
from zoneinfo import ZoneInfo

from market_terminal.domain import OptionChainSnapshot, OptionQuote, OptionType

INDIA_TZ = ZoneInfo("Asia/Kolkata")
SECONDS_PER_YEAR = Decimal("31557600")


@dataclass(frozen=True, slots=True)
class OptionGreek:
    """Black-Scholes Greeks for one option quote."""

    contract: str
    delta: Decimal
    gamma: Decimal
    theta: Decimal
    vega: Decimal
    rho: Decimal


@dataclass(frozen=True, slots=True)
class StrikeAnalytics:
    """Aggregated option-chain state at one strike."""

    strike: Decimal
    call_oi: int
    put_oi: int
    call_volume: int
    put_volume: int
    call_iv: Decimal
    put_iv: Decimal

    @property
    def total_oi(self) -> int:
        return self.call_oi + self.put_oi

    @property
    def total_volume(self) -> int:
        return self.call_volume + self.put_volume


@dataclass(frozen=True, slots=True)
class ChainAnalytics:
    """Normalized analytics consumed by recommendation, UI, and alerts."""

    symbol: str
    timestamp: datetime
    spot_price: Decimal
    total_call_oi: int
    total_put_oi: int
    total_call_volume: int
    total_put_volume: int
    pcr_oi: Decimal
    pcr_volume: Decimal
    max_pain: Decimal
    atm_strike: Decimal
    atm_iv: Decimal
    iv_rank: Decimal
    iv_percentile: Decimal
    support_levels: tuple[Decimal, ...]
    resistance_levels: tuple[Decimal, ...]
    bullish_score: Decimal
    bearish_score: Decimal
    trend: str
    smart_money_signal: str
    greeks: tuple[OptionGreek, ...]
    strikes: tuple[StrikeAnalytics, ...]
    key_observations: tuple[str, ...]

    def as_dict(self) -> dict[str, object]:
        return {
            "symbol": self.symbol,
            "timestamp": self.timestamp.isoformat(),
            "spot_price": str(self.spot_price),
            "total_call_oi": self.total_call_oi,
            "total_put_oi": self.total_put_oi,
            "total_call_volume": self.total_call_volume,
            "total_put_volume": self.total_put_volume,
            "pcr_oi": str(self.pcr_oi),
            "pcr_volume": str(self.pcr_volume),
            "max_pain": str(self.max_pain),
            "atm_strike": str(self.atm_strike),
            "atm_iv": str(self.atm_iv),
            "iv_rank": str(self.iv_rank),
            "iv_percentile": str(self.iv_percentile),
            "support_levels": [str(level) for level in self.support_levels],
            "resistance_levels": [str(level) for level in self.resistance_levels],
            "bullish_score": str(self.bullish_score),
            "bearish_score": str(self.bearish_score),
            "trend": self.trend,
            "smart_money_signal": self.smart_money_signal,
            "key_observations": list(self.key_observations),
        }


class OptionsAnalyticsEngine:
    """Compute production-safe deterministic analytics from option-chain snapshots."""

    def __init__(
        self,
        *,
        risk_free_rate: Decimal = Decimal("0.065"),
        dividend_yield: Decimal = Decimal("0"),
    ) -> None:
        self._risk_free_rate = risk_free_rate
        self._dividend_yield = dividend_yield

    def analyze(self, snapshot: OptionChainSnapshot) -> ChainAnalytics:
        strikes = tuple(sorted((_strike_analytics(snapshot)), key=lambda row: row.strike))
        total_call_oi = sum(row.call_oi for row in strikes)
        total_put_oi = sum(row.put_oi for row in strikes)
        total_call_volume = sum(row.call_volume for row in strikes)
        total_put_volume = sum(row.put_volume for row in strikes)
        pcr_oi = _ratio(total_put_oi, total_call_oi)
        pcr_volume = _ratio(total_put_volume, total_call_volume)
        atm_strike = min(strikes, key=lambda row: abs(row.strike - snapshot.spot_price)).strike
        iv_values = tuple(
            quote.implied_volatility for quote in snapshot.quotes if quote.implied_volatility > 0
        )
        atm_iv = _atm_iv(snapshot, atm_strike, iv_values)
        iv_rank = _iv_rank(atm_iv, iv_values)
        iv_percentile = _iv_percentile(atm_iv, iv_values)
        max_pain = _max_pain(strikes)
        support_levels = _top_levels(
            (row for row in strikes if row.strike <= snapshot.spot_price),
            key=lambda row: row.put_oi,
        )
        resistance_levels = _top_levels(
            (row for row in strikes if row.strike >= snapshot.spot_price),
            key=lambda row: row.call_oi,
        )
        bullish_score, bearish_score = _directional_scores(
            snapshot=snapshot,
            pcr_oi=pcr_oi,
            pcr_volume=pcr_volume,
            max_pain=max_pain,
            support_levels=support_levels,
            resistance_levels=resistance_levels,
        )
        trend = _trend_label(bullish_score, bearish_score)
        smart_money_signal = _smart_money_signal(
            total_call_oi=total_call_oi,
            total_put_oi=total_put_oi,
            total_call_volume=total_call_volume,
            total_put_volume=total_put_volume,
        )
        greeks = tuple(
            self._greeks_for_quote(snapshot, quote, iv_values) for quote in snapshot.quotes
        )
        observations = _observations(
            pcr_oi=pcr_oi,
            pcr_volume=pcr_volume,
            max_pain=max_pain,
            spot=snapshot.spot_price,
            trend=trend,
            iv_rank=iv_rank,
        )

        return ChainAnalytics(
            symbol=snapshot.underlying.symbol,
            timestamp=snapshot.timestamp,
            spot_price=snapshot.spot_price,
            total_call_oi=total_call_oi,
            total_put_oi=total_put_oi,
            total_call_volume=total_call_volume,
            total_put_volume=total_put_volume,
            pcr_oi=pcr_oi,
            pcr_volume=pcr_volume,
            max_pain=max_pain,
            atm_strike=atm_strike,
            atm_iv=atm_iv,
            iv_rank=iv_rank,
            iv_percentile=iv_percentile,
            support_levels=support_levels,
            resistance_levels=resistance_levels,
            bullish_score=bullish_score,
            bearish_score=bearish_score,
            trend=trend,
            smart_money_signal=smart_money_signal,
            greeks=greeks,
            strikes=strikes,
            key_observations=observations,
        )

    def _greeks_for_quote(
        self,
        snapshot: OptionChainSnapshot,
        quote: OptionQuote,
        iv_values: tuple[Decimal, ...],
    ) -> OptionGreek:
        sigma = quote.implied_volatility / Decimal("100")
        if sigma <= 0:
            sigma = (median(iv_values) / Decimal("100")) if iv_values else Decimal("0.15")
        expiry = datetime.combine(quote.contract.expiry, time(15, 30), tzinfo=INDIA_TZ)
        seconds_to_expiry = Decimal(
            max((expiry - snapshot.timestamp.astimezone(INDIA_TZ)).total_seconds(), 3600)
        )
        years = seconds_to_expiry / SECONDS_PER_YEAR
        return _black_scholes_greeks(
            contract=quote.contract.trading_symbol,
            option_type=quote.contract.option_type,
            spot=snapshot.spot_price,
            strike=quote.contract.strike,
            years=years,
            volatility=sigma,
            risk_free_rate=self._risk_free_rate,
            dividend_yield=self._dividend_yield,
        )


def _strike_analytics(snapshot: OptionChainSnapshot) -> tuple[StrikeAnalytics, ...]:
    rows: list[StrikeAnalytics] = []
    for strike, quotes in snapshot.quotes_by_strike().items():
        calls = [quote for quote in quotes if quote.contract.option_type is OptionType.CALL]
        puts = [quote for quote in quotes if quote.contract.option_type is OptionType.PUT]
        rows.append(
            StrikeAnalytics(
                strike=strike,
                call_oi=sum(quote.open_interest for quote in calls),
                put_oi=sum(quote.open_interest for quote in puts),
                call_volume=sum(quote.volume for quote in calls),
                put_volume=sum(quote.volume for quote in puts),
                call_iv=_mean_decimal(tuple(quote.implied_volatility for quote in calls)),
                put_iv=_mean_decimal(tuple(quote.implied_volatility for quote in puts)),
            )
        )
    return tuple(rows)


def _max_pain(strikes: tuple[StrikeAnalytics, ...]) -> Decimal:
    pain_by_strike: dict[Decimal, Decimal] = {}
    for candidate in strikes:
        pain = Decimal("0")
        for row in strikes:
            call_pain = max(candidate.strike - row.strike, Decimal("0")) * row.call_oi
            put_pain = max(row.strike - candidate.strike, Decimal("0")) * row.put_oi
            pain += call_pain + put_pain
        pain_by_strike[candidate.strike] = pain
    return min(pain_by_strike, key=lambda strike: pain_by_strike[strike])


def _black_scholes_greeks(
    *,
    contract: str,
    option_type: OptionType,
    spot: Decimal,
    strike: Decimal,
    years: Decimal,
    volatility: Decimal,
    risk_free_rate: Decimal,
    dividend_yield: Decimal,
) -> OptionGreek:
    s = float(spot)
    k = float(strike)
    t = max(float(years), 1 / 365 / 24)
    sigma = max(float(volatility), 0.0001)
    r = float(risk_free_rate)
    q = float(dividend_yield)
    d1 = (log(s / k) + (r - q + 0.5 * sigma**2) * t) / (sigma * sqrt(t))
    d2 = d1 - sigma * sqrt(t)
    pdf_d1 = exp(-0.5 * d1 * d1) / sqrt(2 * pi)
    if option_type is OptionType.CALL:
        delta = exp(-q * t) * _normal_cdf(d1)
        theta = (
            -(s * sigma * exp(-q * t) * pdf_d1) / (2 * sqrt(t))
            - r * k * exp(-r * t) * _normal_cdf(d2)
            + q * s * exp(-q * t) * _normal_cdf(d1)
        ) / 365
        rho = k * t * exp(-r * t) * _normal_cdf(d2) / 100
    else:
        delta = -exp(-q * t) * _normal_cdf(-d1)
        theta = (
            -(s * sigma * exp(-q * t) * pdf_d1) / (2 * sqrt(t))
            + r * k * exp(-r * t) * _normal_cdf(-d2)
            - q * s * exp(-q * t) * _normal_cdf(-d1)
        ) / 365
        rho = -k * t * exp(-r * t) * _normal_cdf(-d2) / 100
    gamma = exp(-q * t) * pdf_d1 / (s * sigma * sqrt(t))
    vega = s * exp(-q * t) * pdf_d1 * sqrt(t) / 100
    return OptionGreek(
        contract=contract,
        delta=_quantize(delta),
        gamma=_quantize(gamma),
        theta=_quantize(theta),
        vega=_quantize(vega),
        rho=_quantize(rho),
    )


def _directional_scores(
    *,
    snapshot: OptionChainSnapshot,
    pcr_oi: Decimal,
    pcr_volume: Decimal,
    max_pain: Decimal,
    support_levels: tuple[Decimal, ...],
    resistance_levels: tuple[Decimal, ...],
) -> tuple[Decimal, Decimal]:
    bullish = Decimal("50")
    bearish = Decimal("50")
    if pcr_oi > Decimal("1.05"):
        bullish += min((pcr_oi - Decimal("1.0")) * Decimal("18"), Decimal("18"))
    elif pcr_oi < Decimal("0.95"):
        bearish += min((Decimal("1.0") - pcr_oi) * Decimal("18"), Decimal("18"))

    if pcr_volume > Decimal("1.05"):
        bullish += min((pcr_volume - Decimal("1.0")) * Decimal("10"), Decimal("10"))
    elif pcr_volume < Decimal("0.95"):
        bearish += min((Decimal("1.0") - pcr_volume) * Decimal("10"), Decimal("10"))

    if snapshot.spot_price > max_pain:
        bullish += Decimal("8")
    elif snapshot.spot_price < max_pain:
        bearish += Decimal("8")

    if support_levels and (
        abs(snapshot.spot_price - support_levels[0]) < snapshot.spot_price * Decimal("0.01")
    ):
        bullish += Decimal("6")
    if resistance_levels and (
        abs(resistance_levels[0] - snapshot.spot_price)
        < snapshot.spot_price * Decimal("0.01")
    ):
        bearish += Decimal("6")

    return min(bullish, Decimal("100")), min(bearish, Decimal("100"))


def _observations(
    *,
    pcr_oi: Decimal,
    pcr_volume: Decimal,
    max_pain: Decimal,
    spot: Decimal,
    trend: str,
    iv_rank: Decimal,
) -> tuple[str, ...]:
    return (
        f"OI PCR is {pcr_oi}, volume PCR is {pcr_volume}.",
        f"Spot {spot} is {'above' if spot >= max_pain else 'below'} max pain {max_pain}.",
        (
            f"Session IV rank is {iv_rank}, so premium risk is "
            f"{'elevated' if iv_rank >= 60 else 'normal'}."
        ),
        f"Combined option-chain trend is {trend}.",
    )


def _smart_money_signal(
    *,
    total_call_oi: int,
    total_put_oi: int,
    total_call_volume: int,
    total_put_volume: int,
) -> str:
    oi_diff = total_put_oi - total_call_oi
    volume_diff = total_put_volume - total_call_volume
    if oi_diff > 0 and volume_diff >= 0:
        return "BULLISH_PUT_WRITING"
    if oi_diff < 0 and volume_diff <= 0:
        return "BEARISH_CALL_WRITING"
    return "MIXED"


def _trend_label(bullish: Decimal, bearish: Decimal) -> str:
    if bullish - bearish >= 8:
        return "BULLISH"
    if bearish - bullish >= 8:
        return "BEARISH"
    return "SIDEWAYS"


def _atm_iv(
    snapshot: OptionChainSnapshot,
    atm_strike: Decimal,
    iv_values: tuple[Decimal, ...],
) -> Decimal:
    atm_values = tuple(
        quote.implied_volatility
        for quote in snapshot.quotes
        if quote.contract.strike == atm_strike and quote.implied_volatility > 0
    )
    if atm_values:
        return _mean_decimal(atm_values)
    return Decimal(str(median(iv_values))).quantize(Decimal("0.01")) if iv_values else Decimal("0")


def _iv_rank(atm_iv: Decimal, values: tuple[Decimal, ...]) -> Decimal:
    if not values:
        return Decimal("0")
    min_iv = min(values)
    max_iv = max(values)
    if max_iv == min_iv:
        return Decimal("50")
    return ((atm_iv - min_iv) / (max_iv - min_iv) * Decimal("100")).quantize(Decimal("0.01"))


def _iv_percentile(atm_iv: Decimal, values: tuple[Decimal, ...]) -> Decimal:
    if not values:
        return Decimal("0")
    count = sum(1 for value in values if value <= atm_iv)
    return (Decimal(count) / Decimal(len(values)) * Decimal("100")).quantize(Decimal("0.01"))


def _top_levels(
    rows: Iterable[StrikeAnalytics],
    *,
    key: Callable[[StrikeAnalytics], int],
    limit: int = 3,
) -> tuple[Decimal, ...]:
    row_list = list(rows)
    ordered = sorted(row_list, key=key, reverse=True)[:limit]
    return tuple(row.strike for row in ordered)


def _ratio(numerator: int, denominator: int) -> Decimal:
    if denominator <= 0:
        return Decimal("0")
    return (Decimal(numerator) / Decimal(denominator)).quantize(Decimal("0.01"))


def _mean_decimal(values: tuple[Decimal, ...]) -> Decimal:
    non_zero_values = tuple(value for value in values if value > 0)
    if not non_zero_values:
        return Decimal("0")
    return (sum(non_zero_values) / Decimal(len(non_zero_values))).quantize(Decimal("0.01"))


def _normal_cdf(value: float) -> float:
    return 0.5 * (1.0 + erf(value / sqrt(2.0)))


def _quantize(value: float) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.0001"))
