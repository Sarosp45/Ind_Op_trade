from __future__ import annotations

from market_terminal.infrastructure.data_sources.normalization import timestamp_from_exchange


def test_timestamp_from_exchange_uses_india_timezone_for_exchange_strings() -> None:
    timestamp = timestamp_from_exchange("01 Jul 2026 | 15:30 IST")

    assert timestamp.isoformat() == "2026-07-01T15:30:00+05:30"

