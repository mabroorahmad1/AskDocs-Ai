from __future__ import annotations

from datetime import datetime
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import DESCENDING


class DocumentsRepository:
    def __init__(self, db: AsyncIOMotorDatabase[dict[str, Any]]) -> None:
        self.db = db
        self.docs = db.documents
        self.chunks = db.chunks

    async def count_daily_uploads(self, owner_id: ObjectId, since: datetime) -> int:
        return await self.docs.count_documents({
            "owner_id": owner_id,
            "created_at": {"$gte": since},
            "content_type": {"$ne": "text/html;source=web"},
        })

    async def count_daily_scrapes(self, owner_id: ObjectId, since: datetime) -> int:
        return await self.docs.count_documents({
            "owner_id": owner_id,
            "created_at": {"$gte": since},
            "content_type": "text/html;source=web",
        })

    async def get_by_hash(
        self, owner_id: ObjectId, session_id: ObjectId, file_hash: str
    ) -> dict[str, Any] | None:
        return await self.docs.find_one({
            "owner_id": owner_id,
            "session_id": session_id,
            "active_file_hash": file_hash,
            "is_deleted": False,
        })

    async def get_by_id(
        self, doc_id: ObjectId, session_id: ObjectId, owner_id: ObjectId
    ) -> dict[str, Any] | None:
        return await self.docs.find_one({
            "_id": doc_id,
            "session_id": session_id,
            "owner_id": owner_id,
            "is_deleted": False,
        })

    async def insert_document(self, doc: dict[str, Any]) -> dict[str, Any]:
        result = await self.docs.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc

    async def update_document_status(
        self,
        doc_id: ObjectId,
        status: str,
        chunks_embedded: int | None = None,
        updated_at: datetime | None = None,
    ) -> None:
        update_fields: dict[str, Any] = {"status": status}
        if chunks_embedded is not None:
            update_fields["chunks_embedded"] = chunks_embedded
        if updated_at is not None:
            update_fields["updated_at"] = updated_at
        await self.docs.update_one({"_id": doc_id}, {"$set": update_fields})

    async def insert_chunks(self, chunk_docs: list[dict[str, Any]]) -> None:
        if chunk_docs:
            await self.chunks.insert_many(chunk_docs)

    async def list_by_session(
        self, owner_id: ObjectId, session_id: ObjectId, skip: int, limit: int
    ) -> tuple[list[dict[str, Any]], int]:
        filter_q = {"owner_id": owner_id, "session_id": session_id, "is_deleted": False}
        total = await self.docs.count_documents(filter_q)
        cursor = self.docs.find(filter_q).sort("created_at", DESCENDING).skip(skip).limit(limit)
        items = await cursor.to_list(length=limit)
        return items, total

    async def delete_document(
        self, doc_id: ObjectId, session_id: ObjectId, owner_id: ObjectId
    ) -> bool:
        # Physical hard deletion of document and its chunks
        filter_q = {"_id": doc_id, "session_id": session_id, "owner_id": owner_id}
        res = await self.docs.delete_one(filter_q)
        if res.deleted_count > 0:
            await self.chunks.delete_many({
                "document_id": doc_id,
                "session_id": session_id,
                "owner_id": owner_id,
            })
            return True
        return False

    async def get_chunk_by_id(
        self, chunk_id: ObjectId, session_id: ObjectId, owner_id: ObjectId
    ) -> dict[str, Any] | None:
        return await self.chunks.find_one({
            "_id": chunk_id,
            "session_id": session_id,
            "owner_id": owner_id,
        })
