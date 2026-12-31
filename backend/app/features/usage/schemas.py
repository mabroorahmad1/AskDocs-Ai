from datetime import datetime

from pydantic import BaseModel


class UsageEventItem(BaseModel):
    id: str
    kind: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    estimated_cost_micro_usd: int
    latency_ms: int
    status: str
    created_at: datetime


class UsageMeResponse(BaseModel):
    day: str
    questions_today: int
    daily_question_limit: int
    questions_this_month: int = 0
    monthly_question_limit: int = 930
    questions_last_minute: int
    questions_per_minute_limit: int
    files_today: int = 0
    daily_file_limit: int = 5
    scrapes_today: int = 0
    daily_scrape_limit: int = 3
    input_tokens_today: int
    output_tokens_today: int
    embedding_tokens_today: int
    spent_micro_usd_today: int
    recent_events: list[UsageEventItem]


class UsageSummaryResponse(BaseModel):
    day: str
    total_questions_today: int
    total_input_tokens_today: int
    total_output_tokens_today: int
    total_embedding_tokens_today: int
    total_spent_micro_usd_today: int
    active_users_today: int

