"""Paper-trading and portfolio-risk services."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import uuid4

from market_terminal.core.exceptions import DomainValidationError
from market_terminal.domain.enums import TradeAction


class PaperOrderStatus(StrEnum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"
    REJECTED = "REJECTED"


@dataclass(frozen=True, slots=True)
class PaperOrder:
    """Paper order generated from an approved recommendation."""

    order_id: str
    symbol: str
    action: TradeAction
    contract: str
    quantity: int
    entry_price: Decimal
    stop_loss: Decimal
    targets: tuple[Decimal, ...]
    status: PaperOrderStatus
    created_at: datetime = field(default_factory=lambda: datetime.now(tz=UTC))
    closed_at: datetime | None = None
    exit_price: Decimal | None = None

    @property
    def open_risk(self) -> Decimal:
        return abs(self.entry_price - self.stop_loss) * self.quantity

    @property
    def realized_pnl(self) -> Decimal:
        if self.exit_price is None:
            return Decimal("0")
        if self.action in {TradeAction.BUY_CE, TradeAction.BUY_PE}:
            return (self.exit_price - self.entry_price) * self.quantity
        return (self.entry_price - self.exit_price) * self.quantity


@dataclass(frozen=True, slots=True)
class PortfolioSnapshot:
    """Paper portfolio risk and PnL summary."""

    capital: Decimal
    open_orders: int
    open_risk: Decimal
    realized_pnl: Decimal
    available_risk_budget: Decimal

    def as_dict(self) -> dict[str, object]:
        return {
            "capital": str(self.capital),
            "open_orders": self.open_orders,
            "open_risk": str(self.open_risk),
            "realized_pnl": str(self.realized_pnl),
            "available_risk_budget": str(self.available_risk_budget),
        }


class PaperTradingEngine:
    """In-memory paper-trading engine with explicit risk-budget checks."""

    def __init__(
        self,
        *,
        capital: Decimal,
        daily_risk_budget_pct: Decimal = Decimal("4"),
    ) -> None:
        if capital <= 0:
            raise DomainValidationError("Paper-trading capital must be positive.")
        self._capital = capital
        self._daily_risk_budget_pct = daily_risk_budget_pct
        self._orders: dict[str, PaperOrder] = {}

    def place_order(
        self,
        *,
        symbol: str,
        action: TradeAction,
        contract: str,
        quantity: int,
        entry_price: Decimal,
        stop_loss: Decimal,
        targets: tuple[Decimal, ...],
    ) -> PaperOrder:
        if quantity <= 0:
            raise DomainValidationError("Paper order quantity must be positive.")
        candidate = PaperOrder(
            order_id=str(uuid4()),
            symbol=symbol,
            action=action,
            contract=contract,
            quantity=quantity,
            entry_price=entry_price,
            stop_loss=stop_loss,
            targets=targets,
            status=PaperOrderStatus.OPEN,
        )
        if candidate.open_risk > self.snapshot().available_risk_budget:
            rejected = PaperOrder(
                order_id=candidate.order_id,
                symbol=symbol,
                action=action,
                contract=contract,
                quantity=quantity,
                entry_price=entry_price,
                stop_loss=stop_loss,
                targets=targets,
                status=PaperOrderStatus.REJECTED,
            )
            self._orders[rejected.order_id] = rejected
            return rejected
        self._orders[candidate.order_id] = candidate
        return candidate

    def close_order(self, order_id: str, *, exit_price: Decimal) -> PaperOrder:
        order = self._orders.get(order_id)
        if order is None:
            raise DomainValidationError(
                "Paper order does not exist.",
                details={"order_id": order_id},
            )
        if order.status is not PaperOrderStatus.OPEN:
            raise DomainValidationError("Only open paper orders can be closed.")
        closed = PaperOrder(
            order_id=order.order_id,
            symbol=order.symbol,
            action=order.action,
            contract=order.contract,
            quantity=order.quantity,
            entry_price=order.entry_price,
            stop_loss=order.stop_loss,
            targets=order.targets,
            status=PaperOrderStatus.CLOSED,
            created_at=order.created_at,
            closed_at=datetime.now(tz=UTC),
            exit_price=exit_price,
        )
        self._orders[order_id] = closed
        return closed

    def snapshot(self) -> PortfolioSnapshot:
        open_orders = [
            order for order in self._orders.values() if order.status is PaperOrderStatus.OPEN
        ]
        closed_orders = [
            order for order in self._orders.values() if order.status is PaperOrderStatus.CLOSED
        ]
        open_risk = sum((order.open_risk for order in open_orders), Decimal("0"))
        realized_pnl = sum((order.realized_pnl for order in closed_orders), Decimal("0"))
        risk_budget = self._capital * self._daily_risk_budget_pct / Decimal("100")
        return PortfolioSnapshot(
            capital=self._capital,
            open_orders=len(open_orders),
            open_risk=open_risk,
            realized_pnl=realized_pnl,
            available_risk_budget=max(risk_budget - open_risk, Decimal("0")),
        )

    def orders(self) -> tuple[PaperOrder, ...]:
        return tuple(self._orders.values())
