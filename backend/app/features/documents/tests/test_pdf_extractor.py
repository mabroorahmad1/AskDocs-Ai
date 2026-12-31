from __future__ import annotations

import io
from typing import Any
from unittest.mock import patch

import pymupdf
import pytest

from app.features.documents.extractors.pdf_extractor import (
    extract_pdf_pages_in_memory,
)
from app.shared.errors import AppError

fitz: Any = pymupdf


def _create_sample_pdf() -> io.BytesIO:
    doc = fitz.open()
    page = doc.new_page(width=600, height=800)

    # Column 1
    col1_text = (
        "Section A: Specifications\n"
        "AskDocs provides strict document grounding.\n"
        "No external data leakage."
    )
    page.insert_text((50, 60), col1_text, fontsize=11)
    # Column 2
    page.insert_text(
        (320, 60),
        "Section B: Financial Allocations\nBudget for Q3 is approved.\nMilestones are on track.",
        fontsize=11,
    )
    # Form Widget
    widget = fitz.Widget()
    widget.field_type = fitz.PDF_WIDGET_TYPE_TEXT
    widget.field_name = "Department"
    widget.field_value = "Engineering Intelligence"
    widget.rect = fitz.Rect(50, 300, 250, 325)
    page.add_widget(widget)

    pdf_bytes = doc.tobytes()
    doc.close()
    return io.BytesIO(pdf_bytes)


def test_extract_pdf_multi_column_and_widgets() -> None:
    stream = _create_sample_pdf()
    pages = extract_pdf_pages_in_memory(stream)

    assert len(pages) == 1
    page_num, text = pages[0]
    assert page_num == 1

    # Verify both columns are completely extracted
    assert "Section A: Specifications" in text
    assert "AskDocs provides strict document grounding" in text
    assert "Section B: Financial Allocations" in text
    assert "Budget for Q3 is approved" in text

    # Verify form fields are captured
    assert "Department" in text
    assert "Engineering Intelligence" in text


def test_extract_pdf_pypdf_fallback() -> None:
    stream = _create_sample_pdf()

    # Simulate PyMuPDF unavailable
    with patch(
        "app.features.documents.extractors.pdf_extractor._extract_with_pymupdf",
        return_value=None,
    ):
        pages = extract_pdf_pages_in_memory(stream)
        assert len(pages) == 1
        page_num, text = pages[0]
        assert page_num == 1
        assert "Section A: Specifications" in text
        assert "Section B: Financial Allocations" in text


def test_extract_empty_pdf_error() -> None:
    doc = fitz.open()
    doc.new_page()  # Blank page with no text
    empty_bytes = doc.tobytes()
    doc.close()

    with pytest.raises(AppError) as exc_info:
        extract_pdf_pages_in_memory(io.BytesIO(empty_bytes))
    assert exc_info.value.code == "NO_EXTRACTABLE_TEXT"
