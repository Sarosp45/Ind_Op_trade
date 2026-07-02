"""Small validated value objects used by the domain layer."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

from market_terminal.core.exceptions import DomainValidationError


def decimal_value(value: Any, field_name: str) -> Decimal:
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, TypeError) as exc:
        raise DomainValidationError(
            "Expected a decimal value.",
            details={"field": field_name},
        ) from exc
    if not parsed.is_finite():
        raise DomainValidationError("Decimal value must be finite.", details={"field": field_name})
    return parsed


def positive_decimal(value: Any, field_name: str) -> Decimal:
    parsed = decimal_value(value, field_name)
    if parsed <= 0:
        raise DomainValidationError(
            "Value must be greater than zero.",
            details={"field": field_name},
        )
    return parsed


def non_negative_decimal(value: Any, field_name: str) -> Decimal:
    parsed = decimal_value(value, field_name)
    if parsed < 0:
        raise DomainValidationError("Value cannot be negative.", details={"field": field_name})
    return parsed


@dataclass(frozen=True, slots=True)
class Percentage:
    """A percentage constrained to the inclusive range 0..100."""

    value: Decimal

    def __post_init__(self) -> None:
        parsed = decimal_value(self.value, "percentage")
        if parsed < 0 or parsed > 100:
            raise DomainValidationError("Percentage must be between 0 and 100.")
        object.__setattr__(self, "value", parsed)

    @classmethod
    def from_value(cls, value: Any) -> Percentage:
        return cls(decimal_value(value, "percentage"))

    def as_fraction(self) -> Decimal:
        return self.value / Decimal("100")

    def __str__(self) -> str:
        return f"{self.value.normalize()}%"


@dataclass(frozen=True, slots=True)
class SignalScore:
    """Directional score constrained to the inclusive range -100..100."""

    value: Decimal

    def __post_init__(self) -> None:
        parsed = decimal_value(self.value, "signal_score")
        if parsed < -100 or parsed > 100:
            raise DomainValidationError("Signal score must be between -100 and 100.")
        object.__setattr__(self, "value", parsed)

    @classmethod
    def from_value(cls, value: Any) -> SignalScore:
        return cls(decimal_value(value, "signal_score"))

    def __str__(self) -> str:
        return str(self.value.normalize())
