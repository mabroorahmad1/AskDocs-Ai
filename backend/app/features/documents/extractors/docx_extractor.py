from __future__ import annotations

import io
import unicodedata
from typing import Any

from app.core.config import get_settings
from app.shared.errors import AppError


def _clean_cell_text(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text or "")
    cleaned = " ".join(normalized.split())
    return cleaned.replace("|", "\\|")


def _format_table_as_markdown(table: Any) -> str:
    rows_md: list[str] = []
    for row_idx, row in enumerate(table.rows):
        cells = [_clean_cell_text(cell.text) for cell in row.cells]
        if not any(cells):
            continue
        rows_md.append("| " + " | ".join(cells) + " |")
        if row_idx == 0:
            sep = "| " + " | ".join(["---"] * len(cells)) + " |"
            rows_md.append(sep)
    return "\n".join(rows_md)


def _iter_docx_blocks(doc: Any) -> list[str]:
    from docx.oxml.table import CT_Tbl
    from docx.oxml.text.paragraph import CT_P
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    blocks: list[str] = []
    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            para = Paragraph(child, doc)
            raw_text = unicodedata.normalize("NFKC", para.text or "").strip()
            if not raw_text:
                continue
            style_name = (para.style.name if para.style else "") or ""
            if style_name.startswith("Heading"):
                parts = style_name.split()
                level = int(parts[-1]) if parts[-1].isdigit() else 2
                level = max(1, min(6, level))
                blocks.append(f"{'#' * level} {raw_text}")
            elif "List" in style_name:
                blocks.append(f"- {raw_text}")
            else:
                blocks.append(raw_text)
        elif isinstance(child, CT_Tbl):
            table = Table(child, doc)
            md_table = _format_table_as_markdown(table)
            if md_table:
                blocks.append(md_table)
    return blocks


def extract_docx_pages_in_memory(stream: io.BytesIO) -> list[tuple[int, str]]:
    import docx

    settings = get_settings()
    stream.seek(0)
    try:
        doc = docx.Document(stream)
    except Exception as e:
        raise AppError(
            400, "DOCX_CORRUPT", "The provided DOCX file is corrupt or unreadable"
        ) from e

    blocks = _iter_docx_blocks(doc)
    full_text = "\n\n".join(blocks).strip()
    if not full_text:
        raise AppError(400, "NO_EXTRACTABLE_TEXT", "DOCX file contains no extractable text")

    if len(full_text) > settings.max_extracted_characters:
        limit_chars = settings.max_extracted_characters
        raise AppError(
            400,
            "TEXT_TOO_LARGE",
            f"Extracted document text exceeds limit of {limit_chars} characters",
        )

    # Group blocks into virtual pages (~3000 chars per page) for accurate citation numbering
    pages_data: list[tuple[int, str]] = []
    current_blocks: list[str] = []
    current_len = 0
    page_num = 1

    for block in blocks:
        if current_len + len(block) > 3000 and current_blocks:
            pages_data.append((page_num, "\n\n".join(current_blocks)))
            page_num += 1
            current_blocks = [block]
            current_len = len(block)
        else:
            current_blocks.append(block)
            current_len += len(block)

    if current_blocks:
        pages_data.append((page_num, "\n\n".join(current_blocks)))

    return pages_data
