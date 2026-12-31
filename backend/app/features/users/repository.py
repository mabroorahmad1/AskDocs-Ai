from __future__ import annotations

from typing import Any, cast

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import DESCENDING

from app.shared.clock import utc_now
from app.shared.owned_repository import SoftDeleteRepository


class UsersRepository(SoftDeleteRepository):
    def __init__(self, db: AsyncIOMotorDatabase[dict[str, Any]]) -> None:
        super().__init__(db.users)

    async def list_users(self, skip: int, limit: int) -> tuple[list[dict[str, Any]], int]:
        filter_query = {"is_deleted": False}
        total = await self.collection.count_documents(filter_query)
        cursor = (
            self.collection.find(filter_query)
            .sort("created_at", DESCENDING)
            .skip(skip)
            .limit(limit)
        )
        items = await cursor.to_list(length=limit)
        return items, total

    async def get_by_id(self, user_id: str | ObjectId) -> dict[str, Any] | None:
        if isinstance(user_id, str):
            try:
                user_id = ObjectId(user_id)
            except Exception:
                return None
        return await self.find_one_active({"_id": user_id})

    async def get_by_email(self, email: str) -> dict[str, Any] | None:
        return await self.find_one_active({"email_normalized": email.strip().lower()})

    async def create_user(
        self,
        email: str,
        password_hash: str,
        display_name: str,
        role: str,
    ) -> dict[str, Any]:
        now = utc_now()
        doc = {
            "email_normalized": email.strip().lower(),
            "password_hash": password_hash,
            "display_name": display_name,
            "role": role,
            "is_active": True,
            "is_deleted": False,
            "deleted_at": None,
            "created_at": now,
            "updated_at": now,
        }
        result = await self.collection.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc

    async def update_user(self, user_id: ObjectId, fields: dict[str, Any]) -> dict[str, Any] | None:
        fields["updated_at"] = utc_now()
        result = await self.collection.find_one_and_update(
            {"_id": user_id, "is_deleted": False},
            {"$set": fields},
            return_document=True,
        )
        return cast(dict[str, Any] | None, result)

    async def soft_delete_user(self, user_id: ObjectId) -> bool:
        count = await self.soft_delete({"_id": user_id})
        return count > 0
