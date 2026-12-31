from __future__ import annotations

from datetime import datetime
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import DESCENDING

from app.shared.clock import utc_now


class SessionsRepository:
    def __init__(self, db: AsyncIOMotorDatabase[dict[str, Any]]) -> None:
        self.db = db
        self.collection = db.sessions

    async def create_session(
        self,
        owner_id: ObjectId,
        title: str,
        expires_at: datetime,
        widget_public_token: str,
    ) -> dict[str, Any]:
        now = utc_now()
        doc = {
            "owner_id": owner_id,
            "title": title,
            "created_at": now,
            "last_activity_at": now,
            "expires_at": expires_at,
            "is_pinned": False,
            "pinned_at": None,
            "widget_enabled": True,
            "widget_public_token": widget_public_token,
        }
        result = await self.collection.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc

    async def get_by_widget_token(self, widget_token: str) -> dict[str, Any] | None:
        return await self.collection.find_one(
            {"widget_public_token": widget_token, "widget_enabled": True}
        )

    async def set_widget_token(
        self,
        session_id: ObjectId,
        owner_id: ObjectId,
        widget_token: str,
        enabled: bool = True,
    ) -> dict[str, Any] | None:
        await self.collection.update_one(
            {"_id": session_id, "owner_id": owner_id},
            {"$set": {"widget_public_token": widget_token, "widget_enabled": enabled}},
        )
        return await self.get_by_id_and_owner(session_id, owner_id)

    async def get_by_id_and_owner(
        self, session_id: ObjectId, owner_id: ObjectId
    ) -> dict[str, Any] | None:
        return await self.collection.find_one({"_id": session_id, "owner_id": owner_id})

    async def list_by_owner(
        self, owner_id: ObjectId, skip: int, limit: int
    ) -> tuple[list[dict[str, Any]], int]:
        filter_query = {"owner_id": owner_id}
        total = await self.collection.count_documents(filter_query)
        cursor = (
            self.collection.find(filter_query)
            .sort(
                [
                    ("is_pinned", DESCENDING),
                    ("pinned_at", DESCENDING),
                    ("last_activity_at", DESCENDING),
                ]
            )
            .skip(skip)
            .limit(limit)
        )
        items = await cursor.to_list(length=limit)
        return items, total

    async def count_pinned_by_owner(self, owner_id: ObjectId) -> int:
        return int(
            await self.collection.count_documents(
                {"owner_id": owner_id, "is_pinned": True}
            )
        )

    async def update_session(
        self,
        session_id: ObjectId,
        owner_id: ObjectId,
        updates: dict[str, Any],
    ) -> dict[str, Any] | None:
        if updates:
            await self.collection.update_one(
                {"_id": session_id, "owner_id": owner_id},
                {"$set": updates},
            )
        return await self.get_by_id_and_owner(session_id, owner_id)

    async def update_activity(
        self,
        session_id: ObjectId,
        owner_id: ObjectId,
        last_activity_at: datetime,
        expires_at: datetime,
    ) -> bool:
        result = await self.collection.update_one(
            {"_id": session_id, "owner_id": owner_id},
            {"$set": {"last_activity_at": last_activity_at, "expires_at": expires_at}},
        )
        return result.modified_count > 0

    async def find_expired_sessions(self, threshold: datetime) -> list[dict[str, Any]]:
        cursor = self.collection.find({"expires_at": {"$lt": threshold}})
        return await cursor.to_list(length=500)

    async def purge_session(self, owner_id: ObjectId, session_id: ObjectId) -> bool:
        filter_scope = {"owner_id": owner_id, "session_id": session_id}
        await self.db.chunks.delete_many(filter_scope)
        await self.db.documents.delete_many(filter_scope)
        await self.db.messages.delete_many(filter_scope)
        await self.db.conversations.delete_many(filter_scope)
        del_result = await self.collection.delete_one({"_id": session_id, "owner_id": owner_id})
        return del_result.deleted_count > 0
