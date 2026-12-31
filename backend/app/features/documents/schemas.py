from datetime import datetime

from pydantic import BaseModel, Field


class ScrapeUrlRequest(BaseModel):
    url: str = Field(..., min_length=4, max_length=2048)
    title: str | None = Field(default=None, max_length=160)


class DocumentResponse(BaseModel):
    id: str
    owner_id: str
    session_id: str
    title: str
    original_filename: str
    content_type: str
    size_bytes: int
    page_count: int
    char_count: int
    chunks_total: int
    status: str
    created_at: datetime


class ChunkDetailResponse(BaseModel):
    id: str
    document_id: str
    document_title: str
    ordinal: int
    text: str
    page_start: int
    page_end: int
    char_start: int
    char_end: int
