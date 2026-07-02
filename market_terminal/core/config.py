"""Typed configuration loading with environment overrides."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

try:  # Python 3.11+; production target is Python 3.12.
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - only used by older local interpreters.
    try:
        import tomli as tomllib  # type: ignore[import-not-found,no-redef]
    except ModuleNotFoundError:  # pragma: no cover
        tomllib = None  # type: ignore[assignment]

from market_terminal.core.exceptions import ConfigurationError

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "default.toml"
SUPPORTED_DASHBOARD_SYMBOLS = {
    "NIFTY",
    "BANKNIFTY",
    "FINNIFTY",
    "MIDCPNIFTY",
    "SENSEX",
    "BANKEX",
}
VALID_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
VALID_MARKET_DATA_MODES = {"paper", "live", "replay"}


@dataclass(frozen=True, slots=True)
class ExchangeSourceSettings:
    """HTTP settings for one exchange data source."""

    base_url: str
    timeout_seconds: int
    max_retries: int
    headers: Mapping[str, str]
    paths: Mapping[str, str]

    def as_dict(self) -> dict[str, Any]:
        return {
            "base_url": self.base_url,
            "timeout_seconds": self.timeout_seconds,
            "max_retries": self.max_retries,
            "headers": dict(self.headers),
            "paths": dict(self.paths),
        }


@dataclass(frozen=True, slots=True)
class RiskSettings:
    """Capital and exposure limits used by risk-management services."""

    capital: Decimal
    max_risk_per_trade_pct: Decimal
    max_daily_loss_pct: Decimal
    max_open_positions: int
    max_lots_per_trade: int
    default_lot_size: int

    def as_dict(self) -> dict[str, str | int]:
        return {
            "capital": str(self.capital),
            "max_risk_per_trade_pct": str(self.max_risk_per_trade_pct),
            "max_daily_loss_pct": str(self.max_daily_loss_pct),
            "max_open_positions": self.max_open_positions,
            "max_lots_per_trade": self.max_lots_per_trade,
            "default_lot_size": self.default_lot_size,
        }


@dataclass(frozen=True, slots=True)
class AppSettings:
    """Resolved application settings."""

    app_name: str
    environment: str
    database_url: str
    log_level: str
    log_file: Path | None
    market_data_mode: str
    market_data_refresh_interval_seconds: int
    dashboard_symbols: tuple[str, ...]
    nse: ExchangeSourceSettings
    bse: ExchangeSourceSettings
    lot_sizes: Mapping[str, int]
    risk: RiskSettings

    def as_dict(self) -> dict[str, Any]:
        return {
            "app_name": self.app_name,
            "environment": self.environment,
            "database_url": self.database_url,
            "log_level": self.log_level,
            "log_file": str(self.log_file) if self.log_file else None,
            "market_data_mode": self.market_data_mode,
            "market_data_refresh_interval_seconds": self.market_data_refresh_interval_seconds,
            "dashboard_symbols": list(self.dashboard_symbols),
            "nse": self.nse.as_dict(),
            "bse": self.bse.as_dict(),
            "lot_sizes": dict(self.lot_sizes),
            "risk": self.risk.as_dict(),
        }


def load_settings(
    config_path: str | Path | None = None,
    env: Mapping[str, str] | None = None,
) -> AppSettings:
    """Load settings from TOML and apply supported environment overrides."""

    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    raw = _read_toml(path)
    effective_env = os.environ if env is None else env

    app = dict(_section(raw, "app"))
    database = dict(_section(raw, "database"))
    logging_config = dict(_section(raw, "logging"))
    market_data = dict(_section(raw, "market_data"))
    nse_config = dict(_section(market_data, "nse"))
    bse_config = dict(_section(market_data, "bse"))
    risk = dict(_section(raw, "risk"))

    environment = effective_env.get(
        "MARKET_TERMINAL_ENVIRONMENT", str(app.get("environment", "local"))
    ).strip()
    database_url = effective_env.get(
        "MARKET_TERMINAL_DATABASE_URL", str(database.get("url", ""))
    ).strip()
    log_level = effective_env.get(
        "MARKET_TERMINAL_LOG_LEVEL", str(logging_config.get("level", "INFO"))
    ).strip().upper()
    market_data_mode = effective_env.get(
        "MARKET_TERMINAL_MARKET_DATA_MODE", str(market_data.get("mode", "paper"))
    ).strip().lower()
    dashboard_symbols = _dashboard_symbols(
        effective_env.get("MARKET_TERMINAL_DASHBOARD_SYMBOLS"),
        market_data.get("dashboard_symbols", ()),
    )
    timeout_seconds = _positive_int(
        market_data.get("timeout_seconds", 15),
        "market_data.timeout_seconds",
    )
    max_retries = _non_negative_int(
        market_data.get("max_retries", 2),
        "market_data.max_retries",
    )
    lot_sizes = _lot_sizes(market_data.get("lot_sizes", {}))

    if not database_url:
        raise ConfigurationError("Database URL cannot be empty.")
    if log_level not in VALID_LOG_LEVELS:
        raise ConfigurationError("Invalid log level.", details={"log_level": log_level})
    if market_data_mode not in VALID_MARKET_DATA_MODES:
        raise ConfigurationError(
            "Invalid market-data mode.", details={"market_data_mode": market_data_mode}
        )

    log_file_value = logging_config.get("file")
    log_file = Path(str(log_file_value)) if log_file_value else None

    return AppSettings(
        app_name=str(app.get("name", "AI Indian Options Trading Terminal")).strip(),
        environment=environment,
        database_url=database_url,
        log_level=log_level,
        log_file=log_file,
        market_data_mode=market_data_mode,
        market_data_refresh_interval_seconds=_positive_int(
            market_data.get("refresh_interval_seconds", 5),
            "market_data.refresh_interval_seconds",
        ),
        dashboard_symbols=dashboard_symbols,
        nse=ExchangeSourceSettings(
            base_url=effective_env.get(
                "MARKET_TERMINAL_NSE_BASE_URL",
                str(nse_config.get("base_url", "https://www.nseindia.com")),
            ).rstrip("/"),
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            headers={
                "Accept": "application/json,text/plain,*/*",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://www.nseindia.com/option-chain",
                "User-Agent": _browser_user_agent(),
            },
            paths={
                "bootstrap": _path(
                    nse_config.get("bootstrap_path"),
                    "market_data.nse.bootstrap_path",
                ),
                "contract_info": _path(
                    nse_config.get("contract_info_path"),
                    "market_data.nse.contract_info_path",
                ),
                "option_chain": _path(
                    nse_config.get("option_chain_path"),
                    "market_data.nse.option_chain_path",
                ),
            },
        ),
        bse=ExchangeSourceSettings(
            base_url=effective_env.get(
                "MARKET_TERMINAL_BSE_BASE_URL",
                str(bse_config.get("base_url", "https://api.bseindia.com/BseIndiaAPI/api")),
            ).rstrip("/"),
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            headers={
                "Accept": "application/json,text/plain,*/*",
                "Accept-Language": "en-US,en;q=0.9",
                "Origin": "https://beta.bseindia.com",
                "Referer": str(
                    bse_config.get(
                        "referer_url",
                        "https://beta.bseindia.com/stock-share-price/future-options/derivatives/1/",
                    )
                ),
                "User-Agent": _browser_user_agent(),
            },
            paths={
                "expiry": _path(bse_config.get("expiry_path"), "market_data.bse.expiry_path"),
                "option_chain": _path(
                    bse_config.get("option_chain_path"),
                    "market_data.bse.option_chain_path",
                ),
            },
        ),
        lot_sizes=lot_sizes,
        risk=RiskSettings(
            capital=_positive_decimal(risk.get("capital"), "risk.capital"),
            max_risk_per_trade_pct=_bounded_pct(
                risk.get("max_risk_per_trade_pct"), "risk.max_risk_per_trade_pct"
            ),
            max_daily_loss_pct=_bounded_pct(
                risk.get("max_daily_loss_pct"),
                "risk.max_daily_loss_pct",
            ),
            max_open_positions=_positive_int(
                risk.get("max_open_positions"), "risk.max_open_positions"
            ),
            max_lots_per_trade=_positive_int(
                risk.get("max_lots_per_trade"), "risk.max_lots_per_trade"
            ),
            default_lot_size=_positive_int(risk.get("default_lot_size"), "risk.default_lot_size"),
        ),
    )


def _read_toml(path: Path) -> Mapping[str, Any]:
    if tomllib is None:
        raise ConfigurationError(
            "TOML support is unavailable. Use Python 3.12 or install tomli for local checks."
        )
    if not path.exists():
        raise ConfigurationError("Configuration file not found.", details={"path": str(path)})
    with path.open("rb") as handle:
        return tomllib.load(handle)


def _section(raw: Mapping[str, Any], name: str) -> Mapping[str, Any]:
    section = raw.get(name)
    if not isinstance(section, Mapping):
        raise ConfigurationError("Configuration section is missing.", details={"section": name})
    return section


def _dashboard_symbols(env_value: str | None, configured_value: Any) -> tuple[str, ...]:
    if env_value is not None:
        raw_symbols: list[Any] = [symbol.strip() for symbol in env_value.split(",")]
    elif isinstance(configured_value, list):
        raw_symbols = configured_value
    else:
        raise ConfigurationError("Dashboard symbols must be a list or comma-separated string.")

    symbols: list[str] = []
    for raw_symbol in raw_symbols:
        symbol = str(raw_symbol).strip().upper()
        if not symbol:
            continue
        if symbol not in SUPPORTED_DASHBOARD_SYMBOLS:
            raise ConfigurationError(
                "Unsupported dashboard symbol.",
                details={"symbol": symbol, "supported": sorted(SUPPORTED_DASHBOARD_SYMBOLS)},
            )
        if symbol not in symbols:
            symbols.append(symbol)

    if not symbols:
        raise ConfigurationError("At least one dashboard symbol is required.")
    return tuple(symbols)


def _lot_sizes(configured_value: Any) -> Mapping[str, int]:
    if not isinstance(configured_value, Mapping):
        raise ConfigurationError("Lot sizes must be configured as a symbol-to-integer mapping.")
    lot_sizes: dict[str, int] = {}
    for raw_symbol, raw_lot_size in configured_value.items():
        symbol = str(raw_symbol).strip().upper()
        if symbol not in SUPPORTED_DASHBOARD_SYMBOLS:
            raise ConfigurationError(
                "Unsupported lot-size symbol.",
                details={"symbol": symbol, "supported": sorted(SUPPORTED_DASHBOARD_SYMBOLS)},
            )
        lot_sizes[symbol] = _positive_int(raw_lot_size, f"market_data.lot_sizes.{symbol}")
    return lot_sizes


def _positive_decimal(value: Any, field_name: str) -> Decimal:
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, TypeError) as exc:
        raise ConfigurationError(
            "Expected decimal configuration value.",
            details={"field": field_name},
        ) from exc
    if parsed <= 0:
        raise ConfigurationError(
            "Configuration value must be greater than zero.", details={"field": field_name}
        )
    return parsed


def _bounded_pct(value: Any, field_name: str) -> Decimal:
    parsed = _positive_decimal(value, field_name)
    if parsed > Decimal("100"):
        raise ConfigurationError(
            "Percentage configuration cannot exceed 100.", details={"field": field_name}
        )
    return parsed


def _positive_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool):
        raise ConfigurationError(
            "Expected integer configuration value.",
            details={"field": field_name},
        )
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ConfigurationError(
            "Expected integer configuration value.",
            details={"field": field_name},
        ) from exc
    if parsed <= 0:
        raise ConfigurationError(
            "Configuration value must be greater than zero.", details={"field": field_name}
        )
    return parsed


def _non_negative_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool):
        raise ConfigurationError(
            "Expected integer configuration value.",
            details={"field": field_name},
        )
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ConfigurationError(
            "Expected integer configuration value.",
            details={"field": field_name},
        ) from exc
    if parsed < 0:
        raise ConfigurationError(
            "Configuration value cannot be negative.", details={"field": field_name}
        )
    return parsed


def _path(value: Any, field_name: str) -> str:
    parsed = str(value or "").strip()
    if not parsed.startswith("/"):
        raise ConfigurationError("HTTP path must start with '/'.", details={"field": field_name})
    return parsed


def _browser_user_agent() -> str:
    return (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
    )
