"""Shared exception hierarchy for the trading terminal."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


class MarketTerminalError(Exception):
    """Base exception that carries operator-friendly diagnostic details."""

    def __init__(self, message: str, *, details: Mapping[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = dict(details or {})


class ConfigurationError(MarketTerminalError):
    """Raised when runtime configuration is missing or invalid."""


class DomainValidationError(MarketTerminalError, ValueError):
    """Raised when a domain object violates a trading invariant."""


class MarketDataError(MarketTerminalError):
    """Raised when market data cannot be loaded or normalized safely."""


class RecommendationError(MarketTerminalError):
    """Raised when a recommendation cannot be generated or validated."""

