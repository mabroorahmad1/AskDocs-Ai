from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.config import get_settings
from app.shared.errors import AppError, NotFoundError

_TOKEN_RE = re.compile(r"[\w\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]+", re.UNICODE)


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: str
    document_id: str
    ordinal: int
    text: str
    page_start: int
    page_end: int
    score: float


def assert_all_session_owned(
    owner_id: ObjectId, session_id: ObjectId, chunks: list[dict[str, Any]]
) -> None:
    for c in chunks:
        chunk_owner = c.get("owner_id")
        chunk_session = c.get("session_id")
        if chunk_owner != owner_id or chunk_session != session_id:
            raise AppError(
                500,
                "SECURITY_VIOLATION",
                "Internal isolation check failed: chunk ownership mismatch",
            )


async def resolve_document_scope(
    db: AsyncIOMotorDatabase[dict[str, Any]],
    owner_id: ObjectId,
    session_id: ObjectId,
    document_ids: list[str] | None,
) -> list[ObjectId] | None:
    if not document_ids:
        return None

    parsed_ids: list[ObjectId] = []
    for raw_id in document_ids:
        try:
            parsed_ids.append(ObjectId(raw_id))
        except Exception as e:
            raise NotFoundError("Document not found") from e

    unique_ids = list(dict.fromkeys(parsed_ids))
    cursor = db.documents.find({
        "_id": {"$in": unique_ids},
        "owner_id": owner_id,
        "session_id": session_id,
        "is_deleted": False,
    })
    found_docs = await cursor.to_list(length=len(unique_ids))
    if len(found_docs) != len(unique_ids):
        raise NotFoundError("Document not found")

    return unique_ids


_STOP_WORDS = frozenset({
    "what", "are", "the", "is", "in", "of", "to", "for", "and", "or", "on", "at",
    "by", "with", "from", "as", "an", "be", "this", "that", "these", "those", "it",
    "its", "list", "tell", "me", "about", "all", "explain", "describe", "give",
    "show", "how", "many", "which", "who", "where", "when", "why", "can", "could",
    "would", "should", "you", "please", "our", "your", "their", "my", "we", "they",
    "does", "do", "did", "has", "have", "had", "there", "any", "some",
})


def _stem_token(tok: str) -> str:
    if len(tok) > 4 and tok.endswith("ies"):
        return tok[:-3] + "y"
    if len(tok) > 4 and tok.endswith("es"):
        return tok[:-2]
    if len(tok) > 3 and tok.endswith("s") and not tok.endswith("ss"):
        return tok[:-1]
    return tok


def _compute_lexical_score(query_text: str, chunk_text: str) -> float:
    if not query_text or not chunk_text:
        return 0.0
    raw_q_tokens = [t.lower() for t in _TOKEN_RE.findall(query_text) if len(t) >= 2]
    if not raw_q_tokens:
        return 0.0

    content_q_tokens = [t for t in raw_q_tokens if t not in _STOP_WORDS]
    q_tokens = content_q_tokens if content_q_tokens else raw_q_tokens

    c_lower = chunk_text.lower()
    c_tokens = set(_TOKEN_RE.findall(c_lower))
    c_stems = {_stem_token(t) for t in c_tokens}

    matched = 0.0
    for t in q_tokens:
        stem = _stem_token(t)
        if t in c_tokens or stem in c_stems or t in c_lower:
            matched += 1.0

    base_score = matched / len(q_tokens)

    # Boost if query keywords appear inside the [Section: ...] breadcrumb header
    if chunk_text.startswith("[Section:"):
        header_end = chunk_text.find("]")
        if header_end != -1:
            header_lower = chunk_text[:header_end].lower()
            if any(t in header_lower or _stem_token(t) in header_lower for t in q_tokens):
                base_score = min(1.0, base_score + 0.25)

    return base_score


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot_prod = sum(a * b for a, b in zip(vec_a, vec_b, strict=True))
    norm_a = math.sqrt(sum(a * a for a in vec_a)) or 1.0
    norm_b = math.sqrt(sum(b * b for b in vec_b)) or 1.0
    return dot_prod / (norm_a * norm_b)


