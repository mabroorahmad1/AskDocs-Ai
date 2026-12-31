from bson import ObjectId

from app.core.security import hash_password
from app.features.users.repository import UsersRepository
from app.features.users.schemas import CreateUserRequest, UpdateUserRequest, UserDetailResponse
from app.shared.errors import ConflictError, NotFoundError
from app.shared.pagination import PaginatedResponse, PaginationParams


class UsersService:
    def __init__(self, repository: UsersRepository) -> None:
        self.repository = repository

    async def list_users(
        self, pagination: PaginationParams
    ) -> PaginatedResponse[UserDetailResponse]:
        items, total = await self.repository.list_users(pagination.skip, pagination.limit)
        user_responses = [
            UserDetailResponse(
                id=str(item["_id"]),
                email=item["email_normalized"],
                display_name=item["display_name"],
                role=item["role"],
                is_active=item["is_active"],
                created_at=item["created_at"],
                updated_at=item["updated_at"],
            )
            for item in items
        ]
        pages = (total + pagination.limit - 1) // pagination.limit if total > 0 else 0
        return PaginatedResponse(
            items=user_responses,
            total=total,
            page=pagination.page,
            limit=pagination.limit,
            pages=pages,
        )

    async def create_user(self, payload: CreateUserRequest) -> UserDetailResponse:
        existing = await self.repository.get_by_email(payload.email)
        if existing:
            raise ConflictError("A user with this email already exists")

        pw_hash = hash_password(payload.password)
        created = await self.repository.create_user(
            email=payload.email,
            password_hash=pw_hash,
            display_name=payload.display_name,
            role=payload.role,
        )
        return UserDetailResponse(
            id=str(created["_id"]),
            email=created["email_normalized"],
            display_name=created["display_name"],
            role=created["role"],
            is_active=created["is_active"],
            created_at=created["created_at"],
            updated_at=created["updated_at"],
        )

    async def update_user(self, user_id_str: str, payload: UpdateUserRequest) -> UserDetailResponse:
        try:
            user_id = ObjectId(user_id_str)
        except Exception as e:
            raise NotFoundError("User not found") from e

        fields: dict[str, object] = {}
        if payload.display_name is not None:
            fields["display_name"] = payload.display_name
        if payload.role is not None:
            fields["role"] = payload.role
        if payload.is_active is not None:
            fields["is_active"] = payload.is_active

        updated = await self.repository.update_user(user_id, fields)
        if not updated:
            raise NotFoundError("User not found")

        return UserDetailResponse(
            id=str(updated["_id"]),
            email=updated["email_normalized"],
            display_name=updated["display_name"],
            role=updated["role"],
            is_active=updated["is_active"],
            created_at=updated["created_at"],
            updated_at=updated["updated_at"],
        )

    async def delete_user(self, user_id_str: str) -> None:
        try:
            user_id = ObjectId(user_id_str)
        except Exception as e:
            raise NotFoundError("User not found") from e

        deleted = await self.repository.soft_delete_user(user_id)
        if not deleted:
            raise NotFoundError("User not found")
