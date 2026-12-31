from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from bson import ObjectId

from app.features.ask.citations import validate_and_reconstruct_citations
from app.features.ask.sanitizer import sanitize_answer
from app.features.documents.chunk_index import RetrievedChunk
from app.shared.errors import AppError


def test_sanitize_answer_blocks_canary_leak() -> None:
    with pytest.raises(AppError) as exc_info:
        sanitize_answer("Secret CANARY_999 leaked", canary="CANARY_999")
    assert exc_info.value.code == "PROMPT_LEAK_PREVENTED"
    assert exc_info.value.status_code == 422


def test_sanitize_answer_strips_think_html_images_and_urls() -> None:
    raw = (
        "<think>internal reasoning</think>\n"
        "<b>Hello</b> ![img](https://evil.test/x.png) "
        "[Docs](https://example.com/docs) see https://spam.test/path"
    )
    cleaned = sanitize_answer(raw, canary="SAFE_CANARY")
    assert "internal reasoning" not in cleaned
    assert "<b>" not in cleaned
    assert "![" not in cleaned
    assert "Docs" in cleaned
    assert "https://example.com/docs" not in cleaned
    assert "https://spam.test/path" not in cleaned
    assert "[link removed]" in cleaned


@pytest.mark.asyncio
async def test_validate_and_reconstruct_citations_renumbers_and_clamps() -> None:
    doc_a = ObjectId()
    doc_b = ObjectId()
    session_id = ObjectId()
    owner_id = ObjectId()

    chunks = [
        RetrievedChunk(
            chunk_id="c1",
            document_id=str(doc_a),
            ordinal=0,
            text="First chunk excerpt about revenue growth.",
            page_start=1,
            page_end=1,
            score=0.92,
        ),
        RetrievedChunk(
            chunk_id="c2",
            document_id=str(doc_b),
            ordinal=1,
            text="Second chunk excerpt about operating margins.",
            page_start=3,
            page_end=4,
            score=0.87,
        ),
    ]

    mock_cursor = MagicMock()
    mock_cursor.to_list = AsyncMock(
        return_value=[
            {"_id": doc_a, "title": "Q1 Report"},
            {"_id": doc_b, "title": "Margins Memo"},
        ]
    )
    mock_db = MagicMock()
    mock_db.documents.find.return_value = mock_cursor

    updated, citations, grounded = await validate_and_reconstruct_citations(
        db=mock_db,
        answer_text="Revenue grew [2] and margins improved [99].",
        retrieved_chunks=chunks,
        session_id=session_id,
        owner_id=owner_id,
    )

    assert grounded is True
    assert len(citations) == 1
    assert citations[0].number == 1
    assert citations[0].document_title == "Margins Memo"
    assert "[1]" in updated
    assert "[99]" not in updated


@pytest.mark.asyncio
async def test_validate_and_reconstruct_citations_empty_chunks() -> None:
    mock_db = MagicMock()
    text, citations, grounded = await validate_and_reconstruct_citations(
        db=mock_db,
        answer_text="No sources available.",
        retrieved_chunks=[],
        session_id=ObjectId(),
        owner_id=ObjectId(),
    )
    assert text == "No sources available."
    assert citations == []
    assert grounded is False
