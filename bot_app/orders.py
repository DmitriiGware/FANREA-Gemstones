from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from bot_app.db import User, now_iso


@dataclass(frozen=True)
class Order:
    id: int
    user_id: int
    username: str | None
    phone: str
    email: str
    params: dict[str, Any]
    price_usd: float
    usd_rub_rate: float
    price_rub: float
    address: str
    status: str
    created_at: str
    updated_at: str


class InMemoryOrderStore:
    """Temporary runtime order storage until order SQL is designed."""

    def __init__(self) -> None:
        self._orders: dict[int, Order] = {}
        self._next_id = 1

    def create_order(
        self,
        user: User,
        params: dict[str, Any],
        price_usd: float,
        usd_rub_rate: float,
        price_rub: float,
        address: str,
    ) -> Order:
        timestamp = now_iso()
        order = Order(
            id=self._next_id,
            user_id=user.tg_id,
            username=user.username,
            phone=user.phone,
            email=user.email,
            params=params,
            price_usd=price_usd,
            usd_rub_rate=usd_rub_rate,
            price_rub=price_rub,
            address=address,
            status="new",
            created_at=timestamp,
            updated_at=timestamp,
        )
        self._orders[order.id] = order
        self._next_id += 1
        return order

    def get_order(self, order_id: int) -> Order | None:
        return self._orders.get(order_id)

    def list_user_orders(self, user_id: int, limit: int = 10) -> list[Order]:
        orders = [order for order in self._orders.values() if order.user_id == user_id]
        return sorted(orders, key=lambda order: order.id, reverse=True)[:limit]

    def list_recent_orders(self, limit: int = 10) -> list[Order]:
        return sorted(self._orders.values(), key=lambda order: order.id, reverse=True)[:limit]

    def update_order_status(self, order_id: int, status: str) -> Order | None:
        order = self._orders.get(order_id)
        if not order:
            return None
        updated = Order(
            id=order.id,
            user_id=order.user_id,
            username=order.username,
            phone=order.phone,
            email=order.email,
            params=order.params,
            price_usd=order.price_usd,
            usd_rub_rate=order.usd_rub_rate,
            price_rub=order.price_rub,
            address=order.address,
            status=status,
            created_at=order.created_at,
            updated_at=now_iso(),
        )
        self._orders[order_id] = updated
        return updated
