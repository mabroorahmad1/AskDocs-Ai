from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_ENV = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(_BACKEND_ENV), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Environment & Server
    app_env: str = "development"
    log_level: str = "INFO"

    # Secrets and credentials — loaded strictly from .env / environment variables.
    # No credentials, tokens, or API keys are hardcoded in the codebase.
    mongo_uri: str = ""
    mongo_db: str = "ask_docs"
    jwt_secret: str = ""
    groq_api_key: str = ""

    # Server settings
    cors_origins: str = (
        "http://localhost:3000,http://127.0.0.1:3000,"
        "http://localhost:5173,http://127.0.0.1:5173,"
        "https://askdocs-api-fi1i.onrender.com"
    )
    session_hours: int = 24
    session_inactivity_hours: int = 24
    session_cleanup_interval_minutes: int = 15

    # LLM Provider
    llm_provider: str = "groq"
    llm_model: str = "qwen/qwen3.8-27b"
    max_output_tokens: int = 800

    # Embedding Provider
    embedding_provider: str = "fastembed"  # "fastembed" | "huggingface"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dimension: int = 384
    hf_api_token: str = ""

    # Vector Retrieval Choke Point
    vector_index_name: str = "vector_index"
    top_k: int = 8
    candidate_multiplier: int = 10
    min_score: float = 0.60

    # Limits & Quotas
    questions_per_minute: int = 10
    daily_question_limit: int = 30
    monthly_question_limit: int = 930
    daily_file_upload_limit: int = 5
    daily_link_scrape_limit: int = 3
    max_concurrent_llm_calls: int = 8
    max_pinned_sessions: int = 3

    # Session Context Window Limits
    context_window_max_turns: int = 6
    context_window_max_chars: int = 4000

    # Ingestion & PDF Caps
    max_file_size_bytes: int = 20 * 1024 * 1024  # 20 MB
    max_pdf_pages: int = 300
    max_extracted_characters: int = 2_000_000
    user_max_documents: int = 50
    user_max_storage_bytes: int = 200 * 1024 * 1024  # 200 MB

    # Web Scraping & Rendering Engine
    playwright_enabled: bool = False
    playwright_timeout_ms: int = 15000
    playwright_max_scrolls: int = 3
    jina_reader_enabled: bool = True
    jina_reader_timeout_s: float = 12.0
    jina_api_key: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
