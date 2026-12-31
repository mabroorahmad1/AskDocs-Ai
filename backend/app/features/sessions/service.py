import secrets
from datetime import timedelta
from typing import Any

from bson import ObjectId

from app.core.config import get_settings
from app.features.sessions.repository import SessionsRepository
from app.features.sessions.schemas import (
    CreateSessionRequest,
    SessionResponse,
    UpdateSessionRequest,
)
from app.shared.clock import ensure_utc, utc_now
from app.shared.errors import AppError, NotFoundError
from app.shared.pagination import PaginatedResponse, PaginationParams


def _to_session_response(
    doc: dict[str, Any], last_activity_override: Any = None
) -> SessionResponse:
    raw_pinned_at = doc.get("pinned_at")
    return SessionResponse(
        id=str(doc["_id"]),
        owner_id=str(doc["owner_id"]),
        title=doc["title"],
        created_at=ensure_utc(doc["created_at"]),
        last_activity_at=ensure_utc(last_activity_override or doc["last_activity_at"]),
        expires_at=ensure_utc(doc["expires_at"]),
        is_pinned=bool(doc.get("is_pinned", False)),
        pinned_at=ensure_utc(raw_pinned_at) if raw_pinned_at else None,
        widget_enabled=bool(doc.get("widget_enabled", False)),
        widget_public_token=doc.get("widget_public_token"),
    )


class SessionsService:
    def __init__(self, repository: SessionsRepository) -> None:
        self.repository = repository
        self.settings = get_settings()

    async def create_session(
        self, owner_id_str: str, payload: CreateSessionRequest
    ) -> SessionResponse:
        owner_id = ObjectId(owner_id_str)
        now = utc_now()
        expires_at = now + timedelta(days=36500)
        widget_token = f" wdg_{secrets.token_urlsafe(18)}".strip()
        created = await self.repository.create_session(
            owner_id=owner_id,
            title=payload.title,
            expires_at=expires_at,
            widget_public_token=widget_token,
        )
        return _to_session_response(created)

    async def ensure_widget_token(
        self, session_id_str: str, owner_id_str: str
    ) -> SessionResponse:
        try:
            session_id = ObjectId(session_id_str)
            owner_id = ObjectId(owner_id_str)
        except Exception as e:
            raise NotFoundError("Session not found") from e

        session = await self.repository.get_by_id_and_owner(session_id, owner_id)
        if not session:
            raise NotFoundError("Session not found")

        token = session.get("widget_public_token") or f"wdg_{secrets.token_urlsafe(18)}"
        updated = await self.repository.set_widget_token(session_id, owner_id, token, True)
        if not updated:
            raise NotFoundError("Session not found")
        return _to_session_response(updated)

    async def update_session(
        self,
        session_id_str: str,
        owner_id_str: str,
        payload: UpdateSessionRequest,
    ) -> SessionResponse:
        try:
            session_id = ObjectId(session_id_str)
            owner_id = ObjectId(owner_id_str)
        except Exception as e:
            raise NotFoundError("Session not found") from e

        session = await self.repository.get_by_id_and_owner(session_id, owner_id)
        if not session:
            raise NotFoundError("Session not found")

        updates: dict[str, Any] = {}
        if payload.title is not None:
            cleaned_title = payload.title.strip()
            if not cleaned_title:
                raise AppError(400, "INVALID_TITLE", "Session title cannot be empty")
            updates["title"] = cleaned_title

        if payload.is_pinned is not None:
            currently_pinned = bool(session.get("is_pinned", False))
            if payload.is_pinned and not currently_pinned:
                pinned_count = await self.repository.count_pinned_by_owner(owner_id)
                max_pins = self.settings.max_pinned_sessions
                if pinned_count >= max_pins:
                    raise AppError(
                        400,
                        "MAX_PINNED_SESSIONS_REACHED",
                        f"You can pin up to {max_pins} sessions. Unpin a session to pin another.",
                    )
                updates["is_pinned"] = True
                updates["pinned_at"] = utc_now()
            elif not payload.is_pinned and currently_pinned:
                updates["is_pinned"] = False
                updates["pinned_at"] = None

        updated = await self.repository.update_session(session_id, owner_id, updates)
        if not updated:
            raise NotFoundError("Session not found")
        return _to_session_response(updated)

    async def get_and_touch_session(
        self, session_id_str: str, owner_id_str: str
    ) -> SessionResponse:
        try:
            session_id = ObjectId(session_id_str)
            owner_id = ObjectId(owner_id_str)
        except Exception as e:
            raise NotFoundError("Session not found") from e

        session = await self.repository.get_by_id_and_owner(session_id, owner_id)
        now = utc_now()
        if not session:
            raise NotFoundError("Session not found")

        new_expires_at = now + timedelta(days=36500)
        await self.repository.update_activity(session_id, owner_id, now, new_expires_at)
        session["expires_at"] = new_expires_at
        return _to_session_response(session, last_activity_override=now)

    async def list_sessions(
        self, owner_id_str: str, pagination: PaginationParams
    ) -> PaginatedResponse[SessionResponse]:
        owner_id = ObjectId(owner_id_str)
        items, total = await self.repository.list_by_owner(
            owner_id, pagination.skip, pagination.limit
        )
        active_items = [_to_session_response(item) for item in items]

        pages = (total + pagination.limit - 1) // pagination.limit if total > 0 else 0
        return PaginatedResponse(
            items=active_items,
            total=total,
            page=pagination.page,
            limit=pagination.limit,
            pages=pages,
        )

    async def delete_session(self, session_id_str: str, owner_id_str: str) -> None:
        try:
            session_id = ObjectId(session_id_str)
            owner_id = ObjectId(owner_id_str)
        except Exception as e:
            raise NotFoundError("Session not found") from e

        purged = await self.repository.purge_session(owner_id, session_id)
        if not purged:
            raise NotFoundError("Session not found")

    async def sweep_expired_sessions(self) -> int:
        return 0
