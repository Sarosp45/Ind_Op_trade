"""Normalization helpers for exchange payloads."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from zoneinfo import ZoneInfo

from market_terminal.core.exceptions import MarketDataError

INDIA_TZ = ZoneInfo("Asia/Kolkata")
NULL_MARKERS = {"", "-", "--", "NA", "N/A", "NULL", "NONE", "NAN"}
DATE_FORMATS = (
    "%d-%b-%Y",
    "%d-%B-%Y",
    "%d %b %Y",
    "%d %B %Y",
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%Y-%m-%d",
)
DATETIME_FORMATS = (
    "%d-%b-%Y %H:%M:%S",
    "%d-%b-%Y %H:%M",
    "%d %b %Y %H:%M:%S",
    "%d %b %Y %H:%M",
    "%d-%m-%Y %H:%M:%S",
    "%d/%m/%Y %H:%M:%S",
    "%Y-%m-%d %H:%M:%S",
)


def normalized_symbol(symbol: str) -> str:
    parsed = symbol.strip().upper()
    if not parsed:
        raise MarketDataError("Market-data symbol cannot be empty.")
    return parsed


def decimal_from_exchange(
    value: Any,
    field_name: str,
    *,
    default: Decimal | None = None,
) -> Decimal:
    if value is None:
        if default is not None:
            return default
        raise MarketDataError("Exchange field is missing.", details={"field": field_name})

    cleaned = str(value).strip().replace(",", "").replace("%", "")
    if cleaned.upper() in NULL_MARKERS:
        if default is not None:
            return default
        raise MarketDataError("Exchange field is empty.", details={"field": field_name})

    try:
        parsed = Decimal(cleaned)
    except InvalidOperation as exc:
        raise MarketDataError(
            "Exchange field is not a decimal.",
            details={"field": field_name, "value": value},
        ) from exc
    if not parsed.is_finite():
        raise MarketDataError("Exchange decimal is not finite.", details={"field": field_name})
    return parsed


def int_from_exchange(value: Any, field_name: str, *, default: int = 0) -> int:
    parsed = decimal_from_exchange(value, field_name, default=Decimal(default))
    return int(parsed)


def date_from_exchange(value: Any, field_name: str) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    cleaned = str(value).strip().replace(",", "")
    if cleaned.upper() in NULL_MARKERS:
        raise MarketDataError("Exchange date is empty.", details={"field": field_name})
    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(cleaned, date_format).date()
        except ValueError:
            continue
    raise MarketDataError(
        "Exchange date format is unsupported.",
        details={"field": field_name, "value": value},
    )


def timestamp_from_exchange(value: Any, *, fallback: datetime | None = None) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=INDIA_TZ)
    if value is None:
        return fallback or datetime.now(tz=UTC)

    cleaned = (
        str(value)
        .strip()
        .replace("IST", "")
        .replace("As on", "")
        .replace("|", " ")
        .replace(",", "")
    )
    cleaned = " ".join(cleaned.split())
    if cleaned.upper() in NULL_MARKERS:
        return fallback or datetime.now(tz=UTC)

    for datetime_format in DATETIME_FORMATS:
        try:
            return datetime.strptime(cleaned, datetime_format).replace(tzinfo=INDIA_TZ)
        except ValueError:
            continue
    return fallback or datetime.now(tz=UTC)


def nse_expiry_param(expiry: date) -> str:
    return expiry.strftime("%d-%b-%Y")


def bse_expiry_param(expiry: date) -> str:
    return expiry.strftime("%d %b %Y")
