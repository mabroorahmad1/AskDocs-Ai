from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.features.documents.chunk_index import RetrievedChunk


@dataclass
class Citation:
    number: int
    document_id: str
    document_title: str
    chunk_id: str
    page_start: int
    page_end: int
    quote: str


async def validate_and_reconstruct_citations(
    db: AsyncIOMotorDatabase[dict[str, Any]],
    answer_text: str,
    retrieved_chunks: list[RetrievedChunk],
    session_id: ObjectId,
    owner_id: ObjectId,
) -> tuple[str, list[Citation], bool]:
    if not retrieved_chunks:
        return answer_text, [], False

    # Normalize grouped citations like [1, 2] -> [1] [2] and footnote style [^1] -> [1]
    normalized_text = re.sub(
        r"\[(?:\^|source:?\s*)?(\d+)(?:,\s*(\d+))*\]",
        lambda m: " ".join(f"[{g}]" for g in m.groups() if g),
        answer_text,
        flags=re.IGNORECASE,
    )

    # Extract [1], [2], etc.
    markers = [int(m) for m in re.findall(r"\[(\d+)\]", normalized_text)]

    # If no markers but we have retrieved chunks and it's not a refusal, ground to top chunk
    if not markers:
        if "cannot answer this question because it is not covered" not in normalized_text.lower():
            markers = [1]
            normalized_text = f"{normalized_text.rstrip()} [1]"
        else:
            return normalized_text, [], False

    # Map from 1-based index to RetrievedChunk
    chunk_by_idx: dict[int, RetrievedChunk] = {}
    for i, c in enumerate(retrieved_chunks, start=1):
        chunk_by_idx[i] = c

    # Filter only valid indices, clamping out-of-range ones to closest valid chunk
    seen_indices: list[int] = []
    max_chunk_idx = len(retrieved_chunks)
    for m in markers:
        clamped = max(1, min(m, max_chunk_idx))
        if clamped not in seen_indices:
            seen_indices.append(clamped)

    if not seen_indices:
        return normalized_text, [], False

    # Fetch document titles from DB for accurate metadata
    doc_ids = [ObjectId(chunk_by_idx[idx].document_id) for idx in seen_indices]
    cursor = db.documents.find({
        "_id": {"$in": doc_ids},
        "session_id": session_id,
        "owner_id": owner_id,
    })
    doc_map = {str(d["_id"]): d.get("title", "Document") for d in await cursor.to_list(length=100)}

    # Build citations renumbered 1..N
    citations: list[Citation] = []
    old_to_new_num: dict[int, int] = {}

    for new_idx, old_idx in enumerate(seen_indices, start=1):
        old_to_new_num[old_idx] = new_idx
        chunk = chunk_by_idx[old_idx]
        title = doc_map.get(chunk.document_id, "Document")
        # Extract a short excerpt quote from chunk text
        clean_text = chunk.text.strip().replace("\n", " ")
        quote = clean_text[:200] + ("..." if len(clean_text) > 200 else "")

        citations.append(
            Citation(
                number=new_idx,
                document_id=chunk.document_id,
                document_title=title,
                chunk_id=chunk.chunk_id,
                page_start=chunk.page_start,
                page_end=chunk.page_end,
                quote=quote,
            )
        )

    # Replace citation numbers in text in order
    def replace_marker(match: re.Match[str]) -> str:
        idx = int(match.group(1))
        clamped = max(1, min(idx, max_chunk_idx))
        if clamped in old_to_new_num:
            return f"[{old_to_new_num[clamped]}]"
        return ""

    updated_text = re.sub(r"\[(\d+)\]", replace_marker, normalized_text)
    return updated_text, citations, True
