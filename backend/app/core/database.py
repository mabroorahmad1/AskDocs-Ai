from __future__ import annotations

from typing import Any

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING, IndexModel

from app.core.config import get_settings

_client: AsyncIOMotorClient[dict[str, Any]] | None = None


def get_mongo_client() -> AsyncIOMotorClient[dict[str, Any]]:
    global _client
    if _client is None:
        settings = get_settings()
        _client = AsyncIOMotorClient(settings.mongo_uri, tz_aware=True)
    return _client


def get_database() -> AsyncIOMotorDatabase[dict[str, Any]]:
    client = get_mongo_client()
    settings = get_settings()
    return client[settings.mongo_db]


async def close_mongo_connection() -> None:
    global _client
    if _client is not None:
        _client.close()
        _client = None


async def init_database_indexes(db: AsyncIOMotorDatabase[dict[str, Any]]) -> None:
    # Users collection
    await db.users.create_indexes([
        IndexModel(
            [("email_normalized", ASCENDING)],
            unique=True,
            partialFilterExpression={"is_deleted": False},
            name="idx_users_email_active_unique",
        ),
    ])

    # Sessions collection (ephemeral lifecycle with 24h inactivity window)
    await db.sessions.create_indexes([
        IndexModel(
            [("owner_id", ASCENDING), ("last_activity_at", DESCENDING)],
            name="idx_sessions_owner_activity",
        ),
        IndexModel(
            [("expires_at", ASCENDING)],
            name="idx_sessions_expires_at",
        ),
        IndexModel(
            [("widget_public_token", ASCENDING)],
            unique=True,
            partialFilterExpression={"widget_public_token": {"$type": "string"}},
            name="idx_sessions_widget_token_unique",
        ),
    ])

    # Documents collection (scoped to session)
    await db.documents.create_indexes([
        IndexModel(
            [("owner_id", ASCENDING), ("session_id", ASCENDING), ("created_at", DESCENDING)],
            partialFilterExpression={"is_deleted": False},
            name="idx_documents_session_created",
        ),
        IndexModel(
            [("owner_id", ASCENDING), ("session_id", ASCENDING), ("active_file_hash", ASCENDING)],
            unique=True,
            partialFilterExpression={"active_file_hash": {"$type": "string"}, "is_deleted": False},
            name="idx_documents_session_hash_unique",
        ),
    ])

    # Chunks collection (scoped to session)
    await db.chunks.create_indexes([
        IndexModel(
            [("document_id", ASCENDING), ("ordinal", ASCENDING)],
            unique=True,
            partialFilterExpression={"is_deleted": False},
            name="idx_chunks_doc_ordinal_unique",
        ),
        IndexModel(
            [("owner_id", ASCENDING), ("session_id", ASCENDING), ("document_id", ASCENDING)],
            name="idx_chunks_owner_session_doc",
        ),
    ])

    # Conversations collection
    await db.conversations.create_indexes([
        IndexModel(
            [("owner_id", ASCENDING), ("session_id", ASCENDING), ("last_message_at", DESCENDING)],
            partialFilterExpression={"is_deleted": False},
            name="idx_conversations_session_recent",
        ),
    ])

    # Messages collection
    await db.messages.create_indexes([
        IndexModel(
            [("conversation_id", ASCENDING), ("created_at", ASCENDING)],
            name="idx_messages_conversation_seq",
        ),
        IndexModel(
            [("owner_id", ASCENDING), ("session_id", ASCENDING)],
            name="idx_messages_session_lookup",
        ),
    ])

    # Usage collections
    await db.usage_events.create_indexes([
        IndexModel(
            [("user_id", ASCENDING), ("created_at", DESCENDING)],
            name="idx_usage_events_user_recent",
        ),
    ])
    await db.usage_daily.create_indexes([
        IndexModel(
            [("user_id", ASCENDING), ("day", ASCENDING)],
            unique=True,
            name="idx_usage_daily_user_day_unique",
        ),
    ])
