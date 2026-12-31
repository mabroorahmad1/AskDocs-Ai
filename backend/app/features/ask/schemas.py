from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    conversation_id: str | None = None
    document_ids: list[str] | None = None
    edit_message_id: str | None = None


class CitationResponse(BaseModel):
    number: int
    document_id: str
    document_title: str
    chunk_id: str
    page_start: int
    page_end: int
    quote: str


class UsageStats(BaseModel):
    input_tokens: int
    output_tokens: int
    latency_ms: int


class ContextWindowStats(BaseModel):
    turns_used: int = 0
    max_turns: int = 6
    chars_used: int = 0
    max_chars: int = 4000


class AskResponse(BaseModel):
    message_id: str
    user_message_id: str | None = None
    conversation_id: str
    answerable: bool
    answer: str
    citations: list[CitationResponse]
    usage: UsageStats
    context_window: ContextWindowStats | None = None


class MessageResponse(BaseModel):
    id: str
    role: str
    content: str
    answerable: bool
    citations: list[CitationResponse]
    created_at: datetime
    versions: list[dict[str, Any]] | None = None
    edit_count: int = 0
    context_turns_used: int = 0


class ConversationResponse(BaseModel):
    id: str
    session_id: str
    title: str
    last_message_at: datetime
    context_window: ContextWindowStats | None = None
