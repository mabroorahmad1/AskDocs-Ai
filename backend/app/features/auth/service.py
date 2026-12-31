from app.core.security import create_session_token, hash_password, verify_password
from app.features.auth.repository import AuthRepository
from app.features.auth.schemas import UserResponse
from app.shared.errors import ConflictError, UnauthorizedError


class AuthService:
    def __init__(self, repository: AuthRepository) -> None:
        self.repository = repository

    async def register(
        self,
        email: str,
        password: str,
        display_name: str,
    ) -> tuple[str, UserResponse]:
        existing = await self.repository.get_by_email(email)
        if existing is not None:
            raise ConflictError("An account with this email already exists")

        clean_name = display_name.strip()
        if len(clean_name) < 2:
            raise UnauthorizedError("Display name must be at least 2 characters")

        hashed = hash_password(password)
        user = await self.repository.create_user(
            email=email,
            password_hash=hashed,
            display_name=clean_name,
            role="user",
        )
        user_id_str = str(user["_id"])
        token = create_session_token(user_id_str)
        user_response = UserResponse(
            id=user_id_str,
            email=user["email_normalized"],
            display_name=user["display_name"],
            role=user["role"],
            is_active=user["is_active"],
            created_at=user["created_at"],
        )
        return token, user_response

    async def authenticate(self, email: str, password: str) -> tuple[str, UserResponse]:
        user = await self.repository.get_by_email(email)
        if not user or not user.get("is_active", False):
            raise UnauthorizedError("Invalid email or password")

        if not verify_password(password, user["password_hash"]):
            raise UnauthorizedError("Invalid email or password")

        user_id_str = str(user["_id"])
        token = create_session_token(user_id_str)
        user_response = UserResponse(
            id=user_id_str,
            email=user["email_normalized"],
            display_name=user["display_name"],
            role=user["role"],
            is_active=user["is_active"],
            created_at=user["created_at"],
        )
        return token, user_response

    async def get_user_by_id(self, user_id: str) -> UserResponse:
        user = await self.repository.get_by_id(user_id)
        if not user or not user.get("is_active", False):
            raise UnauthorizedError("User session is inactive or invalid")

        return UserResponse(
            id=str(user["_id"]),
            email=user["email_normalized"],
            display_name=user["display_name"],
            role=user["role"],
            is_active=user["is_active"],
            created_at=user["created_at"],
        )

    async def refresh_token(self, user_id: str) -> tuple[str, UserResponse]:
        user_response = await self.get_user_by_id(user_id)
        new_token = create_session_token(user_response.id)
        return new_token, user_response

    async def change_password(
        self, user_id: str, current_password: str, new_password: str
    ) -> None:
        user = await self.repository.get_by_id(user_id)
        if not user or not user.get("is_active", False):
            raise UnauthorizedError("User session is inactive or invalid")

        if not verify_password(current_password, user["password_hash"]):
            raise UnauthorizedError("Current password is incorrect")

        if len(new_password) < 8:
            raise UnauthorizedError("New password must be at least 8 characters")

        new_hash = hash_password(new_password)
        await self.repository.update_password(user["_id"], new_hash)
