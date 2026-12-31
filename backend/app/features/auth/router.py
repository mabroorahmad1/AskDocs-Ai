from typing import Literal

from fastapi import APIRouter, Depends, Response, status

from app.core.config import get_settings
from app.core.rate_limiter import limit_auth_requests
from app.features.auth.dependencies import get_auth_service, get_current_user
from app.features.auth.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    UserResponse,
)
from app.features.auth.service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_session_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    max_age_seconds = settings.session_hours * 3600
    is_secure = settings.app_env != "development"
    # When deployed over HTTPS cross-domain, SameSite must be "none" with Secure=True
    samesite_val: Literal["none", "lax"] = "none" if is_secure else "lax"
    response.set_cookie(
        key="session_token",
        value=token,
        max_age=max_age_seconds,
        httponly=True,
        secure=is_secure,
        samesite=samesite_val,
        path="/",
    )


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_auth_requests("register"))],
)
async def register(
    payload: RegisterRequest,
    response: Response,
    service: AuthService = Depends(get_auth_service),
) -> UserResponse:
    token, user = await service.register(
        email=payload.email,
        password=payload.password,
        display_name=payload.display_name,
    )
    _set_session_cookie(response, token)
    user.access_token = token
    return user


@router.post(
    "/login",
    response_model=UserResponse,
    dependencies=[Depends(limit_auth_requests("login"))],
)
async def login(
    payload: LoginRequest,
    response: Response,
    service: AuthService = Depends(get_auth_service),
) -> UserResponse:
    token, user = await service.authenticate(payload.email, payload.password)
    _set_session_cookie(response, token)
    user.access_token = token
    return user


@router.post(
    "/change-password",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(limit_auth_requests("change_password"))],
)
async def change_password(
    payload: ChangePasswordRequest,
    current_user: UserResponse = Depends(get_current_user),
    service: AuthService = Depends(get_auth_service),
) -> dict[str, str]:
    await service.change_password(
        user_id=current_user.id,
        current_password=payload.current_password,
        new_password=payload.new_password,
    )
    return {"message": "Password changed successfully"}


@router.post("/refresh", response_model=UserResponse)
async def refresh(
    response: Response,
    current_user: UserResponse = Depends(get_current_user),
    service: AuthService = Depends(get_auth_service),
) -> UserResponse:
    token, user = await service.refresh_token(current_user.id)
    _set_session_cookie(response, token)
    user.access_token = token
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response) -> None:
    settings = get_settings()
    is_secure = settings.app_env != "development"
    samesite_val: Literal["none", "lax"] = "none" if is_secure else "lax"
    response.delete_cookie(
        key="session_token",
        path="/",
        secure=is_secure,
        samesite=samesite_val,
    )


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: UserResponse = Depends(get_current_user)) -> UserResponse:
    return current_user
