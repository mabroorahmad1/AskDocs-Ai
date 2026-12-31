from __future__ import annotations

import io

import pytest

from app.features.documents.chunker import chunk_document_pages
from app.features.documents.extractors.text_extractor import extract_plain_text_in_memory
from app.shared.errors import AppError


def test_chunker_preserves_heading_breadcrumbs_and_metadata() -> None:
    pages = [
        (
            1,
            "# Architecture\n\n"
            "AskDocs isolates documents inside ephemeral user sessions.\n\n"
            "## Retrieval\n\n"
            "Vectors are queried strictly within the active session scope.",
        )
    ]
    chunks = chunk_document_pages(pages, doc_title="System Spec", target_size=900)
    assert len(chunks) >= 1
    assert "System Spec" in chunks[0].text
    assert chunks[0].page_start == 1
    assert chunks[0].token_estimate > 0
    assert len(chunks[0].text_hash) == 64


def test_chunker_repeats_markdown_table_headers_on_split() -> None:
    rows = "\n".join(
        f"| Service {i} | Active | Region us-east-{i} | Latency {10 + i}ms | Notes ok |"
        for i in range(1, 25)
    )
    header = "| Service | Status | Region | Latency | Notes |\n| --- | --- | --- | --- | --- |\n"
    table = header + rows
    chunks = chunk_document_pages([(1, table)], target_size=600)
    assert len(chunks) >= 2
    for ch in chunks:
        assert "| Service | Status | Region | Latency | Notes |" in ch.text


def test_extract_plain_text_in_memory_valid_and_formfeed_pages() -> None:
    stream = io.BytesIO("Page one content\x0cPage two content".encode("utf-8-sig"))
    pages = extract_plain_text_in_memory(stream)
    assert pages == [(1, "Page one content"), (2, "Page two content")]


def test_extract_plain_text_in_memory_errors() -> None:
    with pytest.raises(AppError) as empty_exc:
        extract_plain_text_in_memory(io.BytesIO(b""))
    assert empty_exc.value.code == "EMPTY_FILE"

    with pytest.raises(AppError) as whitespace_exc:
        extract_plain_text_in_memory(io.BytesIO(b"   \n\t  "))
    assert whitespace_exc.value.code == "NO_EXTRACTABLE_TEXT"

    with pytest.raises(AppError) as encoding_exc:
        extract_plain_text_in_memory(io.BytesIO(b"\xff\xfe\x00\x80"))
    assert encoding_exc.value.code == "UNSUPPORTED_ENCODING"
