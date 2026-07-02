"""Indian market-session clock for live dashboards and simulators."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from enum import StrEnum
from zoneinfo import ZoneInfo

INDIA_TZ = ZoneInfo("Asia/Kolkata")
NORMAL_OPEN = time(9, 15)
NORMAL_CLOSE = time(15, 30)
TRADE_MODIFICATION_END = time(16, 15)


class MarketPhase(StrEnum):
    PRE_MARKET = "PRE_MARKET"
    OPEN = "OPEN"
    POST_MARKET = "POST_MARKET"
    CLOSED = "CLOSED"
    WEEKEND = "WEEKEND"


@dataclass(frozen=True, slots=True)
class MarketSessionSnapshot:
    """Current market-session state in India time."""

    phase: MarketPhase
    is_live: bool
    now: datetime
    market_open: datetime
    market_close: datetime
    trade_modification_end: datetime
    next_event: str
    next_event_at: datetime
    seconds_to_next_event: int
    progress_pct: float
    message: str

    def as_dict(self) -> dict[str, object]:
        return {
            "phase": self.phase.value,
            "is_live": self.is_live,
            "now": self.now.isoformat(),
            "market_open": self.market_open.isoformat(),
            "market_close": self.market_close.isoformat(),
            "trade_modification_end": self.trade_modification_end.isoformat(),
            "next_event": self.next_event,
            "next_event_at": self.next_event_at.isoformat(),
            "seconds_to_next_event": self.seconds_to_next_event,
            "progress_pct": round(self.progress_pct, 2),
            "message": self.message,
        }


class MarketSessionClock:
    """Session clock for the normal Indian equity-derivatives market."""

    def snapshot(self, now: datetime | None = None) -> MarketSessionSnapshot:
        current = (now or datetime.now(tz=INDIA_TZ)).astimezone(INDIA_TZ)
        session_date = current.date()
        market_open = datetime.combine(session_date, NORMAL_OPEN, tzinfo=INDIA_TZ)
        market_close = datetime.combine(session_date, NORMAL_CLOSE, tzinfo=INDIA_TZ)
        modification_end = datetime.combine(session_date, TRADE_MODIFICATION_END, tzinfo=INDIA_TZ)

        if current.weekday() >= 5:
            next_open = _next_weekday_open(current)
            return _snapshot(
                phase=MarketPhase.WEEKEND,
                current=current,
                market_open=market_open,
                market_close=market_close,
                modification_end=modification_end,
                next_event="MARKET_OPEN",
                next_event_at=next_open,
                progress_pct=0,
                message="Market is closed for the weekend. Simulator uses last available ticks.",
            )
        if current < market_open:
            return _snapshot(
                phase=MarketPhase.PRE_MARKET,
                current=current,
                market_open=market_open,
                market_close=market_close,
                modification_end=modification_end,
                next_event="MARKET_OPEN",
                next_event_at=market_open,
                progress_pct=0,
                message="Pre-market. Live simulation starts at 09:15 IST.",
            )
        if market_open <= current <= market_close:
            total_seconds = (market_close - market_open).total_seconds()
            elapsed_seconds = (current - market_open).total_seconds()
            return _snapshot(
                phase=MarketPhase.OPEN,
                current=current,
                market_open=market_open,
                market_close=market_close,
                modification_end=modification_end,
                next_event="MARKET_CLOSE",
                next_event_at=market_close,
                progress_pct=elapsed_seconds / total_seconds * 100,
                message=(
                    "Market is live. Recommendations and simulator are updating "
                    "from exchange ticks."
                ),
            )
        if market_close < current <= modification_end:
            return _snapshot(
                phase=MarketPhase.POST_MARKET,
                current=current,
                market_open=market_open,
                market_close=market_close,
                modification_end=modification_end,
                next_event="TRADE_MODIFICATION_END",
                next_event_at=modification_end,
                progress_pct=100,
                message="Normal trading is closed. Simulator uses the last exchange snapshot.",
            )

        next_open = _next_weekday_open(current)
        return _snapshot(
            phase=MarketPhase.CLOSED,
            current=current,
            market_open=market_open,
            market_close=market_close,
            modification_end=modification_end,
            next_event="MARKET_OPEN",
            next_event_at=next_open,
            progress_pct=100,
            message="Market is closed. Live simulation resumes next trading session.",
        )


def _snapshot(
    *,
    phase: MarketPhase,
    current: datetime,
    market_open: datetime,
    market_close: datetime,
    modification_end: datetime,
    next_event: str,
    next_event_at: datetime,
    progress_pct: float,
    message: str,
) -> MarketSessionSnapshot:
    return MarketSessionSnapshot(
        phase=phase,
        is_live=phase is MarketPhase.OPEN,
        now=current,
        market_open=market_open,
        market_close=market_close,
        trade_modification_end=modification_end,
        next_event=next_event,
        next_event_at=next_event_at,
        seconds_to_next_event=max(int((next_event_at - current).total_seconds()), 0),
        progress_pct=max(min(progress_pct, 100), 0),
        message=message,
    )


def _next_weekday_open(current: datetime) -> datetime:
    candidate_date = current.date()
    while True:
        candidate_date += timedelta(days=1)
        if candidate_date.weekday() < 5:
            return datetime.combine(candidate_date, NORMAL_OPEN, tzinfo=INDIA_TZ)
