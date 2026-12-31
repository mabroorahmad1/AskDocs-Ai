from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_database
from app.features.auth import UserResponse, get_current_user, require_admin
from app.features.usage.repository import UsageRepository
from app.features.usage.schemas import UsageMeResponse, UsageSummaryResponse
from app.features.usage.service import UsageService

router = APIRouter(prefix="/usage", tags=["usage"])


def get_usage_service(
    db: AsyncIOMotorDatabase[dict[str, Any]] = Depends(get_database),
) -> UsageService:
    return UsageService(UsageRepository(db))


@router.get("/me", response_model=UsageMeResponse)
async def get_my_usage(
    current_user: UserResponse = Depends(get_current_user),
    service: UsageService = Depends(get_usage_service),
) -> UsageMeResponse:
    return await service.get_my_usage(current_user.id)


@router.get("/summary", response_model=UsageSummaryResponse)
async def get_usage_summary(
    _admin: UserResponse = Depends(require_admin),
    service: UsageService = Depends(get_usage_service),
) -> UsageSummaryResponse:
    return await service.get_admin_summary()

