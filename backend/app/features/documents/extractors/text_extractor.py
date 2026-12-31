import io
import unicodedata

from app.core.config import get_settings
from app.shared.errors import AppError


def extract_plain_text_in_memory(stream: io.BytesIO) -> list[tuple[int, str]]:
    settings = get_settings()
    stream.seek(0)
    raw_bytes = stream.read()
    if not raw_bytes:
        raise AppError(400, "EMPTY_FILE", "Uploaded text file is empty")

    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise AppError(
            400,
            "UNSUPPORTED_ENCODING",
            "File encoding is not valid UTF-8",
        ) from e

    clean_text = unicodedata.normalize("NFKC", text)
    clean_text = "".join(
        c for c in clean_text
        if unicodedata.category(c) != "Cc" or c in ("\n", "\t", "\r", "\x0c")
    )

    if len(clean_text) > settings.max_extracted_characters:
        limit_chars = settings.max_extracted_characters
        raise AppError(
            400,
            "TEXT_TOO_LARGE",
            f"Extracted document text exceeds limit of {limit_chars} characters",
        )

    if not clean_text.strip():
        raise AppError(400, "NO_EXTRACTABLE_TEXT", "File contains no extractable text")

    parts = clean_text.split("\x0c")
    pages_data: list[tuple[int, str]] = []
    for idx, part in enumerate(parts, start=1):
        if part.strip():
            pages_data.append((idx, part.strip()))

    return pages_data or [(1, clean_text.strip())]
