from __future__ import annotations

import asyncio
import json
import logging
import re
import secrets
import time
from collections.abc import AsyncGenerator
from dataclasses import dataclass
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.config import get_settings
from app.features.ask.citations import validate_and_reconstruct_citations
from app.features.ask.prompt_builder import build_user_prompt, get_system_prompt
from app.features.ask.query_rewriter import (
    extract_prior_user_questions,
    rewrite_followup_query,
)
from app.features.ask.repository import (
    AskRepository,
    ContextWindowPersistPayload,
    MessagePersistPayload,
)
from app.features.ask.sanitizer import sanitize_answer
from app.features.ask.schemas import (
    AskRequest,
    AskResponse,
    CitationResponse,
    ContextWindowStats,
    ConversationResponse,
    MessageResponse,
    UsageStats,
)
from app.features.documents import RetrievedChunk, resolve_document_scope, search_chunks
from app.features.usage import UsageService, create_usage_service
from app.shared.clock import utc_now
from app.shared.embedder import Embedder
from app.shared.errors import AppError, NotFoundError
from app.shared.llm_client import LlmClient

logger = logging.getLogger(__name__)

UNANSWERABLE_REFUSAL = (
    "I cannot answer this question because it is not covered "
    "in the documents provided in this session."
)
UNANSWERABLE_REFUSAL_URDU = (
    "میں اس سوال کا جواب نہیں دے سکتا کیونکہ یہ اس سیشن میں "
    "فراہم کردہ دستاویزات میں شامل نہیں ہے۔"
)
UNANSWERABLE_REFUSAL_ARABIC = (
    "لا يمكنني الإجابة على هذا السؤال لأنه غير مشمول في "
    "المستندات المقدمة في هذه الجلسة."
)
MAX_QUESTION_LENGTH = 500
MAX_QUESTION_EDITS = 3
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
_URDU_SPECIFIC_RE = re.compile(r"[ٹڈڑںہےگچپژک]")
_ARABIC_SCRIPT_RE = re.compile(
    r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]"
)


def _is_greeting_query(question: str) -> bool:
    return bool(_GREETING_RE.match(question.strip()))


def _strip_meta_preamble(text: str) -> str:
    cleaned = _PREAMBLE_RE.sub("", text.strip())
    if cleaned and cleaned[0].islower():
        cleaned = cleaned[0].upper() + cleaned[1:]
    return cleaned


def _get_refusal_for_question(question: str) -> str:
    if _URDU_SPECIFIC_RE.search(question):
        return UNANSWERABLE_REFUSAL_URDU
    if _ARABIC_SCRIPT_RE.search(question):
        return UNANSWERABLE_REFUSAL_ARABIC
    return UNANSWERABLE_REFUSAL


@dataclass(frozen=True)
class RetrievalContext:
    owner_id: ObjectId
    session_id: ObjectId
    conv_id: ObjectId
    payload: AskRequest
    user_msg_id: ObjectId
    existing_user_msg: dict[str, Any] | None
    edit_obj_id: ObjectId | None
    chunks: list[RetrievedChunk]
    conversation_history: list[dict[str, str]]
    context_chars_used: int


@dataclass(frozen=True)
class GenerationOutput:
    raw_text: str
    canary: str
    input_tokens: int
    output_tokens: int
    latency_ms: int


def _format_version_entry(
    question: str,
    resp_id: str,
    content: str,
    answerable: bool,
    citations: list[dict[str, Any]],
    created_at_iso: str,
) -> dict[str, Any]:
    return {
        "question": question,
        "response": {
            "id": resp_id,
            "role": "assistant",
            "content": content,
            "answerable": answerable,
            "citations": citations,
            "created_at": created_at_iso,
        },
    }


