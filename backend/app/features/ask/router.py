from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_database
from app.features.ask.repository import AskRepository
from app.features.ask.schemas import (
    AskRequest,
    AskResponse,
    ConversationResponse,
    MessageResponse,
)
from app.features.ask.service import AskService
from app.features.auth import UserResponse, get_current_user
from app.features.sessions import SessionResponse, get_active_session
from app.shared.embedder import Embedder, get_embedder
from app.shared.llm_client import LlmClient, get_llm_client

router = APIRouter(prefix="", tags=["ask"])


def get_ask_service(
    db: AsyncIOMotorDatabase[dict[str, Any]] = Depends(get_database),
    embedder: Embedder = Depends(get_embedder),
    llm_client: LlmClient = Depends(get_llm_client),
) -> AskService:
    repo = AskRepository(db)
    return AskService(db, repo, embedder, llm_client)


@router.post("/ask", response_model=AskResponse)
async def ask_question(
    payload: AskRequest,
    current_user: UserResponse = Depends(get_current_user),
    active_session: SessionResponse = Depends(get_active_session),
    service: AskService = Depends(get_ask_service),
) -> AskResponse:
    return await service.answer_question(
        owner_id_str=current_user.id,
        session_id_str=active_session.id,
        payload=payload,
    )


@router.post("/ask/stream")
async def ask_question_stream(
    payload: AskRequest,
    current_user: UserResponse = Depends(get_current_user),
    active_session: SessionResponse = Depends(get_active_session),
    service: AskService = Depends(get_ask_service),
) -> StreamingResponse:
    await service.validate_stream_preconditions(
        owner_id_str=current_user.id,
        session_id_str=active_session.id,
        payload=payload,
    )
    generator = service.stream_answer_question(
        owner_id_str=current_user.id,
        session_id_str=active_session.id,
        payload=payload,
        prevalidated=True,
    )
    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "Content-Encoding": "none",
        },
    )


@router.get("/conversations", response_model=list[ConversationResponse])
async def list_conversations(
    current_user: UserResponse = Depends(get_current_user),
    active_session: SessionResponse = Depends(get_active_session),
    service: AskService = Depends(get_ask_service),
) -> list[ConversationResponse]:
    return await service.list_conversations(
        owner_id_str=current_user.id,
        session_id_str=active_session.id,
    )


@router.get("/conversations/{conversation_id}", response_model=list[MessageResponse])
async def get_conversation_messages(
    conversation_id: str,
    current_user: UserResponse = Depends(get_current_user),
    active_session: SessionResponse = Depends(get_active_session),
    service: AskService = Depends(get_ask_service),
) -> list[MessageResponse]:
    return await service.get_messages(
        owner_id_str=current_user.id,
        session_id_str=active_session.id,
        conv_id_str=conversation_id,
    )
