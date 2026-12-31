from __future__ import annotations

import time
from collections import defaultdict
from typing import Any

from fastapi import APIRouter, Depends, Request
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_database
from app.features.widget.schemas import (
    WidgetAskRequest,
    WidgetAskResponse,
    WidgetConfigResponse,
)
from app.features.widget.service import WidgetService
from app.shared.embedder import Embedder, get_embedder
from app.shared.errors import AppError
from app.shared.llm_client import LlmClient, get_llm_client

router = APIRouter(prefix="/widget", tags=["widget"])

_RATE_BUCKETS: dict[str, list[float]] = defaultdict(list)
_MAX_REQ_PER_MIN = 20


def _get_client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        first_ip = forwarded_for.split(",")[0].strip()
        if first_ip:
            return first_ip
    real_ip = request.headers.get("x-real-ip")
    if real_ip and real_ip.strip():
        return real_ip.strip()
    return request.client.host if request.client else "unknown"


def _enforce_widget_rate_limit(request: Request) -> None:
    client_ip = _get_client_ip(request)
    now = time.monotonic()
    window = [t for t in _RATE_BUCKETS[client_ip] if now - t < 60.0]
    if len(window) >= _MAX_REQ_PER_MIN:
        _RATE_BUCKETS[client_ip] = window
        raise AppError(
            429,
            "WIDGET_RATE_LIMITED",
            "Too many questions sent from this address. Please wait a moment.",
        )
    window.append(now)
    _RATE_BUCKETS[client_ip] = window

    # Prune inactive buckets to prevent unbounded memory growth
    if len(_RATE_BUCKETS) > 1000:
        stale_keys = [
            ip for ip, ts_list in _RATE_BUCKETS.items() if not ts_list or now - ts_list[-1] >= 60.0
        ]
        for key in stale_keys:
            _RATE_BUCKETS.pop(key, None)


def get_widget_service(
    db: AsyncIOMotorDatabase[dict[str, Any]] = Depends(get_database),
    embedder: Embedder = Depends(get_embedder),
    llm_client: LlmClient = Depends(get_llm_client),
) -> WidgetService:
    return WidgetService(db=db, embedder=embedder, llm_client=llm_client)


@router.get("/config/{widget_token}", response_model=WidgetConfigResponse)
async def get_widget_config(
    widget_token: str,
    service: WidgetService = Depends(get_widget_service),
) -> WidgetConfigResponse:
    return await service.get_widget_config(widget_token)


@router.post("/ask", response_model=WidgetAskResponse)
async def ask_widget(
    payload: WidgetAskRequest,
    request: Request,
    service: WidgetService = Depends(get_widget_service),
) -> WidgetAskResponse:
    _enforce_widget_rate_limit(request)
    return await service.ask_widget_question(payload)
