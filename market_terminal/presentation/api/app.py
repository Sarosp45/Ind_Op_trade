"""FastAPI application for the web trading terminal."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse

from market_terminal.application.services.alerts import AlertService
from market_terminal.application.services.dashboard import RecommendationDashboardService
from market_terminal.application.services.market_session import (
    MarketSessionClock,
    MarketSessionSnapshot,
)
from market_terminal.application.services.paper_trading import PaperTradingEngine
from market_terminal.application.services.recommendations import RecommendationBundle
from market_terminal.application.services.simulation import SimulationGameEngine
from market_terminal.core.config import AppSettings, load_settings
from market_terminal.core.logging import configure_logging
from market_terminal.infrastructure.data_sources import LiveOptionChainProvider
from market_terminal.infrastructure.persistence import initialize_repositories
from market_terminal.presentation.api.web import dashboard_html


def create_app(settings: AppSettings | None = None) -> FastAPI:
    resolved_settings = settings or load_settings()
    configure_logging(resolved_settings.log_level, resolved_settings.log_file)
    app = FastAPI(
        title="AI Indian Options Trading Terminal",
        version="0.1.0",
        description="Explainable Indian options analytics and recommendation dashboard.",
    )
    paper_engine = PaperTradingEngine(capital=resolved_settings.risk.capital)
    simulation_engine = SimulationGameEngine(capital=resolved_settings.risk.capital)
    session_clock = MarketSessionClock()
    audit_repository, paper_repository = initialize_repositories(resolved_settings.database_url)
    alert_service = AlertService()

    @app.get("/", response_class=HTMLResponse)
    async def dashboard_page() -> str:
        return dashboard_html()

    @app.get("/api/health")
    async def health() -> dict[str, object]:
        return {
            "status": "ok",
            "timestamp": datetime.now(tz=UTC).isoformat(),
            "symbols": list(resolved_settings.dashboard_symbols),
        }

    @app.get("/api/session")
    async def session_status() -> dict[str, object]:
        return session_clock.snapshot().as_dict()

    @app.get("/api/dashboard")
    async def dashboard(
        capital: Annotated[str, Query(description="Account capital used for risk gates.")] = str(
            resolved_settings.risk.capital
        ),
        symbols: Annotated[
            str | None,
            Query(description="Optional comma-separated dashboard symbols."),
        ] = None,
    ) -> dict[str, object]:
        account_capital = _decimal_query(capital, "capital")
        selected_symbols = (
            tuple(symbol.strip().upper() for symbol in symbols.split(",") if symbol.strip())
            if symbols
            else resolved_settings.dashboard_symbols
        )
        session = session_clock.snapshot()
        generated_at = datetime.now(tz=UTC)
        async with LiveOptionChainProvider(resolved_settings) as provider:
            service = RecommendationDashboardService(provider=provider)
            bundles = await service.recommendations(selected_symbols, capital=account_capital)
        for bundle in bundles:
            audit_repository.save(bundle)
        alerts = alert_service.evaluate(bundles)
        return {
            "generated_at": generated_at.isoformat(),
            "capital": str(account_capital),
            "session": session.as_dict(),
            "refresh_interval_seconds": 15 if session.is_live else 60,
            "recommendations": [
                _dashboard_bundle_dict(bundle, session=session, generated_at=generated_at)
                for bundle in bundles
            ],
            "alerts": [
                {
                    "rule_name": alert.rule_name,
                    "symbol": alert.symbol,
                    "action": alert.action.value,
                    "confidence": str(alert.confidence),
                    "severity": alert.severity.value,
                    "message": alert.message,
                }
                for alert in alerts
            ],
        }

    @app.get("/api/option-chain/{symbol}")
    async def option_chain(symbol: str, rows: int = 10) -> dict[str, object]:
        async with LiveOptionChainProvider(resolved_settings) as provider:
            snapshot = await provider.get_option_chain(symbol)
        return {
            "symbol": snapshot.underlying.symbol,
            "exchange": snapshot.underlying.exchange.value,
            "timestamp": snapshot.timestamp.isoformat(),
            "spot_price": str(snapshot.spot_price),
            "quote_count": len(snapshot.quotes),
            "quotes": [
                {
                    "contract": quote.contract.trading_symbol,
                    "type": quote.contract.option_type.value,
                    "strike": str(quote.contract.strike),
                    "expiry": quote.contract.expiry.isoformat(),
                    "last_price": str(quote.last_price),
                    "bid": str(quote.bid),
                    "ask": str(quote.ask),
                    "volume": quote.volume,
                    "open_interest": quote.open_interest,
                    "implied_volatility": str(quote.implied_volatility),
                }
                for quote in snapshot.quotes[: max(rows, 0)]
            ],
        }

    @app.post("/api/paper/place/{symbol}")
    async def place_paper_order(
        symbol: str,
        capital: Annotated[
            str,
            Query(description="Capital to use for fresh recommendation."),
        ] = str(resolved_settings.risk.capital),
    ) -> dict[str, object]:
        account_capital = _decimal_query(capital, "capital")
        async with LiveOptionChainProvider(resolved_settings) as provider:
            service = RecommendationDashboardService(provider=provider)
            bundles = await service.recommendations((symbol.upper(),), capital=account_capital)
        if not bundles:
            raise HTTPException(status_code=404, detail="No recommendation generated for symbol.")
        bundle = bundles[0]
        recommendation = bundle.recommendation
        if not recommendation.action.is_trade or not bundle.risk_decision.approved:
            raise HTTPException(
                status_code=409,
                detail="Recommendation failed trade risk gates.",
            )
        if bundle.selected_contract is None or recommendation.entry_price is None:
            raise HTTPException(status_code=409, detail="Recommendation has no selected contract.")
        order = paper_engine.place_order(
            symbol=bundle.symbol,
            action=recommendation.action,
            contract=bundle.selected_contract,
            quantity=bundle.risk_decision.quantity,
            entry_price=recommendation.entry_price,
            stop_loss=recommendation.stop_loss or Decimal("0"),
            targets=recommendation.targets,
        )
        paper_repository.save(order)
        return {
            "order_id": order.order_id,
            "status": order.status.value,
            "portfolio": paper_engine.snapshot().as_dict(),
        }

    @app.get("/api/paper/portfolio")
    async def paper_portfolio() -> dict[str, object]:
        return paper_engine.snapshot().as_dict()

    @app.post("/api/simulation/reset")
    async def reset_simulation(
        capital: Annotated[
            str,
            Query(description="Fresh simulation capital."),
        ] = str(resolved_settings.risk.capital),
    ) -> dict[str, object]:
        account_capital = _decimal_query(capital, "capital")
        simulation_engine.reset(capital=account_capital)
        return simulation_engine.snapshot(session=session_clock.snapshot()).as_dict()

    @app.get("/api/simulation")
    async def simulation_snapshot(
        symbols: Annotated[
            str | None,
            Query(description="Optional comma-separated symbols for live mark-to-market."),
        ] = None,
    ) -> dict[str, object]:
        selected_symbols = (
            tuple(symbol.strip().upper() for symbol in symbols.split(",") if symbol.strip())
            if symbols
            else resolved_settings.dashboard_symbols
        )
        session = session_clock.snapshot()
        async with LiveOptionChainProvider(resolved_settings) as provider:
            snapshots = tuple(
                [await provider.get_option_chain(symbol) for symbol in selected_symbols]
            )
        return simulation_engine.mark_to_market(
            snapshots=snapshots,
            session=session,
        ).as_dict()

    @app.post("/api/simulation/place/{symbol}")
    async def place_simulation_trade(
        symbol: str,
        capital: Annotated[
            str,
            Query(description="Capital used for a fresh recommendation and risk gate."),
        ] = str(resolved_settings.risk.capital),
    ) -> dict[str, object]:
        account_capital = _decimal_query(capital, "capital")
        session = session_clock.snapshot()
        async with LiveOptionChainProvider(resolved_settings) as provider:
            service = RecommendationDashboardService(provider=provider)
            bundles = await service.recommendations((symbol.upper(),), capital=account_capital)
        if not bundles:
            raise HTTPException(status_code=404, detail="No recommendation generated for symbol.")
        try:
            position = simulation_engine.open_from_recommendation(
                bundles[0],
                opened_at=session.now,
            )
        except Exception as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return {
            "position": position.as_dict(),
            "simulation": simulation_engine.snapshot(session=session).as_dict(),
        }

    @app.post("/api/simulation/close/{position_id}")
    async def close_simulation_trade(position_id: str) -> dict[str, object]:
        session = session_clock.snapshot()
        try:
            position = simulation_engine.close_position(
                position_id,
                exit_price=None,
                closed_at=session.now,
            )
        except Exception as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return {
            "position": position.as_dict(),
            "simulation": simulation_engine.snapshot(session=session).as_dict(),
        }

    @app.post("/api/simulation/close-all")
    async def close_all_simulation_trades() -> dict[str, object]:
        session = session_clock.snapshot()
        positions = simulation_engine.close_all_positions(closed_at=session.now)
        return {
            "closed_positions": [position.as_dict() for position in positions],
            "simulation": simulation_engine.snapshot(session=session).as_dict(),
        }

    return app


app = create_app()


def _decimal_query(value: str, field_name: str) -> Decimal:
    try:
        parsed = Decimal(value)
    except InvalidOperation as exc:
        raise HTTPException(status_code=422, detail=f"{field_name} must be numeric.") from exc
    if parsed <= 0:
        raise HTTPException(status_code=422, detail=f"{field_name} must be positive.")
    return parsed


def _dashboard_bundle_dict(
    bundle: RecommendationBundle,
    *,
    session: MarketSessionSnapshot,
    generated_at: datetime,
) -> dict[str, object]:
    payload = bundle.as_dict()
    tick_at = bundle.analytics.timestamp
    age_seconds = max(int((generated_at - tick_at.astimezone(UTC)).total_seconds()), 0)
    if session.is_live and age_seconds <= 180:
        state = "LIVE"
        message = "Exchange tick is updating inside normal market hours."
    elif session.is_live:
        state = "STALE"
        message = "Exchange tick looks delayed. Check exchange connectivity or refresh again."
    else:
        state = "LAST_AVAILABLE"
        message = "Market is not open, so the exchange is returning its latest available snapshot."
    payload["data_status"] = {
        "exchange": bundle.exchange,
        "tick_at": tick_at.isoformat(),
        "age_seconds": age_seconds,
        "state": state,
        "message": message,
    }
    return payload
