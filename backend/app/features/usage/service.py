from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.config import get_settings
from app.core.rate_limiter import question_limiter
from app.features.usage.repository import DailyUsageDelta, UsageEventRecord, UsageRepository
from app.features.usage.schemas import (
    UsageEventItem,
    UsageMeResponse,
    UsageSummaryResponse,
)
from app.shared.clock import utc_now
from app.shared.errors import AppError, RateLimitError


def create_usage_service(db: AsyncIOMotorDatabase[dict[str, Any]]) -> UsageService:
    return UsageService(UsageRepository(db))


class UsageService:
    def __init__(self, repository: UsageRepository) -> None:
        self.repository = repository
        self.settings = get_settings()

    def _today_str(self) -> str:
        return utc_now().strftime("%Y-%m-%d")

    async def enforce_question_quota(self, user_id: ObjectId) -> None:
        now = utc_now()
        one_min_ago = now - timedelta(seconds=60)

        question_limiter.check(f"user_q:{user_id}")

        recent_count = await self.repository.count_recent_questions(user_id, one_min_ago)
        if recent_count >= self.settings.questions_per_minute:
            limit_min = self.settings.questions_per_minute
            raise RateLimitError(
                f"Rate limit exceeded: maximum {limit_min} questions per minute. "
                "Please wait a minute before trying again.",
                retry_after=60,
            )

        day_str = self._today_str()
        daily = await self.repository.get_daily_usage(user_id, day_str)
        questions_today = int(daily.get("questions", 0)) if daily else 0
        if questions_today >= self.settings.daily_question_limit:
            raise AppError(
                429,
                "BUDGET_EXCEEDED",
                f"Daily limit of {self.settings.daily_question_limit} questions reached. "
                "Please try again tomorrow.",
                details={
                    "limit": self.settings.daily_question_limit,
                    "day": day_str,
                    "period": "daily",
                },
            )

        month_prefix = now.strftime("%Y-%m")
        monthly_questions = await self.repository.get_monthly_questions(user_id, month_prefix)
        if monthly_questions >= self.settings.monthly_question_limit:
            raise AppError(
                429,
                "MONTHLY_LIMIT_EXCEEDED",
                f"Monthly limit of {self.settings.monthly_question_limit} questions reached "
                "for this month. Quota resets on the 1st of next month.",
                details={
                    "limit": self.settings.monthly_question_limit,
                    "month": month_prefix,
                    "period": "monthly",
                },
            )

    async def record_generation(
        self,
        user_id: ObjectId,
        session_id: ObjectId | None,
        metrics: tuple[int, int, int],
        status: str = "ok",
    ) -> None:
        input_tokens, output_tokens, latency_ms = metrics
        day_str = self._today_str()
        await self.repository.record_event(
            UsageEventRecord(
                user_id=user_id,
                session_id=session_id,
                kind="generation",
                provider=self.settings.llm_provider,
                model=self.settings.llm_model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                latency_ms=latency_ms,
                status=status,
                estimated_cost_micro_usd=0,
            )
        )
        await self.repository.increment_daily_usage(
            DailyUsageDelta(
                user_id=user_id,
                day=day_str,
                questions_delta=1,
                input_tokens_delta=input_tokens,
                output_tokens_delta=output_tokens,
                cost_delta=0,
            )
        )

    async def record_embedding(
        self,
        user_id: ObjectId,
        session_id: ObjectId | None,
        token_count: int,
        kind: str = "embedding_query",
    ) -> None:
        day_str = self._today_str()
        await self.repository.record_event(
            UsageEventRecord(
                user_id=user_id,
                session_id=session_id,
                kind=kind,
                provider=self.settings.embedding_provider,
                model=self.settings.embedding_model,
                input_tokens=token_count,
                output_tokens=0,
                latency_ms=5,
                status="ok",
                estimated_cost_micro_usd=0,
            )
        )
        await self.repository.increment_daily_usage(
            DailyUsageDelta(
                user_id=user_id,
                day=day_str,
                embedding_tokens_delta=token_count,
            )
        )

    async def get_my_usage(self, user_id_str: str) -> UsageMeResponse:
        user_id = ObjectId(user_id_str)
        now = utc_now()
        day_str = self._today_str()

        daily = await self.repository.get_daily_usage(user_id, day_str)
        month_prefix = now.strftime("%Y-%m")
        monthly_questions = await self.repository.get_monthly_questions(user_id, month_prefix)
        recent_min = await self.repository.count_recent_questions(
            user_id, now - timedelta(seconds=60)
        )
        raw_events = await self.repository.list_recent_events(user_id, limit=20)

        start_of_day = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
        try:
            files_today = await self.repository.db.documents.count_documents({
                "owner_id": user_id,
                "created_at": {"$gte": start_of_day},
                "content_type": {"$ne": "text/html;source=web"},
            })
            scrapes_today = await self.repository.db.documents.count_documents({
                "owner_id": user_id,
                "created_at": {"$gte": start_of_day},
                "content_type": "text/html;source=web",
            })
        except Exception:
            files_today = 0
            scrapes_today = 0

        events = [
            UsageEventItem(
                id=str(ev["_id"]),
                kind=ev.get("kind", "generation"),
                provider=ev.get("provider", "groq"),
                model=ev.get("model", self.settings.llm_model),
                input_tokens=int(ev.get("input_tokens", 0)),
                output_tokens=int(ev.get("output_tokens", 0)),
                estimated_cost_micro_usd=int(ev.get("estimated_cost_micro_usd", 0)),
                latency_ms=int(ev.get("latency_ms", 0)),
                status=ev.get("status", "ok"),
                created_at=ev.get("created_at", now),
            )
            for ev in raw_events
        ]

        return UsageMeResponse(
            day=day_str,
            questions_today=int(daily.get("questions", 0)) if daily else 0,
            daily_question_limit=self.settings.daily_question_limit,
            questions_this_month=monthly_questions,
            monthly_question_limit=self.settings.monthly_question_limit,
            questions_last_minute=recent_min,
            questions_per_minute_limit=self.settings.questions_per_minute,
            files_today=files_today,
            daily_file_limit=self.settings.daily_file_upload_limit,
            scrapes_today=scrapes_today,
            daily_scrape_limit=self.settings.daily_link_scrape_limit,
            input_tokens_today=int(daily.get("input_tokens", 0)) if daily else 0,
            output_tokens_today=int(daily.get("output_tokens", 0)) if daily else 0,
            embedding_tokens_today=int(daily.get("embedding_tokens", 0)) if daily else 0,
            spent_micro_usd_today=int(daily.get("spent_micro_usd", 0)) if daily else 0,
            recent_events=events,
        )

    async def get_admin_summary(self) -> UsageSummaryResponse:
        day_str = self._today_str()
        agg = await self.repository.get_daily_aggregate(day_str)
        return UsageSummaryResponse(
            day=day_str,
            total_questions_today=agg["total_questions_today"],
            total_input_tokens_today=agg["total_input_tokens_today"],
            total_output_tokens_today=agg["total_output_tokens_today"],
            total_embedding_tokens_today=agg["total_embedding_tokens_today"],
            total_spent_micro_usd_today=agg["total_spent_micro_usd_today"],
            active_users_today=agg["active_users_today"],
        )

