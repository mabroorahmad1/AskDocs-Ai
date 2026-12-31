from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")
_NUMBERED_HEADING_RE = re.compile(r"^(\d+(?:\.\d+){0,2})[\.\)]?\s+([A-Z\u0600-\u06FF].{2,80})$")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.?!۔؟])\s+")


@dataclass(frozen=True)
class TextChunk:
    ordinal: int
    text: str
    page_start: int
    page_end: int
    char_start: int
    char_end: int
    text_hash: str
    token_estimate: int


def _detect_heading(line: str) -> tuple[int, str] | None:
    stripped = line.strip()
    if not stripped or len(stripped) > 120:
        return None
    md_match = _HEADING_RE.match(stripped)
    if md_match:
        return len(md_match.group(1)), md_match.group(2).strip()
    num_match = _NUMBERED_HEADING_RE.match(stripped)
    if num_match and not stripped.endswith((".", "!", "?", "۔", "؟")):
        dots = num_match.group(1).count(".")
        return min(3, dots + 1), stripped
    return None


def _is_table_or_structured_lines(lines: list[str]) -> bool:
    if len(lines) < 2:
        return False
    pipe_lines = sum(1 for ln in lines if "|" in ln)
    list_lines = sum(
        1
        for ln in lines
        if ln.lstrip().startswith(("- ", "* ", "• "))
        or re.match(r"^\d+[\.\)]\s", ln.lstrip())
    )
    space_col_lines = sum(1 for ln in lines if bool(re.search(r"\S\s{3,}\S", ln)))
    return pipe_lines >= 2 or list_lines >= 2 or space_col_lines >= 2 or len(lines) >= 4


def _split_oversized_block(block: str, max_chars: int = 800) -> list[str]:
    if len(block) <= max_chars:
        return [block]

    lines = [ln.strip() for ln in block.split("\n") if ln.strip()]

    # Preserve line structure and repeat table headers when splitting tables or structured lists
    if _is_table_or_structured_lines(lines):
        table_header: list[str] = []
        start_idx = 0
        if (
            len(lines) >= 3
            and lines[0].startswith("|")
            and lines[1].startswith("|")
            and "---" in lines[1]
        ):
            table_header = [lines[0], lines[1]]
            start_idx = 2

        header_prefix = "\n".join(table_header)
        header_len = len(header_prefix) + 1 if header_prefix else 0

        units: list[str] = []
        curr_lines: list[str] = list(table_header)
        curr_len = header_len

        for ln in lines[start_idx:]:
            if len(ln) > max_chars:
                if len(curr_lines) > len(table_header):
                    units.append("\n".join(curr_lines))
                    curr_lines = list(table_header)
                    curr_len = header_len
                # Split a single oversized line safely
                for sub in _split_prose_sentences(ln, max_chars - header_len):
                    if header_prefix:
                        units.append(f"{header_prefix}\n{sub}")
                    else:
                        units.append(sub)
            elif curr_len + len(ln) + 1 > max_chars and len(curr_lines) > len(table_header):
                units.append("\n".join(curr_lines))
                curr_lines = list(table_header) + [ln]
                curr_len = header_len + len(ln)
            else:
                curr_lines.append(ln)
                curr_len += len(ln) + 1

        if len(curr_lines) > len(table_header):
            units.append("\n".join(curr_lines))
        return units or [block[:max_chars]]

    return _split_prose_sentences(block, max_chars)


def _split_prose_sentences(block: str, max_chars: int = 800) -> list[str]:
    effective_max = max(250, max_chars)
    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(block) if s.strip()]
    units: list[str] = []
    curr: list[str] = []
    curr_len = 0

    for sent in sentences:
        if len(sent) > effective_max:
            if curr:
                units.append(" ".join(curr))
                curr = []
                curr_len = 0
            words = sent.split(" ")
            w_chunk: list[str] = []
            w_len = 0
            for w in words:
                if w_len + len(w) + 1 > effective_max and w_chunk:
                    units.append(" ".join(w_chunk))
                    w_chunk = [w]
                    w_len = len(w)
                else:
                    w_chunk.append(w)
                    w_len += len(w) + 1
            if w_chunk:
                units.append(" ".join(w_chunk))
        elif curr_len + len(sent) + 1 > effective_max and curr:
            units.append(" ".join(curr))
            curr = [sent]
            curr_len = len(sent)
        else:
            curr.append(sent)
            curr_len += len(sent) + 1

    if curr:
        units.append(" ".join(curr))
    return units


