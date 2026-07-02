"""Technical indicators for OHLCV candle series."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import SupportsFloat

import pandas as pd  # type: ignore[import-untyped]

from market_terminal.core.exceptions import DomainValidationError


@dataclass(frozen=True, slots=True)
class Candle:
    """OHLCV candle used by technical-analysis and backtesting modules."""

    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int

    def __post_init__(self) -> None:
        if self.high < self.low:
            raise DomainValidationError("Candle high cannot be below low.")
        if min(self.open, self.high, self.low, self.close) <= 0:
            raise DomainValidationError("Candle prices must be positive.")
        if self.volume < 0:
            raise DomainValidationError("Candle volume cannot be negative.")


@dataclass(frozen=True, slots=True)
class IndicatorSnapshot:
    """Latest technical-indicator state for one candle series."""

    ema_fast: Decimal
    ema_slow: Decimal
    vwap: Decimal
    rsi: Decimal
    macd: Decimal
    macd_signal: Decimal
    adx: Decimal
    atr: Decimal
    supertrend: Decimal
    supertrend_direction: str
    bollinger_upper: Decimal
    bollinger_middle: Decimal
    bollinger_lower: Decimal
    volume_profile: tuple[tuple[Decimal, int], ...]
    trend: str

    def as_dict(self) -> dict[str, object]:
        return {
            "ema_fast": str(self.ema_fast),
            "ema_slow": str(self.ema_slow),
            "vwap": str(self.vwap),
            "rsi": str(self.rsi),
            "macd": str(self.macd),
            "macd_signal": str(self.macd_signal),
            "adx": str(self.adx),
            "atr": str(self.atr),
            "supertrend": str(self.supertrend),
            "supertrend_direction": self.supertrend_direction,
            "bollinger_upper": str(self.bollinger_upper),
            "bollinger_middle": str(self.bollinger_middle),
            "bollinger_lower": str(self.bollinger_lower),
            "volume_profile": [(str(price), volume) for price, volume in self.volume_profile],
            "trend": self.trend,
        }


class TechnicalIndicatorEngine:
    """Compute core technical indicators using pandas/numpy primitives."""

    def analyze(self, candles: tuple[Candle, ...]) -> IndicatorSnapshot:
        if len(candles) < 30:
            raise DomainValidationError("At least 30 candles are required for indicator analysis.")
        frame = _candles_to_frame(candles)
        close = frame["close"]
        high = frame["high"]
        low = frame["low"]
        volume = frame["volume"]
        ema_fast = close.ewm(span=9, adjust=False).mean()
        ema_slow = close.ewm(span=21, adjust=False).mean()
        typical_price = (high + low + close) / 3
        vwap = (typical_price * volume).cumsum() / volume.replace(0, pd.NA).cumsum()
        rsi = _rsi(close)
        macd = close.ewm(span=12, adjust=False).mean() - close.ewm(span=26, adjust=False).mean()
        macd_signal = macd.ewm(span=9, adjust=False).mean()
        atr = _atr(frame)
        adx = _adx(frame, atr)
        supertrend, supertrend_direction = _supertrend(frame, atr)
        boll_middle = close.rolling(20).mean()
        boll_std = close.rolling(20).std(ddof=0)
        boll_upper = boll_middle + 2 * boll_std
        boll_lower = boll_middle - 2 * boll_std
        volume_profile = _volume_profile(frame)
        trend = _technical_trend(
            ema_fast=float(ema_fast.iloc[-1]),
            ema_slow=float(ema_slow.iloc[-1]),
            rsi=float(rsi.iloc[-1]),
            macd=float(macd.iloc[-1]),
            macd_signal=float(macd_signal.iloc[-1]),
            supertrend_direction=supertrend_direction,
        )
        return IndicatorSnapshot(
            ema_fast=_decimal(ema_fast.iloc[-1]),
            ema_slow=_decimal(ema_slow.iloc[-1]),
            vwap=_decimal(vwap.ffill().iloc[-1]),
            rsi=_decimal(rsi.iloc[-1]),
            macd=_decimal(macd.iloc[-1]),
            macd_signal=_decimal(macd_signal.iloc[-1]),
            adx=_decimal(adx.iloc[-1]),
            atr=_decimal(atr.iloc[-1]),
            supertrend=_decimal(supertrend.iloc[-1]),
            supertrend_direction=supertrend_direction,
            bollinger_upper=_decimal(boll_upper.iloc[-1]),
            bollinger_middle=_decimal(boll_middle.iloc[-1]),
            bollinger_lower=_decimal(boll_lower.iloc[-1]),
            volume_profile=volume_profile,
            trend=trend,
        )


def _candles_to_frame(candles: tuple[Candle, ...]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "timestamp": [candle.timestamp for candle in candles],
            "open": [float(candle.open) for candle in candles],
            "high": [float(candle.high) for candle in candles],
            "low": [float(candle.low) for candle in candles],
            "close": [float(candle.close) for candle in candles],
            "volume": [candle.volume for candle in candles],
        }
    )


def _rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False).mean()
    rs = gain / loss.replace(0, pd.NA)
    return (100 - (100 / (1 + rs))).fillna(50)


def _atr(frame: pd.DataFrame, period: int = 14) -> pd.Series:
    previous_close = frame["close"].shift(1)
    tr = pd.concat(
        [
            frame["high"] - frame["low"],
            (frame["high"] - previous_close).abs(),
            (frame["low"] - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1 / period, adjust=False).mean()


def _adx(frame: pd.DataFrame, atr: pd.Series, period: int = 14) -> pd.Series:
    up_move = frame["high"].diff()
    down_move = -frame["low"].diff()
    plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0)
    minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0)
    plus_di = 100 * plus_dm.ewm(alpha=1 / period, adjust=False).mean() / atr.replace(0, pd.NA)
    minus_di = 100 * minus_dm.ewm(alpha=1 / period, adjust=False).mean() / atr.replace(0, pd.NA)
    dx = (100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, pd.NA)).fillna(0)
    return dx.ewm(alpha=1 / period, adjust=False).mean()


def _supertrend(
    frame: pd.DataFrame,
    atr: pd.Series,
    multiplier: float = 3.0,
) -> tuple[pd.Series, str]:
    hl2 = (frame["high"] + frame["low"]) / 2
    upper_band = hl2 + multiplier * atr
    lower_band = hl2 - multiplier * atr
    supertrend = pd.Series(index=frame.index, dtype=float)
    direction = "BULLISH"
    supertrend.iloc[0] = lower_band.iloc[0]
    for index in range(1, len(frame)):
        close = frame["close"].iloc[index]
        previous = supertrend.iloc[index - 1]
        if close > previous:
            direction = "BULLISH"
            supertrend.iloc[index] = max(lower_band.iloc[index], previous)
        else:
            direction = "BEARISH"
            supertrend.iloc[index] = min(upper_band.iloc[index], previous)
    return supertrend.ffill(), direction


def _volume_profile(frame: pd.DataFrame, bins: int = 10) -> tuple[tuple[Decimal, int], ...]:
    prices = (frame["high"] + frame["low"] + frame["close"]) / 3
    cut = pd.cut(prices, bins=bins, duplicates="drop")
    grouped = frame.groupby(cut, observed=True)["volume"].sum()
    levels: list[tuple[Decimal, int]] = []
    for interval, volume in grouped.items():
        midpoint = (float(interval.left) + float(interval.right)) / 2
        levels.append((_decimal(midpoint), int(volume)))
    return tuple(sorted(levels, key=lambda item: item[1], reverse=True)[:5])


def _technical_trend(
    *,
    ema_fast: float,
    ema_slow: float,
    rsi: float,
    macd: float,
    macd_signal: float,
    supertrend_direction: str,
) -> str:
    bullish_votes = sum(
        [
            ema_fast > ema_slow,
            rsi > 55,
            macd > macd_signal,
            supertrend_direction == "BULLISH",
        ]
    )
    bearish_votes = sum(
        [
            ema_fast < ema_slow,
            rsi < 45,
            macd < macd_signal,
            supertrend_direction == "BEARISH",
        ]
    )
    if bullish_votes >= 3:
        return "BULLISH"
    if bearish_votes >= 3:
        return "BEARISH"
    return "SIDEWAYS"


def _decimal(value: SupportsFloat) -> Decimal:
    return Decimal(str(float(value))).quantize(Decimal("0.01"))
