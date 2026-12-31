from __future__ import annotations

from typing import Any

from fastapi import Cookie, Depends, Header
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_database
from app.core.security import decode_session_token
from app.features.auth.repository import AuthRepository
from app.features.auth.schemas import UserResponse
from app.features.auth.service import AuthService
from app.shared.errors import ForbiddenError, UnauthorizedError


def get_auth_service(
    db: AsyncIOMotorDatabase[dict[str, Any]] = Depends(get_database),
) -> AuthService:
    repository = AuthRepository(db)
    return AuthService(repository)


async def get_current_user(
    session_token: str | None = Cookie(default=None),
    authorization: str | None = Header(default=None),
    service: AuthService = Depends(get_auth_service),
) -> UserResponse:
    token: str | None = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ", 1)[1].strip()
    elif session_token:
        token = session_token.strip()

    if not token:
        raise UnauthorizedError("Missing authentication session")

    try:
        payload = decode_session_token(token)
    except ValueError as e:
        raise UnauthorizedError("Invalid or expired session") from e

    user_id = str(payload.get("sub", ""))
    if not user_id:
        raise UnauthorizedError("Invalid session payload")

    user = await service.get_user_by_id(user_id)
    user.access_token = token
    return user


async def require_admin(
    current_user: UserResponse = Depends(get_current_user),
) -> UserResponse:
    if current_user.role != "admin":
        raise ForbiddenError("Admin access required")
    return current_user

