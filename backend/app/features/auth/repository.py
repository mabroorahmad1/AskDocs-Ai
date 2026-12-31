from __future__ import annotations

from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.shared.clock import utc_now
from app.shared.owned_repository import SoftDeleteRepository


class AuthRepository(SoftDeleteRepository):
    def __init__(self, db: AsyncIOMotorDatabase[dict[str, Any]]) -> None:
        super().__init__(db.users)

    async def get_by_email(self, email: str) -> dict[str, Any] | None:
        return await self.find_one_active({"email_normalized": email.strip().lower()})

    async def get_by_id(self, user_id: str | ObjectId) -> dict[str, Any] | None:
        if isinstance(user_id, str):
            try:
                user_id = ObjectId(user_id)
            except Exception:
                return None
        return await self.find_one_active({"_id": user_id})

    async def create_user(
        self,
        email: str,
        password_hash: str,
        display_name: str,
        role: str = "user",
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

    async def update_password(self, user_id: str | ObjectId, password_hash: str) -> bool:
        if isinstance(user_id, str):
            try:
                user_id = ObjectId(user_id)
            except Exception:
                return False
        result = await self.collection.update_one(
            {"_id": user_id, "is_deleted": False},
            {"$set": {"password_hash": password_hash, "updated_at": utc_now()}},
        )
        return result.modified_count > 0
