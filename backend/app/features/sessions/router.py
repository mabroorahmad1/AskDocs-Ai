from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_database
from app.features.auth import UserResponse, get_current_user
from app.features.sessions.repository import SessionsRepository
from app.features.sessions.schemas import (
    CreateSessionRequest,
    SessionResponse,
    UpdateSessionRequest,
)
from app.features.sessions.service import SessionsService
from app.shared.pagination import PaginatedResponse, PaginationParams

router = APIRouter(prefix="/sessions", tags=["sessions"])


def get_sessions_service(
    db: AsyncIOMotorDatabase[dict[str, Any]] = Depends(get_database),
) -> SessionsService:
    repository = SessionsRepository(db)
    return SessionsService(repository)


@router.post("", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
async def create_session(
    payload: CreateSessionRequest,
    current_user: UserResponse = Depends(get_current_user),
    service: SessionsService = Depends(get_sessions_service),
) -> SessionResponse:
    return await service.create_session(current_user.id, payload)


@router.get("", response_model=PaginatedResponse[SessionResponse])
async def list_sessions(
    pagination: PaginationParams = Depends(),
    current_user: UserResponse = Depends(get_current_user),
    service: SessionsService = Depends(get_sessions_service),
) -> PaginatedResponse[SessionResponse]:
    return await service.list_sessions(current_user.id, pagination)


@router.get("/{session_id}", response_model=SessionResponse)
async def get_session(
    session_id: str,
    current_user: UserResponse = Depends(get_current_user),
    service: SessionsService = Depends(get_sessions_service),
) -> SessionResponse:
    return await service.get_and_touch_session(session_id, current_user.id)


@router.patch("/{session_id}", response_model=SessionResponse)
async def update_session(
    session_id: str,
    payload: UpdateSessionRequest,
    current_user: UserResponse = Depends(get_current_user),
    service: SessionsService = Depends(get_sessions_service),
) -> SessionResponse:
    return await service.update_session(session_id, current_user.id, payload)


@router.post("/{session_id}/widget-token", response_model=SessionResponse)
async def generate_widget_token(
    session_id: str,
    current_user: UserResponse = Depends(get_current_user),
    service: SessionsService = Depends(get_sessions_service),
) -> SessionResponse:
    return await service.ensure_widget_token(session_id, current_user.id)


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(
    session_id: str,
    current_user: UserResponse = Depends(get_current_user),
    service: SessionsService = Depends(get_sessions_service),
) -> None:
    await service.delete_session(session_id, current_user.id)

