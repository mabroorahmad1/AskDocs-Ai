from __future__ import annotations

import contextlib
import gc
import io
import logging
import unicodedata
from typing import Any

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.core.config import get_settings
from app.shared.errors import AppError

logger = logging.getLogger(__name__)


def _normalize_pdf_text(raw_text: str) -> str:
    clean_text = unicodedata.normalize("NFKC", raw_text or "")
    return "".join(
        c for c in clean_text if unicodedata.category(c) != "Cc" or c in ("\n", "\t", "\r")
    )


def _extract_page_pymupdf(page: Any) -> str:
    text_blocks: list[str] = []

    # 1. Natural reading-order text blocks (preserves vertical columns, headings, tables)
    blocks = page.get_text("blocks", sort=True) or []
    for b in blocks:
        if len(b) >= 7 and b[6] == 0:  # text block
            content = str(b[4]).strip()
            if content:
                text_blocks.append(content)

    # 2. Extract interactive form field widgets (prevents missing form inputs & contract values)
    with contextlib.suppress(Exception):
        widgets = list(page.widgets() or [])
        form_lines: list[str] = []
        for w in widgets:
            f_name = str(getattr(w, "field_label", "") or getattr(w, "field_name", "")).strip()
            f_val = str(getattr(w, "field_value", "") or "").strip()
            if f_name and f_val:
                form_lines.append(f"- **{f_name}**: {f_val}")
        if form_lines:
            text_blocks.append("### Form Fields\n" + "\n".join(form_lines))

    primary_text = "\n\n".join(text_blocks).strip()

    # 3. Completeness safety check: ensure isolated lines/numbers from raw text are not dropped
    raw_sorted = (page.get_text("text", sort=True) or "").strip()
    if raw_sorted:
        primary_lower = primary_text.lower()
        missing_lines: list[str] = []
        for line in raw_sorted.splitlines():
            cleaned = " ".join(line.split()).strip()
            if len(cleaned) >= 4 and cleaned.lower() not in primary_lower:
                words = [w for w in cleaned.lower().split() if len(w) >= 3]
                if words and sum(1 for w in words if w in primary_lower) < len(words) * 0.7:
                    missing_lines.append(cleaned)
        if missing_lines:
            primary_text = f"{primary_text}\n\n" + "\n".join(missing_lines)

    return _normalize_pdf_text(primary_text).strip()


def _extract_with_pymupdf(stream: io.BytesIO) -> list[tuple[int, str]] | None:
    fitz: Any = None
    try:
        import pymupdf as fitz
    except ImportError:
        try:
            import fitz  # type: ignore[no-redef]
        except ImportError:
            return None

    settings = get_settings()
    stream.seek(0)
    pdf_bytes = stream.getvalue()

    doc: Any = None
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception as e:
        logger.warning("PyMuPDF failed to open PDF stream: %s", e)
        return None

    try:
        if doc.is_encrypted:
            raise AppError(
                400, "PDF_ENCRYPTED", "Password-protected or encrypted PDFs are not supported"
            )

        total_pages = len(doc)
        if total_pages == 0:
            raise AppError(400, "EMPTY_FILE", "The PDF has no pages")

        if total_pages > settings.max_pdf_pages:
            raise AppError(
                400,
                "TOO_MANY_PAGES",
                f"PDF exceeds the maximum page limit of {settings.max_pdf_pages} pages",
            )

        pages_data: list[tuple[int, str]] = []
        total_chars = 0

        for idx in range(total_pages):
            page = doc.load_page(idx)
            clean_text = _extract_page_pymupdf(page)
            del page

            total_chars += len(clean_text)
            if total_chars > settings.max_extracted_characters:
                limit_chars = settings.max_extracted_characters
                raise AppError(
                    400,
                    "TEXT_TOO_LARGE",
                    f"Extracted document text exceeds limit of {limit_chars} characters",
                )
            if clean_text:
                pages_data.append((idx + 1, clean_text))

        if not pages_data or total_chars < 20:
            return None

        return pages_data
    except AppError:
        raise
    except Exception as e:
        logger.warning("PyMuPDF extraction error: %s", e)
        return None
    finally:
        if doc is not None:
            with contextlib.suppress(Exception):
                doc.close()
            del doc
        gc.collect()


def _extract_with_pypdf(stream: io.BytesIO) -> list[tuple[int, str]] | None:
    settings = get_settings()
    stream.seek(0)
    try:
        reader = PdfReader(stream)
    except (PdfReadError, Exception) as e:
        logger.info("pypdf failed to parse PDF stream: %s", e)
        return None

    if reader.is_encrypted:
        raise AppError(
            400, "PDF_ENCRYPTED", "Password-protected or encrypted PDFs are not supported"
        )

    total_pages = len(reader.pages)
    if total_pages == 0:
        raise AppError(400, "EMPTY_FILE", "The PDF has no pages")

    if total_pages > settings.max_pdf_pages:
        raise AppError(
            400,
            "TOO_MANY_PAGES",
            f"PDF exceeds the maximum page limit of {settings.max_pdf_pages} pages",
        )

    pages_data: list[tuple[int, str]] = []
    total_chars = 0

    for idx, page in enumerate(reader.pages, start=1):
        # Compare plain text vs layout extraction to avoid column merging/dropping
        plain = ""
        layout = ""
        with contextlib.suppress(Exception):
            plain = page.extract_text() or ""
        with contextlib.suppress(Exception):
            layout = page.extract_text(extraction_mode="layout") or ""

        # Choose whichever retains more alphanumeric content
        plain_alpha = sum(1 for c in plain if c.isalnum())
        layout_alpha = sum(1 for c in layout if c.isalnum())
        page_text = layout if layout_alpha > plain_alpha * 1.15 else plain or layout

        clean_text = _normalize_pdf_text(page_text).strip()
        total_chars += len(clean_text)
        if total_chars > settings.max_extracted_characters:
            limit_chars = settings.max_extracted_characters
            raise AppError(
                400,
                "TEXT_TOO_LARGE",
                f"Extracted document text exceeds limit of {limit_chars} characters",
            )

        if clean_text:
            pages_data.append((idx, clean_text))

    # Append form field inputs if available
    with contextlib.suppress(Exception):
        form_fields = reader.get_form_text_fields()
        if form_fields and pages_data:
            form_lines = [
                f"- **{k}**: {v}"
                for k, v in form_fields.items()
                if v and str(v).strip()
            ]
            if form_lines:
                last_idx, last_text = pages_data[-1]
                form_text = "\n\n### Form Fields\n" + "\n".join(form_lines)
                pages_data[-1] = (last_idx, f"{last_text}{form_text}")

    if not pages_data or total_chars < 20:
        return None

    return pages_data


def extract_pdf_pages_in_memory(stream: io.BytesIO) -> list[tuple[int, str]]:
    """
    High-recall, zero-drop in-memory PDF extraction:
    1. Primary: PyMuPDF reading-order blocks + form widgets + line recovery.
    2. Fallback: pypdf dual-mode (plain vs layout) extraction with form field recovery.
    """
    # 1. Primary: PyMuPDF (fast, native font cmaps, multi-columns, form annotations)
    fitz_pages = _extract_with_pymupdf(stream)
    if fitz_pages:
        return fitz_pages

    # 2. Secondary fallback: pypdf
    pypdf_pages = _extract_with_pypdf(stream)
    if pypdf_pages:
        return pypdf_pages

    raise AppError(
        400,
        "NO_EXTRACTABLE_TEXT",
        "No extractable text found in PDF. Scanned or image-only PDFs are not supported.",
    )