def _extract_initial_version(
    existing_user_msg: dict[str, Any],
    existing_assistant_msg: dict[str, Any] | None,
) -> dict[str, Any]:
    if not existing_assistant_msg:
        return _format_version_entry(
            question=existing_user_msg["content"],
            resp_id=str(ObjectId()),
            content="",
            answerable=True,
            citations=[],
            created_at_iso=utc_now().isoformat(),
        )
    raw_created = existing_assistant_msg.get("created_at")
    created_iso = (
        raw_created.isoformat()
        if raw_created is not None and hasattr(raw_created, "isoformat")
        else str(raw_created or utc_now().isoformat())
    )
    return _format_version_entry(
        question=existing_user_msg["content"],
        resp_id=str(existing_assistant_msg["_id"]),
        content=existing_assistant_msg.get("content", ""),
        answerable=existing_assistant_msg.get("answerable", True),
        citations=existing_assistant_msg.get("citations", []),
        created_at_iso=created_iso,
    )


class AskService:
    def __init__(
        self,
        db: AsyncIOMotorDatabase[dict[str, Any]],
        repository: AskRepository,
        embedder: Embedder,
        llm_client: LlmClient,
        usage_service: UsageService | None = None,
    ) -> None:
        self.db = db
        self.repository = repository
        self.embedder = embedder
        self.llm_client = llm_client
        self.usage_service = usage_service or create_usage_service(db)
        self.settings = get_settings()

    async def _resolve_edit_target(
        self,
        owner_id: ObjectId,
        session_id: ObjectId,
        payload: AskRequest,
    ) -> tuple[dict[str, Any] | None, ObjectId | None]:
        if not payload.edit_message_id:
            return None, None
        try:
            edit_obj_id = ObjectId(payload.edit_message_id)
        except Exception as e:
            raise AppError(400, "INVALID_MESSAGE_ID", "Invalid edit message ID") from e
        existing_msg = await self.repository.messages.find_one({
            "_id": edit_obj_id,
            "owner_id": owner_id,
            "session_id": session_id,
            "role": "user",
        })
        if not existing_msg:
            raise NotFoundError("Message to edit not found")
        if existing_msg.get("edit_count", 0) >= MAX_QUESTION_EDITS:
            raise AppError(
                400,
                "MAX_EDITS_EXCEEDED",
                "A question can only be edited a maximum of 3 times",
            )
        return existing_msg, edit_obj_id

    async def _persist_edited_answer(
        self,
        ctx: RetrievalContext,
        final_text: str,
        answerable: bool,
        cit_dicts: list[dict[str, Any]],
    ) -> ObjectId:
        assert ctx.existing_user_msg is not None and ctx.edit_obj_id is not None
        existing_assistant_msg = await self.repository.messages.find_one(
            {
                "conversation_id": ctx.conv_id,
                "session_id": ctx.session_id,
                "role": "assistant",
                "created_at": {"$gte": ctx.existing_user_msg["created_at"]},
            },
            sort=[("created_at", 1)],
        )
        versions = list(ctx.existing_user_msg.get("versions") or [])
        if not versions:
            versions.append(
                _extract_initial_version(ctx.existing_user_msg, existing_assistant_msg)
            )

        new_resp_id = (
            str(existing_assistant_msg["_id"])
            if existing_assistant_msg
            else str(ObjectId())
        )
        versions.append(
            _format_version_entry(
                question=ctx.payload.question,
                resp_id=new_resp_id,
                content=final_text,
                answerable=answerable,
                citations=cit_dicts,
                created_at_iso=utc_now().isoformat(),
            )
        )

        new_edit_count = ctx.existing_user_msg.get("edit_count", 0) + 1
        await self.repository.update_message_versions(
            message_id=ctx.edit_obj_id,
            content=ctx.payload.question,
            versions=versions,
            edit_count=new_edit_count,
        )

        if existing_assistant_msg:
            await self.repository.messages.update_one(
                {"_id": existing_assistant_msg["_id"]},
                {
                    "$set": {
                        "content": final_text,
                        "answerable": answerable,
                        "citations": cit_dicts,
                        "updated_at": utc_now(),
                    }
                },
            )
            return ObjectId(existing_assistant_msg["_id"])

        return await self.repository.save_message(
            MessagePersistPayload(
                owner_id=ctx.owner_id,
                session_id=ctx.session_id,
                conversation_id=ctx.conv_id,
                role="assistant",
                content=final_text,
                answerable=answerable,
                citations=cit_dicts,
            )
        )

    def _build_context_window(
        self, prior_msgs: list[dict[str, Any]]
    ) -> tuple[list[dict[str, str]], int]:
        max_turns = self.settings.context_window_max_turns
        max_chars = self.settings.context_window_max_chars
        selected_reversed: list[dict[str, str]] = []
        chars_used = 0

        for msg in reversed(prior_msgs):
            if len(selected_reversed) >= max_turns:
                break
            role = str(msg.get("role", "user"))
            content = str(msg.get("content", "")).strip()
            if not content:
                continue
            remaining = max_chars - chars_used
            if remaining <= 0:
                break
            if len(content) > remaining:
                if remaining < 100:
                    break
                content = content[:remaining].rstrip() + "..."
            selected_reversed.append({"role": role, "content": content})
            chars_used += len(content)

        selected_reversed.reverse()
        return selected_reversed, chars_used

    def _compute_updated_context_stats(
        self,
        ctx: RetrievalContext,
        assistant_text: str,
    ) -> tuple[list[dict[str, str]], ContextWindowStats]:
        synthetic_msgs: list[dict[str, Any]] = [
            *ctx.conversation_history,
            {"role": "user", "content": ctx.payload.question.strip()},
            {"role": "assistant", "content": assistant_text.strip()},
        ]
        updated_turns, updated_chars = self._build_context_window(synthetic_msgs)
        stats = ContextWindowStats(
            turns_used=len(updated_turns),
            max_turns=self.settings.context_window_max_turns,
            chars_used=updated_chars,
            max_chars=self.settings.context_window_max_chars,
        )
        return updated_turns, stats

    async def _persist_answer(
        self,
        ctx: RetrievalContext,
        final_text: str,
        answerable: bool,
        cit_dicts: list[dict[str, Any]],
    ) -> tuple[ObjectId, ContextWindowStats]:
        updated_turns, context_stats = self._compute_updated_context_stats(
            ctx, final_text
        )
        await self.repository.update_conversation_context(
            conversation_id=ctx.conv_id,
            payload=ContextWindowPersistPayload(
                turns=updated_turns,
                chars_used=context_stats.chars_used,
                max_turns=context_stats.max_turns,
                max_chars=context_stats.max_chars,
            ),
        )

        if ctx.existing_user_msg is not None and ctx.edit_obj_id is not None:
            msg_id = await self._persist_edited_answer(
                ctx, final_text, answerable, cit_dicts
            )
        else:
            msg_id = await self.repository.save_message(
                MessagePersistPayload(
                    owner_id=ctx.owner_id,
                    session_id=ctx.session_id,
                    conversation_id=ctx.conv_id,
                    role="assistant",
                    content=final_text,
                    answerable=answerable,
                    citations=cit_dicts,
                    context_turns_used=len(ctx.conversation_history),
                    context_chars_used=ctx.context_chars_used,
                )
            )
        return msg_id, context_stats

    async def _prepare_and_retrieve(
        self,
        owner_id: ObjectId,
        session_id: ObjectId,
        payload: AskRequest,
        *,
        prevalidated: bool = False,
    ) -> RetrievalContext:
        if not prevalidated:
            if len(payload.question.strip()) > MAX_QUESTION_LENGTH:
                raise AppError(
                    400,
                    "QUESTION_TOO_LONG",
                    "Question exceeds maximum limit of 500 characters",
                )
            await self.usage_service.enforce_question_quota(owner_id)

        existing_user_msg, edit_obj_id = await self._resolve_edit_target(
            owner_id, session_id, payload
        )

        has_existing_conv = bool(payload.conversation_id)
        conv_id = await self.repository.get_or_create_conversation(
            payload.conversation_id,
            session_id,
            owner_id,
            payload.question,
        )

        prior_msgs: list[dict[str, Any]] = []
        if has_existing_conv:
            try:
                prior_msgs = await self.repository.get_messages(
                    conv_id, session_id, owner_id
                )
                if existing_user_msg is not None:
                    edit_created = existing_user_msg.get("created_at")
                    prior_msgs = [
                        m
                        for m in prior_msgs
                        if m.get("_id") != edit_obj_id
                        and (
                            edit_created is None
                            or m.get("created_at", edit_created) < edit_created
                        )
                    ]
            except Exception:
                prior_msgs = []

        conversation_history, context_chars_used = self._build_context_window(
            prior_msgs
        )

        if _is_greeting_query(payload.question):
            chunks: list[RetrievedChunk] = []
        else:
            if prior_msgs:
                try:
                    prior_user_qs = extract_prior_user_questions(prior_msgs)
                    search_query = rewrite_followup_query(
                        payload.question, prior_user_qs
                    )
                except Exception:
                    search_query = payload.question
            else:
                search_query = payload.question

            query_vector = await asyncio.to_thread(
                self.embedder.embed_query, search_query
            )
            est_query_tokens = max(1, len(search_query) // 4)
            await self.usage_service.record_embedding(
                user_id=owner_id,
                session_id=session_id,
                token_count=est_query_tokens,
                kind="embedding_query",
            )

            chunks = await search_chunks(
                db=self.db,
                owner_id=owner_id,
                session_id=session_id,
                query_vector=query_vector,
                limit=self.settings.top_k,
                document_ids=payload.document_ids,
                query_text=search_query,
            )

        if existing_user_msg is not None and edit_obj_id is not None:
            user_msg_id = edit_obj_id
        else:
            user_msg_id = await self.repository.save_message(
                MessagePersistPayload(
                    owner_id=owner_id,
                    session_id=session_id,
                    conversation_id=conv_id,
                    role="user",
                    content=payload.question,
                    answerable=True,
                    citations=[],
                    context_turns_used=len(conversation_history),
                    context_chars_used=context_chars_used,
                )
            )

        return RetrievalContext(
            owner_id=owner_id,
            session_id=session_id,
            conv_id=conv_id,
            payload=payload,
            user_msg_id=user_msg_id,
            existing_user_msg=existing_user_msg,
            edit_obj_id=edit_obj_id,
            chunks=chunks,
            conversation_history=conversation_history,
            context_chars_used=context_chars_used,
        )

    async def _finalize_and_persist_answer(
        self,
        ctx: RetrievalContext,
        gen: GenerationOutput,
    ) -> AskResponse:
        await self.usage_service.record_generation(
            user_id=ctx.owner_id,
            session_id=ctx.session_id,
            metrics=(gen.input_tokens, gen.output_tokens, gen.latency_ms),
            status="ok",
        )

        sanitized_text = sanitize_answer(gen.raw_text, gen.canary)
        final_text, citations, answerable = await validate_and_reconstruct_citations(
            db=self.db,
            answer_text=sanitized_text,
            retrieved_chunks=ctx.chunks,
            session_id=ctx.session_id,
            owner_id=ctx.owner_id,
        )

        if not answerable:
            final_text = _get_refusal_for_question(ctx.payload.question)
        else:
            final_text = _strip_meta_preamble(final_text)

        cit_dicts = [
            {
                "number": c.number,
                "document_id": c.document_id,
                "document_title": c.document_title,
                "chunk_id": c.chunk_id,
                "page_start": c.page_start,
                "page_end": c.page_end,
                "quote": c.quote,
            }
            for c in citations
        ]

        msg_id, context_stats = await self._persist_answer(
            ctx, final_text, answerable, cit_dicts
        )
        citation_responses = [
            CitationResponse(
                number=c.number,
                document_id=c.document_id,
                document_title=c.document_title,
                chunk_id=c.chunk_id,
                page_start=c.page_start,
                page_end=c.page_end,
                quote=c.quote,
            )
            for c in citations
        ]

        return AskResponse(
            message_id=str(msg_id),
            user_message_id=str(ctx.user_msg_id),
            conversation_id=str(ctx.conv_id),
            answerable=answerable,
            answer=final_text,
            citations=citation_responses,
            usage=UsageStats(
                input_tokens=gen.input_tokens,
                output_tokens=gen.output_tokens,
                latency_ms=gen.latency_ms,
            ),
            context_window=context_stats,
        )

    async def _build_greeting_response(self, ctx: RetrievalContext) -> AskResponse:
        msg_id, context_stats = await self._persist_answer(
            ctx, DEFAULT_GREETING_RESPONSE, True, []
        )
        return AskResponse(
            message_id=str(msg_id),
            user_message_id=str(ctx.user_msg_id),
            conversation_id=str(ctx.conv_id),
            answerable=True,
            answer=DEFAULT_GREETING_RESPONSE,
            citations=[],
            usage=UsageStats(input_tokens=0, output_tokens=0, latency_ms=0),
            context_window=context_stats,
        )

    async def _build_unanswerable_response(self, ctx: RetrievalContext) -> AskResponse:
        refusal_text = _get_refusal_for_question(ctx.payload.question)
        msg_id, context_stats = await self._persist_answer(
            ctx, refusal_text, False, []
        )
        return AskResponse(
            message_id=str(msg_id),
            user_message_id=str(ctx.user_msg_id),
            conversation_id=str(ctx.conv_id),
            answerable=False,
            answer=refusal_text,
            citations=[],
            usage=UsageStats(input_tokens=0, output_tokens=0, latency_ms=0),
            context_window=context_stats,
        )

    async def answer_question(
        self,
        owner_id_str: str,
        session_id_str: str,
        payload: AskRequest,
    ) -> AskResponse:
        owner_id = ObjectId(owner_id_str)
        session_id = ObjectId(session_id_str)

        ctx = await self._prepare_and_retrieve(owner_id, session_id, payload)
        if _is_greeting_query(payload.question):
            return await self._build_greeting_response(ctx)
        if not ctx.chunks:
            return await self._build_unanswerable_response(ctx)

        canary = f"CANARY_{secrets.token_hex(8)}"
        system_prompt = get_system_prompt(canary)
        user_prompt = build_user_prompt(
            payload.question, ctx.chunks, ctx.conversation_history
        )

        llm_resp = await self.llm_client.generate_answer(system_prompt, user_prompt)
        gen = GenerationOutput(
            raw_text=llm_resp.content,
            canary=canary,
            input_tokens=llm_resp.input_tokens,
            output_tokens=llm_resp.output_tokens,
            latency_ms=llm_resp.latency_ms,
        )
        return await self._finalize_and_persist_answer(ctx, gen)

    async def validate_stream_preconditions(
        self,
        owner_id_str: str,
        session_id_str: str,
        payload: AskRequest,
    ) -> None:
        owner_id = ObjectId(owner_id_str)
        session_id = ObjectId(session_id_str)
        if len(payload.question.strip()) > MAX_QUESTION_LENGTH:
            raise AppError(
                400,
                "QUESTION_TOO_LONG",
                "Question exceeds maximum limit of 500 characters",
            )
        await self._resolve_edit_target(owner_id, session_id, payload)
        await self.usage_service.enforce_question_quota(owner_id)
        if payload.document_ids:
            await resolve_document_scope(
                self.db, owner_id, session_id, payload.document_ids
            )

    async def stream_answer_question(
        self,
        owner_id_str: str,
        session_id_str: str,
        payload: AskRequest,
        *,
        prevalidated: bool = False,
    ) -> AsyncGenerator[str, None]:
        owner_id = ObjectId(owner_id_str)
        session_id = ObjectId(session_id_str)

        ctx = await self._prepare_and_retrieve(
            owner_id, session_id, payload, prevalidated=prevalidated
        )

        if _is_greeting_query(payload.question):
            done_resp = await self._build_greeting_response(ctx)
            yield f"data: {json.dumps({'type': 'done', 'response': done_resp.model_dump()})}\n\n"
            return

        if not ctx.chunks:
            done_resp = await self._build_unanswerable_response(ctx)
            yield f"data: {json.dumps({'type': 'done', 'response': done_resp.model_dump()})}\n\n"
            return

        canary = f"CANARY_{secrets.token_hex(8)}"
        system_prompt = get_system_prompt(canary)
        user_prompt = build_user_prompt(
            payload.question, ctx.chunks, ctx.conversation_history
        )

        start_time = time.monotonic()
        accumulated_parts: list[str] = []

        try:
            async for token in self.llm_client.stream_answer(system_prompt, user_prompt):
                accumulated_parts.append(token)
                yield f"data: {json.dumps({'type': 'delta', 'text': token})}\n\n"

            latency_ms = int((time.monotonic() - start_time) * 1000)
            raw_text = "".join(accumulated_parts)
            gen = GenerationOutput(
                raw_text=raw_text,
                canary=canary,
                input_tokens=max(1, (len(system_prompt) + len(user_prompt)) // 4),
                output_tokens=max(1, len(raw_text) // 4),
                latency_ms=latency_ms,
            )
            done_resp = await self._finalize_and_persist_answer(ctx, gen)
            yield f"data: {json.dumps({'type': 'done', 'response': done_resp.model_dump()})}\n\n"
        except Exception as exc:
            logger.exception("Streaming generation failed for session %s: %s", session_id_str, exc)
            err_msg = getattr(exc, "message", None) or str(exc)
            yield f"data: {json.dumps({'type': 'error', 'message': err_msg})}\n\n"

    async def list_conversations(
        self, owner_id_str: str, session_id_str: str
    ) -> list[ConversationResponse]:
        owner_id = ObjectId(owner_id_str)
        session_id = ObjectId(session_id_str)
        items = await self.repository.list_conversations(session_id, owner_id)
        results: list[ConversationResponse] = []
        for item in items:
            raw_cw = item.get("context_window")
            cw_stats = (
                ContextWindowStats(
                    turns_used=int(raw_cw.get("turns_used", 0)),
                    max_turns=int(
                        raw_cw.get("max_turns", self.settings.context_window_max_turns)
                    ),
                    chars_used=int(raw_cw.get("chars_used", 0)),
                    max_chars=int(
                        raw_cw.get("max_chars", self.settings.context_window_max_chars)
                    ),
                )
                if isinstance(raw_cw, dict)
                else ContextWindowStats(
                    turns_used=0,
                    max_turns=self.settings.context_window_max_turns,
                    chars_used=0,
                    max_chars=self.settings.context_window_max_chars,
                )
            )
            results.append(
                ConversationResponse(
                    id=str(item["_id"]),
                    session_id=str(item["session_id"]),
                    title=item["title"],
                    last_message_at=item["last_message_at"],
                    context_window=cw_stats,
                )
            )
        return results

    async def get_messages(
        self, owner_id_str: str, session_id_str: str, conv_id_str: str
    ) -> list[MessageResponse]:
        try:
            owner_id = ObjectId(owner_id_str)
            session_id = ObjectId(session_id_str)
            conv_id = ObjectId(conv_id_str)
        except Exception as e:
            raise NotFoundError("Conversation not found") from e

        items = await self.repository.get_messages(conv_id, session_id, owner_id)
        responses = []
        for m in items:
            cits = [
                CitationResponse(
                    number=c["number"],
                    document_id=c["document_id"],
                    document_title=c["document_title"],
                    chunk_id=c["chunk_id"],
                    page_start=c["page_start"],
                    page_end=c["page_end"],
                    quote=c["quote"],
                )
                for c in m.get("citations", [])
            ]
            responses.append(
                MessageResponse(
                    id=str(m["_id"]),
                    role=m["role"],
                    content=m["content"],
                    answerable=m["answerable"],
                    citations=cits,
                    created_at=m["created_at"],
                    versions=m.get("versions"),
                    edit_count=int(m.get("edit_count", 0)),
                    context_turns_used=int(m.get("context_turns_used", 0)),
                )
            )
        return responses

