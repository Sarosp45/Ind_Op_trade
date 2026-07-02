"""Live paper-trading game simulator."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from uuid import uuid4

from market_terminal.application.services.market_session import (
    MarketPhase,
    MarketSessionSnapshot,
)
from market_terminal.application.services.recommendations import RecommendationBundle
from market_terminal.core.exceptions import DomainValidationError
from market_terminal.domain import OptionChainSnapshot
from market_terminal.domain.enums import TradeAction, TradePremiumSide


class SimulationPositionStatus(StrEnum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"
    REJECTED = "REJECTED"


@dataclass(slots=True)
class SimulationPosition:
    """Open or closed simulated recommendation trade."""

    position_id: str
    symbol: str
    action: TradeAction
    contract: str
    quantity: int
    entry_price: Decimal
    stop_loss: Decimal
    targets: tuple[Decimal, ...]
    timeframe: str
    opened_at: datetime
    status: SimulationPositionStatus = SimulationPositionStatus.OPEN
    last_price: Decimal | None = None
    exit_price: Decimal | None = None
    closed_at: datetime | None = None
    exit_reason: str | None = None
    target_hits: int = 0
    events: list[str] = field(default_factory=list)

    @property
    def is_short_premium(self) -> bool:
        return self.action.premium_side is TradePremiumSide.SHORT_PREMIUM

    @property
    def current_price(self) -> Decimal:
        return self.exit_price or self.last_price or self.entry_price

    @property
    def pnl(self) -> Decimal:
        if self.is_short_premium:
            return (self.entry_price - self.current_price) * self.quantity
        return (self.current_price - self.entry_price) * self.quantity

    @property
    def pnl_pct(self) -> Decimal:
        deployed = self.entry_price * self.quantity
        if deployed <= 0:
            return Decimal("0")
        return (self.pnl / deployed * Decimal("100")).quantize(Decimal("0.01"))

    def as_dict(self) -> dict[str, object]:
        return {
            "position_id": self.position_id,
            "symbol": self.symbol,
            "action": self.action.value,
            "contract": self.contract,
            "quantity": self.quantity,
            "entry_price": str(self.entry_price),
            "stop_loss": str(self.stop_loss),
            "targets": [str(target) for target in self.targets],
            "timeframe": self.timeframe,
            "opened_at": self.opened_at.isoformat(),
            "status": self.status.value,
            "last_price": str(self.last_price) if self.last_price is not None else None,
            "exit_price": str(self.exit_price) if self.exit_price is not None else None,
            "closed_at": self.closed_at.isoformat() if self.closed_at else None,
            "exit_reason": self.exit_reason,
            "target_hits": self.target_hits,
            "pnl": str(self.pnl.quantize(Decimal("0.01"))),
            "pnl_pct": str(self.pnl_pct),
            "events": list(self.events[-8:]),
        }


@dataclass(frozen=True, slots=True)
class SimulationSnapshot:
    """Simulation game scoreboard."""

    capital: Decimal
    realized_pnl: Decimal
    unrealized_pnl: Decimal
    open_positions: int
    closed_positions: int
    positions: tuple[SimulationPosition, ...]
    session: MarketSessionSnapshot

    @property
    def equity(self) -> Decimal:
        return self.capital + self.realized_pnl + self.unrealized_pnl

    def as_dict(self) -> dict[str, object]:
        return {
            "capital": str(self.capital),
            "realized_pnl": str(self.realized_pnl.quantize(Decimal("0.01"))),
            "unrealized_pnl": str(self.unrealized_pnl.quantize(Decimal("0.01"))),
            "equity": str(self.equity.quantize(Decimal("0.01"))),
            "open_positions": self.open_positions,
            "closed_positions": self.closed_positions,
            "session": self.session.as_dict(),
            "positions": [position.as_dict() for position in self.positions],
        }


class SimulationGameEngine:
    """Stateful paper-trading game driven by live option-chain ticks."""

    def __init__(self, *, capital: Decimal) -> None:
        if capital <= 0:
            raise DomainValidationError("Simulation capital must be positive.")
        self._capital = capital
        self._positions: dict[str, SimulationPosition] = {}

    def reset(self, *, capital: Decimal) -> SimulationSnapshot | None:
        if capital <= 0:
            raise DomainValidationError("Simulation capital must be positive.")
        self._capital = capital
        self._positions.clear()
        return None

    def open_from_recommendation(
        self,
        bundle: RecommendationBundle,
        *,
        opened_at: datetime,
    ) -> SimulationPosition:
        recommendation = bundle.recommendation
        if not recommendation.action.is_trade:
            raise DomainValidationError("Only trade recommendations can be simulated.")
        if not bundle.risk_decision.approved:
            raise DomainValidationError(bundle.risk_decision.reason)
        if bundle.selected_contract is None:
            raise DomainValidationError("Recommendation has no selected contract.")
        if recommendation.entry_price is None or recommendation.stop_loss is None:
            raise DomainValidationError("Recommendation has incomplete trade levels.")

        position = SimulationPosition(
            position_id=str(uuid4()),
            symbol=bundle.symbol,
            action=recommendation.action,
            contract=bundle.selected_contract,
            quantity=bundle.risk_decision.quantity,
            entry_price=recommendation.entry_price,
            stop_loss=recommendation.stop_loss,
            targets=recommendation.targets,
            timeframe=recommendation.holding_period,
            opened_at=opened_at,
            last_price=bundle.selected_quote_price or recommendation.entry_price,
            events=["Opened from live recommendation."],
        )
        self._positions[position.position_id] = position
        return position

    def mark_to_market(
        self,
        *,
        snapshots: tuple[OptionChainSnapshot, ...],
        session: MarketSessionSnapshot,
    ) -> SimulationSnapshot:
        prices = _latest_prices(snapshots)
        for position in self._positions.values():
            if position.status is not SimulationPositionStatus.OPEN:
                continue
            latest_price = prices.get(position.contract)
            if latest_price is None:
                continue
            position.last_price = latest_price
            self._evaluate_position(position, session=session)
        return self.snapshot(session=session)

    def close_position(
        self,
        position_id: str,
        *,
        exit_price: Decimal | None,
        closed_at: datetime,
        reason: str = "MANUAL_EXIT",
    ) -> SimulationPosition:
        position = self._positions.get(position_id)
        if position is None:
            raise DomainValidationError(
                "Simulation position does not exist.",
                details={"position_id": position_id},
            )
        if position.status is not SimulationPositionStatus.OPEN:
            raise DomainValidationError("Simulation position is not open.")
        self._close(
            position,
            price=exit_price or position.current_price,
            closed_at=closed_at,
            reason=reason,
        )
        return position

    def close_all_positions(
        self,
        *,
        closed_at: datetime,
        reason: str = "MANUAL_EXIT",
    ) -> tuple[SimulationPosition, ...]:
        closed_positions: list[SimulationPosition] = []
        for position in self._positions.values():
            if position.status is SimulationPositionStatus.OPEN:
                self._close(
                    position,
                    price=position.current_price,
                    closed_at=closed_at,
                    reason=reason,
                )
                closed_positions.append(position)
        return tuple(closed_positions)

    def snapshot(self, *, session: MarketSessionSnapshot) -> SimulationSnapshot:
        positions = tuple(self._positions.values())
        realized_pnl = sum(
            (
                position.pnl
                for position in positions
                if position.status is SimulationPositionStatus.CLOSED
            ),
            Decimal("0"),
        )
        unrealized_pnl = sum(
            (
                position.pnl
                for position in positions
                if position.status is SimulationPositionStatus.OPEN
            ),
            Decimal("0"),
        )
        return SimulationSnapshot(
            capital=self._capital,
            realized_pnl=realized_pnl,
            unrealized_pnl=unrealized_pnl,
            open_positions=sum(
                1 for position in positions if position.status is SimulationPositionStatus.OPEN
            ),
            closed_positions=sum(
                1 for position in positions if position.status is SimulationPositionStatus.CLOSED
            ),
            positions=positions,
            session=session,
        )

    def _evaluate_position(
        self,
        position: SimulationPosition,
        *,
        session: MarketSessionSnapshot,
    ) -> None:
        price = position.current_price
        if position.is_short_premium:
            if price >= position.stop_loss:
                self._close(position, price=price, closed_at=session.now, reason="STOP_LOSS")
                return
            target_hits = sum(1 for target in position.targets if price <= target)
        else:
            if price <= position.stop_loss:
                self._close(position, price=price, closed_at=session.now, reason="STOP_LOSS")
                return
            target_hits = sum(1 for target in position.targets if price >= target)

        if target_hits > position.target_hits:
            for index in range(position.target_hits + 1, target_hits + 1):
                position.events.append(f"Target {index} touched at {price}.")
            position.target_hits = target_hits
        if position.targets and target_hits >= len(position.targets):
            self._close(position, price=price, closed_at=session.now, reason="FINAL_TARGET")
            return
        if session.phase in {MarketPhase.POST_MARKET, MarketPhase.CLOSED, MarketPhase.WEEKEND}:
            self._close(position, price=price, closed_at=session.now, reason="SESSION_CLOSE")

    def _close(
        self,
        position: SimulationPosition,
        *,
        price: Decimal,
        closed_at: datetime,
        reason: str,
    ) -> None:
        position.exit_price = price
        position.closed_at = closed_at
        position.exit_reason = reason
        position.status = SimulationPositionStatus.CLOSED
        position.events.append(f"Closed by {reason} at {price}.")


def _latest_prices(snapshots: tuple[OptionChainSnapshot, ...]) -> dict[str, Decimal]:
    prices: dict[str, Decimal] = {}
    for snapshot in snapshots:
        for quote in snapshot.quotes:
            if quote.last_price > 0:
                price = quote.last_price
            elif quote.bid > 0 and quote.ask > 0:
                price = quote.mid_price
            else:
                price = max(quote.bid, quote.ask, Decimal("0"))
            if price > 0:
                prices[quote.contract.trading_symbol] = price
    return prices
