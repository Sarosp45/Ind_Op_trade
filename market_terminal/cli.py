"""Command-line helpers for operating the terminal."""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from market_terminal.application.services.dashboard import RecommendationDashboardService
from market_terminal.core.config import load_settings
from market_terminal.core.logging import configure_logging
from market_terminal.infrastructure.data_sources import LiveOptionChainProvider


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="market-terminal")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("show-config", help="Print resolved application settings as JSON.")

    serve_parser = subparsers.add_parser("serve", help="Start the FastAPI web dashboard.")
    serve_parser.add_argument("--host", default="127.0.0.1", help="Host interface.")
    serve_parser.add_argument("--port", type=int, default=8000, help="HTTP port.")
    serve_parser.add_argument("--reload", action="store_true", help="Enable uvicorn reload.")

    dashboard_parser = subparsers.add_parser(
        "dashboard-recommendations",
        help="Fetch dashboard recommendations as JSON.",
    )
    dashboard_parser.add_argument(
        "--capital",
        default=None,
        help="Account capital used for risk gates. Defaults to configured risk capital.",
    )
    dashboard_parser.add_argument(
        "--symbols",
        default=None,
        help="Comma-separated symbols. Defaults to configured dashboard symbols.",
    )
    subparsers.add_parser("desktop", help="Start the PySide6 desktop dashboard shell.")

    chain_parser = subparsers.add_parser(
        "show-option-chain",
        help="Fetch and print a normalized live option-chain summary.",
    )
    chain_parser.add_argument("symbol", help="Derivative symbol, for example NIFTY or SENSEX.")
    chain_parser.add_argument(
        "--expiry",
        help="Optional expiry date in YYYY-MM-DD format. Defaults to nearest available expiry.",
    )
    chain_parser.add_argument(
        "--rows",
        type=int,
        default=5,
        help="Number of quotes to print from the normalized chain.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    settings = load_settings()
    configure_logging(settings.log_level, settings.log_file)

    if args.command == "show-config":
        print(json.dumps(settings.as_dict(), indent=2, sort_keys=True))
        return 0

    if args.command == "serve":
        import uvicorn

        uvicorn.run(
            "market_terminal.presentation.api.app:app",
            host=args.host,
            port=args.port,
            reload=args.reload,
        )
        return 0

    if args.command == "dashboard-recommendations":
        capital = Decimal(args.capital) if args.capital else settings.risk.capital
        symbols = (
            tuple(symbol.strip().upper() for symbol in args.symbols.split(",") if symbol.strip())
            if args.symbols
            else settings.dashboard_symbols
        )
        print(json.dumps(asyncio.run(_dashboard_recommendations(symbols, capital)), indent=2))
        return 0

    if args.command == "desktop":
        from market_terminal.presentation.desktop import run_desktop

        return run_desktop()

    if args.command == "show-option-chain":
        expiry = date.fromisoformat(args.expiry) if args.expiry else None
        print(json.dumps(asyncio.run(_show_option_chain(args.symbol, expiry, args.rows)), indent=2))
        return 0

    parser.error(f"Unsupported command: {args.command}")
    return 2


async def _dashboard_recommendations(
    symbols: tuple[str, ...],
    capital: Decimal,
) -> dict[str, object]:
    settings = load_settings()
    async with LiveOptionChainProvider(settings) as provider:
        service = RecommendationDashboardService(provider=provider)
        bundles = await service.recommendations(symbols, capital=capital)
    return {
        "capital": _decimal_string(capital),
        "recommendations": [bundle.as_dict() for bundle in bundles],
    }


async def _show_option_chain(
    symbol: str,
    expiry: date | None,
    rows: int,
) -> dict[str, object]:
    settings = load_settings()
    async with LiveOptionChainProvider(settings) as provider:
        snapshot = await provider.get_option_chain(symbol, expiry=expiry)

    quote_rows = []
    for quote in snapshot.quotes[: max(rows, 0)]:
        quote_rows.append(
            {
                "contract": quote.contract.trading_symbol,
                "type": quote.contract.option_type.value,
                "strike": _decimal_string(quote.contract.strike),
                "expiry": quote.contract.expiry.isoformat(),
                "last_price": _decimal_string(quote.last_price),
                "bid": _decimal_string(quote.bid),
                "ask": _decimal_string(quote.ask),
                "volume": quote.volume,
                "open_interest": quote.open_interest,
                "implied_volatility": _decimal_string(quote.implied_volatility),
            }
        )

    return {
        "symbol": snapshot.underlying.symbol,
        "exchange": snapshot.underlying.exchange.value,
        "timestamp": snapshot.timestamp.isoformat(),
        "spot_price": _decimal_string(snapshot.spot_price),
        "quote_count": len(snapshot.quotes),
        "sample_quotes": quote_rows,
    }


def _decimal_string(value: Decimal) -> str:
    return format(value.normalize(), "f")
