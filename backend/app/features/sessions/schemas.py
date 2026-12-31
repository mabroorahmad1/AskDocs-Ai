from datetime import datetime

from pydantic import BaseModel, Field


class CreateSessionRequest(BaseModel):
    title: str = Field(default="Untitled Session", min_length=1, max_length=120)


class UpdateSessionRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    is_pinned: bool | None = None


class SessionResponse(BaseModel):
    id: str
    owner_id: str
    title: str
    created_at: datetime
    last_activity_at: datetime
    expires_at: datetime
    is_pinned: bool = False
    pinned_at: datetime | None = None
    widget_enabled: bool = False
    widget_public_token: str | None = None
