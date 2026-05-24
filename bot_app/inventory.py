from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class InventoryResult:
    in_stock: bool
    price_usd: float
    item_id: str | None = None


class StubInventory:
    """Temporary inventory until Google Sheets is connected."""

    async def find_diamond(self, params: dict[str, Any]) -> InventoryResult:
        return InventoryResult(in_stock=True, price_usd=100.0, item_id="DEMO-100")
