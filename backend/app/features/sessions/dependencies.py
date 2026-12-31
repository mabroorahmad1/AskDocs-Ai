from __future__ import annotations

from typing import Any

from fastapi import Depends, Header
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_database
from app.features.auth import UserResponse, get_current_user
from app.features.sessions.repository import SessionsRepository
from app.features.sessions.schemas import SessionResponse
from app.features.sessions.service import SessionsService
from app.shared.errors import NotFoundError


def get_sessions_service(
    db: AsyncIOMotorDatabase[dict[str, Any]] = Depends(get_database),
) -> SessionsService:
    repository = SessionsRepository(db)
    return SessionsService(repository)


async def get_active_session(
    x_session_id: str | None = Header(default=None, alias="X-Session-ID"),
    current_user: UserResponse = Depends(get_current_user),
    service: SessionsService = Depends(get_sessions_service),
) -> SessionResponse:
    if not x_session_id:
        raise NotFoundError("Session ID header (X-Session-ID) is required")

    return await service.get_and_touch_session(x_session_id, current_user.id)

