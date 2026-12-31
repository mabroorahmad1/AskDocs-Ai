from __future__ import annotations

import asyncio
import logging
import re
import secrets
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.config import get_settings
from app.features.ask.citations import validate_and_reconstruct_citations
from app.features.ask.prompt_builder import build_user_prompt, get_system_prompt
from app.features.ask.sanitizer import sanitize_answer
from app.features.ask.service import _get_refusal_for_question
from app.features.documents import search_chunks
from app.features.sessions.repository import SessionsRepository
from app.features.widget.schemas import (
    WidgetAskRequest,
    WidgetAskResponse,
    WidgetConfigResponse,
)
from app.shared.embedder import Embedder
from app.shared.errors import AppError, NotFoundError
from app.shared.llm_client import LlmClient

logger = logging.getLogger(__name__)

DEFAULT_GREETING_RESPONSE = "Hi! How can I help you today?"

_GREETING_RE = re.compile(
    r"^\s*(?:hi|hello|hey|hi there|hello there|hey there|greetings|"
    r"good\s+(?:morning|afternoon|evening)|howdy|salam|assalam(?:\s*o\s*alaikum|u\s*alaikum)?)"
    r"[\s!.?]*$",
    re.IGNORECASE,
)

_PREAMBLE_RE = re.compile(
    r"^\s*(?:based on|according to)\s+(?:the\s+)?(?:provided\s+|uploaded\s+|session\s+)?"
    r"(?:documents?|passages?|text|context|sources?|information)\s*[,:-]\s*",
    re.IGNORECASE,
)


def is_greeting_query(question: str) -> bool:
    return bool(_GREETING_RE.match(question.strip()))


def format_widget_markdown(text: str) -> str:
    cleaned = text.strip()

    # 1. Strip trailing citation lists, e.g. "[1] nomadstech p.5", or reference sections
    cleaned = re.sub(
        r"(?:\n+\s*(?:###?\s*(?:References?|Sources?)|(?:\*\*)?(?:References?|Sources?)(?:\*\*)?:?)\s*)?(?:\n+\s*\[\d+\][^\n]+)+$",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )

    # 2. Remove leading "Based on the provided documents," preamble and capitalize first letter
    cleaned = _PREAMBLE_RE.sub("", cleaned.strip())
    if cleaned and cleaned[0].islower():
        cleaned = cleaned[0].upper() + cleaned[1:]

    # 3. Remove all bracketed citation markers like [1], [2]
    cleaned = re.sub(r"\s*\[\d+\]", "", cleaned)
    # Fix any space before punctuation left after removing citation markers
    cleaned = re.sub(r"\s+([.,;:!?])", r"\1", cleaned)

    # 4. Ensure headings (### Heading) always start on a new paragraph line
    cleaned = re.sub(r"(?<!\n)\s*(#{1,6}\s+)", r"\n\n\1", cleaned)
    # Split inline bullet or body text immediately following a bold heading
    cleaned = re.sub(r"(#{1,6})\s+\*\*([^*]+)\*\*\s*\*\s+", r"\1 \2\n\n- ", cleaned)
    cleaned = re.sub(r"(#{1,6})\s+\*\*([^*]+)\*\*\s+(?=\S)", r"\1 \2\n\n", cleaned)
    cleaned = re.sub(r"^(#{1,6})\s+\*\*([^*]+)\*\*\s*$", r"\1 \2", cleaned, flags=re.MULTILINE)

    # 5. Ensure inline bullet items (" * **Item" or " - **Item") start on their own line
    cleaned = re.sub(r"(?<=[.!?:])\s+(?:[*-])\s+(?=\*\*|[A-Z])", "\n- ", cleaned)
    cleaned = re.sub(r"\s+\*\s+(\*\*[^*]+\*\*)", r"\n- \1", cleaned)
    cleaned = re.sub(r"^\*\s+", "- ", cleaned, flags=re.MULTILINE)

    # 6. Collapse excessive blank lines
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


class WidgetService:
    def __init__(
        self,
        db: AsyncIOMotorDatabase[dict[str, Any]],
        embedder: Embedder,
        llm_client: LlmClient,
    ) -> None:
        self.db = db
        self.sessions_repo = SessionsRepository(db)
        self.embedder = embedder
        self.llm_client = llm_client
        self.settings = get_settings()

    async def _resolve_widget_session(self, widget_token: str) -> dict[str, Any]:
        session = await self.sessions_repo.get_by_widget_token(widget_token.strip())
        if not session:
            raise NotFoundError("Widget session not found or disabled")
        return session

    async def get_widget_config(self, widget_token: str) -> WidgetConfigResponse:
        session = await self._resolve_widget_session(widget_token)
        doc_count = await self.db.documents.count_documents(
            {
                "owner_id": session["owner_id"],
                "session_id": session["_id"],
                "is_deleted": False,
                "status": "ready",
            }
        )
        return WidgetConfigResponse(
            title=session.get("title", "Organization Knowledge Assistant"),
            documents_count=doc_count,
            active=True,
        )

    async def ask_widget_question(self, payload: WidgetAskRequest) -> WidgetAskResponse:
        session = await self._resolve_widget_session(payload.widget_token)
        owner_id = ObjectId(session["owner_id"])
        session_id = ObjectId(session["_id"])
        question = payload.question.strip()

        if is_greeting_query(question):
            return WidgetAskResponse(
                answerable=True,
                answer=DEFAULT_GREETING_RESPONSE,
                citations=[],
            )

        query_vector = await asyncio.to_thread(self.embedder.embed_query, question)
        chunks = await search_chunks(
            db=self.db,
            owner_id=owner_id,
            session_id=session_id,
            query_vector=query_vector,
            limit=self.settings.top_k,
            query_text=question,
        )

        if not chunks:
            return WidgetAskResponse(
                answerable=False,
                answer=_get_refusal_for_question(question),
                citations=[],
            )

        canary = f"CANARY_{secrets.token_hex(8)}"
        system_prompt = get_system_prompt(canary)
        user_prompt = build_user_prompt(question, chunks)

        try:
            llm_resp = await self.llm_client.generate_answer(system_prompt, user_prompt)
            sanitized = sanitize_answer(llm_resp.content, canary)
            final_text, _citations, answerable = await validate_and_reconstruct_citations(
                db=self.db,
                answer_text=sanitized,
                retrieved_chunks=chunks,
                session_id=session_id,
                owner_id=owner_id,
            )

            if not answerable:
                final_text = _get_refusal_for_question(question)
            else:
                final_text = format_widget_markdown(final_text)

            return WidgetAskResponse(
                answerable=answerable,
                answer=final_text,
                citations=[],
            )
        except AppError as e:
            logger.warning(
                "Widget AppError [%s] for session_id=%s: %s",
                e.code,
                str(session_id),
                e.message,
            )
            raise
        except Exception:
            logger.exception(
                "Widget answer generation failed for session_id=%s",
                str(session_id),
            )
            return WidgetAskResponse(
                answerable=False,
                answer="Unable to complete answer right now. Please try again in a moment.",
                citations=[],
            )
