from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from starlette.requests import Request

from app.features.widget.router import (
    _RATE_BUCKETS,
    _enforce_widget_rate_limit,
    _get_client_ip,
)
from app.features.widget.schemas import WidgetAskRequest
from app.features.widget.service import (
    DEFAULT_GREETING_RESPONSE,
    WidgetService,
    format_widget_markdown,
    is_greeting_query,
)
from app.main import app
from app.shared.errors import AppError, NotFoundError


def _make_request(
    client_host: str = "100.64.0.1",
    headers: list[tuple[bytes, bytes]] | None = None,
) -> Request:
    scope: dict[str, Any] = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/widget/ask",
        "headers": headers or [],
        "client": (client_host, 12345),
    }
    return Request(scope)


def test_widget_client_ip_prefers_forwarded_for() -> None:
    req = _make_request(
        client_host="100.64.0.6",
        headers=[(b"x-forwarded-for", b"203.0.113.42, 100.64.0.6")],
    )
    assert _get_client_ip(req) == "203.0.113.42"


def test_widget_rate_limit_isolates_proxied_visitors() -> None:
    _RATE_BUCKETS.clear()
    visitor_a = _make_request(
        client_host="100.64.0.6",
        headers=[(b"x-forwarded-for", b"198.51.100.10")],
    )
    visitor_b = _make_request(
        client_host="100.64.0.6",
        headers=[(b"x-forwarded-for", b"198.51.100.20")],
    )

    for _ in range(20):
        _enforce_widget_rate_limit(visitor_a)

    with pytest.raises(AppError) as exc_info:
        _enforce_widget_rate_limit(visitor_a)
    assert exc_info.value.code == "WIDGET_RATE_LIMITED"

    # Second visitor behind the same Railway proxy IP is unaffected
    _enforce_widget_rate_limit(visitor_b)
    _RATE_BUCKETS.clear()


def test_format_widget_markdown_strips_preamble_and_citations() -> None:
    raw = (
        "Based on the provided documents: revenue grew 24% [1].\n\n"
        "References:\n[1] report.pdf p.2"
    )
    formatted = format_widget_markdown(raw)
    assert formatted == "Revenue grew 24%."
    assert "[1]" not in formatted
    assert "References" not in formatted


def test_is_greeting_query() -> None:
    assert is_greeting_query("Hello!")
    assert is_greeting_query("Assalam o alaikum")
    assert not is_greeting_query("What is the refund policy?")


@pytest.mark.asyncio
async def test_widget_service_greeting_and_missing_token() -> None:
    db = MagicMock()
    embedder = MagicMock()
    llm_client = MagicMock()
    service = WidgetService(db=db, embedder=embedder, llm_client=llm_client)

    service.sessions_repo.get_by_widget_token = AsyncMock(return_value=None)  # type: ignore[method-assign]
    with pytest.raises(NotFoundError):
        await service.ask_widget_question(
            WidgetAskRequest(widget_token="wdg_invalid_token", question="Hello")
        )

    fake_session = {
        "_id": "507f1f77bcf86cd799439011",
        "owner_id": "507f1f77bcf86cd799439012",
        "title": "Docs",
    }
    service.sessions_repo.get_by_widget_token = AsyncMock(return_value=fake_session)  # type: ignore[method-assign]
    resp = await service.ask_widget_question(
        WidgetAskRequest(widget_token="wdg_valid_token", question="Hi there!")
    )
    assert resp.answerable is True
    assert resp.answer == DEFAULT_GREETING_RESPONSE
    embedder.embed_query.assert_not_called()


def test_widget_js_route_registered_in_app() -> None:
    paths = [getattr(route, "path", "") for route in app.routes]
    assert "/widget.js" in paths
