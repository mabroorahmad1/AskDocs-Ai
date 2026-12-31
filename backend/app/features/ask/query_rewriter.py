import re
from typing import Any

_FOLLOWUP_PRONOUNS = {
    "it",
    "its",
    "they",
    "them",
    "their",
    "that",
    "this",
    "those",
    "these",
    "he",
    "him",
    "his",
    "she",
    "her",
    "same",
    "former",
    "latter",
}

_FOLLOWUP_PREFIXES = (
    "what about",
    "how about",
    "and ",
    "also ",
    "why ",
    "when ",
    "where ",
    "how much",
    "how long",
    "who ",
)


def extract_prior_user_questions(
    messages: list[dict[str, Any]], max_turns: int = 2
) -> list[str]:
    """Extract only prior user questions; never include assistant answers (Threat T9)."""
    user_questions = [
        str(m.get("content", "")).strip()
        for m in messages
        if m.get("role") == "user" and str(m.get("content", "")).strip()
    ]
    return user_questions[-max_turns:]


def is_contextual_followup(question: str) -> bool:
    clean = question.strip().lower()
    if not clean:
        return False

    if any(clean.startswith(prefix) for prefix in _FOLLOWUP_PREFIXES):
        return True

    words = re.findall(r"\w+", clean)
    if len(words) <= 6:
        return True

    return any(w in _FOLLOWUP_PRONOUNS for w in words)


def rewrite_followup_query(
    question: str, prior_user_questions: list[str]
) -> str:
    """
    Rewrite a conversational follow-up question into a standalone search query
    using strictly the user's prior questions (never assistant output).
    """
    clean_question = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", question).strip()
    if not prior_user_questions or not is_contextual_followup(clean_question):
        return clean_question

    cleaned_priors = [
        re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", q).strip()
        for q in prior_user_questions[-2:]
        if q.strip()
    ]
    if not cleaned_priors:
        return clean_question

    context_str = " ".join(cleaned_priors)
    if len(context_str) > 400:
        context_str = context_str[-400:]

    return f"{context_str} {clean_question}"

