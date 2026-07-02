from __future__ import annotations

from pathlib import Path

import pytest

from market_terminal.core.config import load_settings
from market_terminal.core.exceptions import ConfigurationError


def test_load_settings_reads_default_dashboard_symbols() -> None:
    settings = load_settings()

    assert settings.dashboard_symbols == ("NIFTY", "SENSEX", "BANKNIFTY", "BANKEX")
    assert settings.market_data_mode == "paper"
    assert settings.risk.max_lots_per_trade == 6


def test_load_settings_applies_environment_overrides() -> None:
    settings = load_settings(
        env={
            "MARKET_TERMINAL_DATABASE_URL": "sqlite:///override.db",
            "MARKET_TERMINAL_LOG_LEVEL": "debug",
            "MARKET_TERMINAL_MARKET_DATA_MODE": "replay",
            "MARKET_TERMINAL_DASHBOARD_SYMBOLS": "bankex,nifty,nifty",
        }
    )

    assert settings.database_url == "sqlite:///override.db"
    assert settings.log_level == "DEBUG"
    assert settings.market_data_mode == "replay"
    assert settings.dashboard_symbols == ("BANKEX", "NIFTY")


def test_load_settings_rejects_unsupported_dashboard_symbol(tmp_path: Path) -> None:
    config_path = tmp_path / "bad.toml"
    config_path.write_text(
        """
[app]
name = "Test"
environment = "local"

[database]
url = "sqlite:///test.db"

[logging]
level = "INFO"

[market_data]
mode = "paper"
refresh_interval_seconds = 5
dashboard_symbols = ["NIFTY", "UNKNOWN"]

[risk]
capital = 100000
max_risk_per_trade_pct = 1
max_daily_loss_pct = 3
max_open_positions = 4
max_lots_per_trade = 2
default_lot_size = 50
""",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError):
        load_settings(config_path=config_path, env={})

