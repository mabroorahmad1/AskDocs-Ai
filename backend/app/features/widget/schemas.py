from pydantic import BaseModel, Field

from app.features.ask.schemas import CitationResponse


class WidgetConfigResponse(BaseModel):
    title: str
    documents_count: int
    active: bool


class WidgetAskRequest(BaseModel):
    widget_token: str = Field(..., min_length=6, max_length=128)
    question: str = Field(..., min_length=1, max_length=500)


class WidgetAskResponse(BaseModel):
    answerable: bool
    answer: str
    citations: list[CitationResponse]
