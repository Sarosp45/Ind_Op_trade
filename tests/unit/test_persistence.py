from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from market_terminal.application.services.paper_trading import PaperTradingEngine
from market_terminal.domain.enums import TradeAction
from market_terminal.infrastructure.persistence import create_schema, create_sqlite_engine
from market_terminal.infrastructure.persistence.models import PaperOrderRecord
from market_terminal.infrastructure.persistence.repositories import PaperOrderRepository


def test_paper_order_repository_persists_order() -> None:
    engine = create_sqlite_engine("sqlite:///:memory:")
    create_schema(engine)
    session_factory = sessionmaker(engine, expire_on_commit=False)
    repository = PaperOrderRepository(session_factory)
    paper = PaperTradingEngine(capital=Decimal("100000"))
    order = paper.place_order(
        symbol="NIFTY",
        action=TradeAction.BUY_PE,
        contract="NIFTY-20260707-24000-PE",
        quantity=65,
        entry_price=Decimal("80"),
        stop_loss=Decimal("70"),
        targets=(Decimal("100"),),
    )

    repository.save(order)

    with session_factory() as session:
        saved = session.scalars(select(PaperOrderRecord)).one()

    assert saved.order_id == order.order_id
    assert saved.symbol == "NIFTY"
    assert saved.status == "OPEN"