def _extract_structural_units(
    page_content: str, heading_stack: dict[int, str]
) -> list[tuple[str, str, bool]]:
    """
    Returns list of (unit_text, active_breadcrumb, is_new_major_section).
    Updates heading_stack in place across pages so section hierarchy is preserved.
    """
    raw_blocks = [b.strip() for b in re.split(r"\n\n+", page_content) if b.strip()]
    results: list[tuple[str, str, bool]] = []

    for block in raw_blocks:
        lines = block.split("\n")
        remaining_lines: list[str] = []
        is_new_section = False

        for ln in lines:
            detected = _detect_heading(ln)
            if detected is not None:
                # Flush any accumulated lines before this heading
                if remaining_lines:
                    breadcrumb = " > ".join(
                        heading_stack[k] for k in sorted(heading_stack.keys())
                    )
                    sub_block = "\n".join(remaining_lines).strip()
                    for sub_unit in _split_oversized_block(sub_block):
                        results.append((sub_unit, breadcrumb, is_new_section))
                        is_new_section = False
                    remaining_lines = []

                level, h_text = detected
                heading_stack[level] = h_text
                for k in list(heading_stack.keys()):
                    if k > level:
                        del heading_stack[k]
                if level <= 2:
                    is_new_section = True
                remaining_lines.append(ln)
            else:
                remaining_lines.append(ln)

        if remaining_lines:
            breadcrumb = " > ".join(heading_stack[k] for k in sorted(heading_stack.keys()))
            sub_block = "\n".join(remaining_lines).strip()
            for sub_unit in _split_oversized_block(sub_block):
                results.append((sub_unit, breadcrumb, is_new_section))
                is_new_section = False

    return results


def _make_chunk(
    ordinal: int,
    raw_body: str,
    breadcrumb: str,
    doc_title: str | None,
    page_start: int,
    page_end: int,
    char_start: int,
) -> TextChunk:
    cleaned = raw_body.strip()
    prefix_parts: list[str] = []
    if doc_title:
        prefix_parts.append(doc_title.strip())
    if breadcrumb and breadcrumb not in cleaned[:200]:
        prefix_parts.append(breadcrumb)

    if prefix_parts:
        header_line = f"[Section: {' > '.join(prefix_parts)}]\n"
        final_text = f"{header_line}{cleaned}"
    else:
        final_text = cleaned

    char_end = char_start + len(cleaned)
    thash = hashlib.sha256(final_text.encode("utf-8")).hexdigest()
    token_est = max(1, len(final_text) // 4)
    return TextChunk(
        ordinal=ordinal,
        text=final_text,
        page_start=page_start,
        page_end=page_end,
        char_start=char_start,
        char_end=char_end,
        text_hash=thash,
        token_estimate=token_est,
    )


def chunk_document_pages(
    pages: list[tuple[int, str]],
    target_size: int = 900,
    overlap_size: int = 140,
    doc_title: str | None = None,
) -> list[TextChunk]:
    chunks: list[TextChunk] = []
    heading_stack: dict[int, str] = {}
    current_text = ""
    current_breadcrumb = ""
    current_page_start = 1
    current_page_end = 1
    current_char_start = 0
    total_doc_offset = 0
    ordinal = 0

    for page_num, page_content in pages:
        units = _extract_structural_units(page_content, heading_stack)
        for unit_text, breadcrumb, is_new_section in units:
            unit_len = len(unit_text)
            should_flush = bool(
                current_text
                and (
                    len(current_text) + unit_len + 2 > target_size
                    or (is_new_section and len(current_text) >= 280)
                )
            )

            if not current_text:
                current_text = unit_text
                current_breadcrumb = breadcrumb
                current_page_start = page_num
                current_page_end = page_num
                current_char_start = total_doc_offset
            elif not should_flush:
                current_text += "\n\n" + unit_text
                if breadcrumb:
                    current_breadcrumb = breadcrumb
                current_page_end = page_num
            else:
                chunks.append(
                    _make_chunk(
                        ordinal=ordinal,
                        raw_body=current_text,
                        breadcrumb=current_breadcrumb,
                        doc_title=doc_title,
                        page_start=current_page_start,
                        page_end=current_page_end,
                        char_start=current_char_start,
                    )
                )
                ordinal += 1

                # Keep overlap clean on line/sentence boundary rather than cutting mid-word
                overlap_text = ""
                if not is_new_section and len(current_text) > overlap_size:
                    tail = current_text[-overlap_size:]
                    nl_pos = tail.find("\n")
                    sp_pos = tail.find(" ")
                    if nl_pos != -1 and nl_pos < len(tail) - 20:
                        overlap_text = tail[nl_pos + 1 :].strip()
                    elif sp_pos != -1:
                        overlap_text = tail[sp_pos + 1 :].strip()
                    else:
                        overlap_text = tail.strip()

                current_text = (
                    f"{overlap_text}\n\n{unit_text}".strip() if overlap_text else unit_text
                )
                current_breadcrumb = breadcrumb
                current_page_start = current_page_end if overlap_text else page_num
                current_page_end = page_num
                current_char_start = max(0, total_doc_offset - len(overlap_text))

            total_doc_offset += unit_len + 2

    if current_text.strip():
        chunks.append(
            _make_chunk(
                ordinal=ordinal,
                raw_body=current_text,
                breadcrumb=current_breadcrumb,
                doc_title=doc_title,
                page_start=current_page_start,
                page_end=current_page_end,
                char_start=current_char_start,
            )
        )

    return chunks
