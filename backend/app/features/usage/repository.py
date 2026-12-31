from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import DESCENDING

from app.shared.clock import utc_now

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DailyUsageDelta:
    user_id: ObjectId
    day: str
    questions_delta: int = 0
    input_tokens_delta: int = 0
    output_tokens_delta: int = 0
    embedding_tokens_delta: int = 0
    cost_delta: int = 0


@dataclass(frozen=True)
class UsageEventRecord:
    user_id: ObjectId
    session_id: ObjectId | None
    kind: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    latency_ms: int
    status: str = "ok"
    estimated_cost_micro_usd: int = 0


class UsageRepository:
    def __init__(self, db: AsyncIOMotorDatabase[dict[str, Any]]) -> None:
        self.db = db
        self.events = db.usage_events
        self.daily = db.usage_daily

    async def count_recent_questions(self, user_id: ObjectId, since: datetime) -> int:
        try:
            return await self.events.count_documents({
                "user_id": user_id,
                "kind": "generation",
                "created_at": {"$gte": since},
            })
        except Exception as e:
            logger.warning("Failed to count recent questions for %s: %s", user_id, e)
            return 0

    async def get_daily_usage(self, user_id: ObjectId, day: str) -> dict[str, Any] | None:
        try:
            return await self.daily.find_one({"user_id": user_id, "day": day})
        except Exception as e:
            logger.warning("Failed to fetch daily usage for %s on %s: %s", user_id, day, e)
            return None

    async def get_monthly_questions(self, user_id: ObjectId, month_prefix: str) -> int:
        try:
            cursor = self.daily.find({
                "user_id": user_id,
                "day": {"$regex": f"^{month_prefix}"},
            })
            rows = await cursor.to_list(length=100)
            return sum(int(r.get("questions", 0)) for r in rows)
        except Exception as e:
            logger.warning("Failed to fetch monthly questions for %s: %s", user_id, e)
            return 0

    async def increment_daily_usage(self, delta: DailyUsageDelta) -> None:
        now = utc_now()
        try:
            await self.daily.update_one(
                {"user_id": delta.user_id, "day": delta.day},
                {
                    "$inc": {
                        "questions": delta.questions_delta,
                        "input_tokens": delta.input_tokens_delta,
                        "output_tokens": delta.output_tokens_delta,
                        "embedding_tokens": delta.embedding_tokens_delta,
                        "spent_micro_usd": delta.cost_delta,
                    },
                    "$set": {"updated_at": now},
                    "$setOnInsert": {"created_at": now},
                },
                upsert=True,
            )
        except Exception as e:
            logger.warning("Failed to increment daily usage for %s: %s", delta.user_id, e)

    async def record_event(self, event: UsageEventRecord) -> ObjectId | None:
        now = utc_now()
        doc = {
            "user_id": event.user_id,
            "session_id": event.session_id,
            "kind": event.kind,
            "provider": event.provider,
            "model": event.model,
            "input_tokens": event.input_tokens,
            "output_tokens": event.output_tokens,
            "estimated_cost_micro_usd": event.estimated_cost_micro_usd,
            "latency_ms": event.latency_ms,
            "status": event.status,
            "created_at": now,
        }
        try:
            res = await self.events.insert_one(doc)
            return ObjectId(res.inserted_id)
        except Exception as e:
            logger.warning("Failed to record usage event for %s: %s", event.user_id, e)
            return None

    async def list_recent_events(
        self, user_id: ObjectId, limit: int = 20
    ) -> list[dict[str, Any]]:
        try:
            cursor = (
                self.events.find({"user_id": user_id})
                .sort("created_at", DESCENDING)
                .limit(limit)
            )
            return await cursor.to_list(length=limit)
        except Exception as e:
            logger.warning("Failed to list recent events for %s: %s", user_id, e)
            return []

    async def get_daily_aggregate(self, day: str) -> dict[str, int]:
        try:
            cursor = self.daily.find({"day": day})
            rows = await cursor.to_list(length=1000)
            return {
                "total_questions_today": sum(int(r.get("questions", 0)) for r in rows),
                "total_input_tokens_today": sum(int(r.get("input_tokens", 0)) for r in rows),
                "total_output_tokens_today": sum(int(r.get("output_tokens", 0)) for r in rows),
                "total_embedding_tokens_today": sum(
                    int(r.get("embedding_tokens", 0)) for r in rows
                ),
                "total_spent_micro_usd_today": sum(
                    int(r.get("spent_micro_usd", 0)) for r in rows
                ),
                "active_users_today": len(rows),
            }
        except Exception as e:
            logger.warning("Failed to get daily aggregate for %s: %s", day, e)
            return {
                "total_questions_today": 0,
                "total_input_tokens_today": 0,
                "total_output_tokens_today": 0,
                "total_embedding_tokens_today": 0,
                "total_spent_micro_usd_today": 0,
                "active_users_today": 0,
            }

