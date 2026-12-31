from __future__ import annotations

from typing import Any

from motor.motor_asyncio import AsyncIOMotorCollection

from app.shared.clock import utc_now


class SoftDeleteRepository:
    def __init__(self, collection: AsyncIOMotorCollection[dict[str, Any]]) -> None:
        self.collection = collection

    def _active_filter(
        self, extra: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        base: dict[str, Any] = {"is_deleted": False}
        if extra:
            base.update(extra)
        return base

    async def find_one_active(
        self, filter_query: dict[str, Any]
    ) -> dict[str, Any] | None:
        return await self.collection.find_one(self._active_filter(filter_query))

    async def soft_delete(self, filter_query: dict[str, Any]) -> bool:
        now = utc_now()
        result = await self.collection.update_one(
            self._active_filter(filter_query),
            {"$set": {"is_deleted": True, "deleted_at": now, "updated_at": now}},
        )
        return result.modified_count > 0