async def search_chunks(
    db: AsyncIOMotorDatabase[dict[str, Any]],
    owner_id: ObjectId,
    session_id: ObjectId,
    query_vector: list[float],
    limit: int = 8,
    document_ids: list[str] | None = None,
    query_text: str = "",
) -> list[RetrievedChunk]:
    settings = get_settings()
    scope_ids = await resolve_document_scope(db, owner_id, session_id, document_ids)

    query_filter: dict[str, Any] = {
        "owner_id": owner_id,
        "session_id": session_id,
        "is_deleted": False,
        "searchable": True,
    }
    if scope_ids is not None:
        query_filter["document_id"] = {"$in": scope_ids}

    # Fetch session chunks (up to 2500) for exact hybrid dense + lexical ranking
    # so zero sections are missed across multi-page documents and full-website crawls.
    cursor = db.chunks.find(query_filter).sort("ordinal", 1).limit(2500)
    candidates = await cursor.to_list(length=2500)

    if not candidates:
        return []

    assert_all_session_owned(owner_id, session_id, candidates)

    by_doc_ordinal: dict[tuple[str, int], dict[str, Any]] = {}
    scored_chunks: list[dict[str, Any]] = []
    for c in candidates:
        doc_id_str = str(c["document_id"])
        ord_num = int(c.get("ordinal", 0))
        by_doc_ordinal[(doc_id_str, ord_num)] = c

        emb = c.get("embedding")
        dense = (
            _cosine_similarity(query_vector, emb)
            if isinstance(emb, list) and len(emb) == len(query_vector)
            else 0.45
        )
        lexical = _compute_lexical_score(query_text, str(c.get("text", "")))
        c["score"] = (0.68 * dense) + (0.32 * lexical) if query_text else dense
        scored_chunks.append(c)

    scored_chunks.sort(key=lambda x: float(x.get("score", 0.0)), reverse=True)
    top_chunks = scored_chunks[:limit]

    retrieved: list[RetrievedChunk] = []
    seen_chunk_ids: set[str] = set()

    for c in top_chunks:
        score = float(c.get("score", 0.0))
        if score >= settings.min_score:
            cid = str(c["_id"])
            seen_chunk_ids.add(cid)
            retrieved.append(
                RetrievedChunk(
                    chunk_id=cid,
                    document_id=str(c["document_id"]),
                    ordinal=c.get("ordinal", 0),
                    text=c.get("text", ""),
                    page_start=c.get("page_start", 1),
                    page_end=c.get("page_end", 1),
                    score=score,
                )
            )

    if not retrieved and top_chunks:
        for c in top_chunks:
            cid = str(c["_id"])
            seen_chunk_ids.add(cid)
            retrieved.append(
                RetrievedChunk(
                    chunk_id=cid,
                    document_id=str(c["document_id"]),
                    ordinal=c.get("ordinal", 0),
                    text=c.get("text", ""),
                    page_start=c.get("page_start", 1),
                    page_end=c.get("page_end", 1),
                    score=float(c.get("score", 0.0)),
                )
            )

    # Adjacent chunk expansion: for the top-3 highest-scoring chunks, include their
    # immediate continuation chunk (ordinal + 1) if not already selected so lists
    # and multi-chunk tables are not cut off mid-section.
    for top_c in list(retrieved[:3]):
        if len(retrieved) >= limit + 2:
            break
        next_cand = by_doc_ordinal.get((top_c.document_id, top_c.ordinal + 1))
        if next_cand is not None:
            next_id = str(next_cand["_id"])
            if next_id not in seen_chunk_ids:
                seen_chunk_ids.add(next_id)
                retrieved.append(
                    RetrievedChunk(
                        chunk_id=next_id,
                        document_id=str(next_cand["document_id"]),
                        ordinal=next_cand.get("ordinal", 0),
                        text=next_cand.get("text", ""),
                        page_start=next_cand.get("page_start", 1),
                        page_end=next_cand.get("page_end", 1),
                        score=max(float(next_cand.get("score", 0.0)), top_c.score * 0.9),
                    )
                )

    return retrieved
