from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING

from app.shared.clock import utc_now

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class MessagePersistPayload:
    owner_id: ObjectId
    session_id: ObjectId
    conversation_id: ObjectId
    role: str
    content: str
    answerable: bool
    citations: list[dict[str, Any]]
    versions: list[dict[str, Any]] | None = None
    edit_count: int = 0
    context_turns_used: int = 0
    context_chars_used: int = 0


@dataclass(frozen=True)
class ContextWindowPersistPayload:
    turns: list[dict[str, str]]
    chars_used: int
    max_turns: int
    max_chars: int


class AskRepository:
    def __init__(self, db: AsyncIOMotorDatabase[dict[str, Any]]) -> None:
        self.db = db
        self.conversations = db.conversations
        self.messages = db.messages

    async def get_or_create_conversation(
        self,
        conv_id_str: str | None,
        session_id: ObjectId,
        owner_id: ObjectId,
        first_question: str,
    ) -> ObjectId:
        now = utc_now()
        if conv_id_str:
            try:
                cid = ObjectId(conv_id_str)
                existing = await self.conversations.find_one({
                    "_id": cid,
                    "session_id": session_id,
                    "owner_id": owner_id,
                    "is_deleted": False,
                })
                if existing:
                    await self.conversations.update_one(
                        {"_id": cid}, {"$set": {"last_message_at": now}}
                    )
                    return cid
            except Exception as e:
                logger.warning("Invalid or inaccessible conversation ID %s: %s", conv_id_str, e)

        title = first_question[:50] + ("..." if len(first_question) > 50 else "")
        new_conv = {
            "owner_id": owner_id,
            "session_id": session_id,
            "title": title,
            "last_message_at": now,
            "is_deleted": False,
            "created_at": now,
        }
        res = await self.conversations.insert_one(new_conv)
        return ObjectId(res.inserted_id)

    async def save_message(self, msg: MessagePersistPayload) -> ObjectId:
        now = utc_now()
        doc = {
            "owner_id": msg.owner_id,
            "session_id": msg.session_id,
            "conversation_id": msg.conversation_id,
            "role": msg.role,
            "content": msg.content,
            "answerable": msg.answerable,
            "citations": msg.citations,
            "versions": msg.versions,
            "edit_count": msg.edit_count,
            "context_turns_used": msg.context_turns_used,
            "context_chars_used": msg.context_chars_used,
            "created_at": now,
        }
        res = await self.messages.insert_one(doc)
        return ObjectId(res.inserted_id)

    async def update_conversation_context(
        self,
        conversation_id: ObjectId,
        payload: ContextWindowPersistPayload,
    ) -> None:
        now = utc_now()
        await self.conversations.update_one(
            {"_id": conversation_id},
            {
                "$set": {
                    "last_message_at": now,
                    "context_window": {
                        "turns": payload.turns,
                        "turns_used": len(payload.turns),
                        "chars_used": payload.chars_used,
                        "max_turns": payload.max_turns,
                        "max_chars": payload.max_chars,
                        "updated_at": now,
                    },
                }
            },
        )

    async def update_message_versions(
        self,
        message_id: ObjectId,
        content: str,
        versions: list[dict[str, Any]],
        edit_count: int,
    ) -> None:
        await self.messages.update_one(
            {"_id": message_id},
            {
                "$set": {
                    "content": content,
                    "versions": versions,
                    "edit_count": edit_count,
                    "updated_at": utc_now(),
                }
            },
        )

    async def list_conversations(
        self, session_id: ObjectId, owner_id: ObjectId, limit: int = 50
    ) -> list[dict[str, Any]]:
        cursor = (
            self.conversations.find({
                "session_id": session_id,
                "owner_id": owner_id,
                "is_deleted": False,
            })
            .sort("last_message_at", DESCENDING)
            .limit(limit)
        )
        return await cursor.to_list(length=limit)

    async def get_messages(
        self, conversation_id: ObjectId, session_id: ObjectId, owner_id: ObjectId
    ) -> list[dict[str, Any]]:
        cursor = self.messages.find({
            "conversation_id": conversation_id,
            "session_id": session_id,
            "owner_id": owner_id,
        }).sort("created_at", ASCENDING)
        return await cursor.to_list(length=200)

