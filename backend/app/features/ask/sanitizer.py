import re

from app.shared.errors import AppError


def sanitize_answer(text: str, canary: str) -> str:
    # 1. Canary leak check
    if canary and canary in text:
        raise AppError(
            422,
            "PROMPT_LEAK_PREVENTED",
            "Model response contained a canary token and was suppressed",
        )

    # 2. Strip internal reasoning blocks (<think>...</think>) before HTML stripping
    cleaned = re.sub(r"<think>[\s\S]*?</think>", "", text, flags=re.IGNORECASE)

    # 3. Strip HTML tags
    cleaned = re.sub(r"<[^>]+>", "", cleaned)

    # 3. Strip Markdown images ![alt](url)
    cleaned = re.sub(r"!\[.*?\]\(.*?\)", "", cleaned)

    # 4. Strip markdown links [text](http://...) -> keep only text
    cleaned = re.sub(r"\[([^\]]+)\]\(https?://[^\)]+\)", r"\1", cleaned)

    # 5. Neutralize standalone external URLs
    cleaned = re.sub(r"https?://[^\s]+", "[link removed]", cleaned)

    return cleaned.strip()
