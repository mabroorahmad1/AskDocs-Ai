from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import get_settings

password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return password_hasher.verify(hashed_password, plain_password)
    except VerifyMismatchError:
        return False


def _get_jwt_secret() -> str:
    settings = get_settings()
    secret = (settings.jwt_secret or "").strip()
    if not secret:
        raise RuntimeError(
            "JWT_SECRET environment variable is required and cannot be empty. "
            "Set it in backend/.env."
        )
    return secret


def create_session_token(user_id: str) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expiration = now + timedelta(hours=settings.session_hours)

    payload = {
        "sub": user_id,
        "iat": int(now.timestamp()),
        "exp": int(expiration.timestamp()),
        "jti": str(uuid4()),
    }
    return jwt.encode(payload, _get_jwt_secret(), algorithm="HS256")


def decode_session_token(token: str) -> dict[str, str | int]:
    try:
        payload = jwt.decode(token, _get_jwt_secret(), algorithms=["HS256"])
        return payload
    except jwt.PyJWTError as e:
        raise ValueError("Invalid or expired session token") from e
