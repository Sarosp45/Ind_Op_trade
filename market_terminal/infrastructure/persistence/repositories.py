"""Persistence repositories."""

from __future__ import annotations

import json

from sqlalchemy.orm import Session, sessionmaker

from market_terminal.application.services.paper_trading import PaperOrder
from market_terminal.application.services.recommendations import RecommendationBundle
from market_terminal.infrastructure.persistence.database import create_schema
from market_terminal.infrastructure.persistence.models import (
    PaperOrderRecord,
    RecommendationAuditRecord,
)


class RecommendationAuditRepository:
    """Store recommendation payloads for later review."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def save(self, bundle: RecommendationBundle) -> None:
        with self._session_factory() as session:
            record = RecommendationAuditRecord(
                symbol=bundle.symbol,
                action=bundle.recommendation.action.value,
                confidence_pct=float(bundle.recommendation.confidence.value),
                payload_json=json.dumps(bundle.as_dict(), sort_keys=True),
                created_at=bundle.recommendation.generated_at,
            )
            session.add(record)
            session.commit()


class PaperOrderRepository:
    """Store paper orders in SQLite."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def save(self, order: PaperOrder) -> None:
        with self._session_factory() as session:
            record = PaperOrderRecord(
                order_id=order.order_id,
                symbol=order.symbol,
                action=order.action.value,
                contract=order.contract,
                quantity=order.quantity,
                entry_price=float(order.entry_price),
                stop_loss=float(order.stop_loss),
                status=order.status.value,
                created_at=order.created_at,
                closed_at=order.closed_at,
                exit_price=float(order.exit_price) if order.exit_price is not None else None,
            )
            session.merge(record)
            session.commit()


def initialize_repositories(database_url: str) -> tuple[
    RecommendationAuditRepository,
    PaperOrderRepository,
]:
    from market_terminal.infrastructure.persistence.database import create_sqlite_engine

    engine = create_sqlite_engine(database_url)
    create_schema(engine)
    session_factory = sessionmaker(engine, expire_on_commit=False)
    return RecommendationAuditRepository(session_factory), PaperOrderRepository(session_factory)

