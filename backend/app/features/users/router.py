from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_database
from app.features.auth import UserResponse, require_admin
from app.features.users.repository import UsersRepository
from app.features.users.schemas import CreateUserRequest, UpdateUserRequest, UserDetailResponse
from app.features.users.service import UsersService
from app.shared.pagination import PaginatedResponse, PaginationParams

router = APIRouter(prefix="/users", tags=["users"])


def get_users_service(
    db: AsyncIOMotorDatabase[dict[str, Any]] = Depends(get_database),
) -> UsersService:
    repository = UsersRepository(db)
    return UsersService(repository)


@router.get("", response_model=PaginatedResponse[UserDetailResponse])
async def list_users(
    pagination: PaginationParams = Depends(),
    _: UserResponse = Depends(require_admin),
    service: UsersService = Depends(get_users_service),
) -> PaginatedResponse[UserDetailResponse]:
    return await service.list_users(pagination)


@router.post("", response_model=UserDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: CreateUserRequest,
    _: UserResponse = Depends(require_admin),
    service: UsersService = Depends(get_users_service),
) -> UserDetailResponse:
    return await service.create_user(payload)


@router.patch("/{user_id}", response_model=UserDetailResponse)
async def update_user(
    user_id: str,
    payload: UpdateUserRequest,
    _: UserResponse = Depends(require_admin),
    service: UsersService = Depends(get_users_service),
) -> UserDetailResponse:
    return await service.update_user(user_id, payload)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: str,
    _: UserResponse = Depends(require_admin),
    service: UsersService = Depends(get_users_service),
) -> None:
    await service.delete_user(user_id)

