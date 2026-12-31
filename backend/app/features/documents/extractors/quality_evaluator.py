from __future__ import annotations

import re
from dataclasses import dataclass

_EMPTY_SPA_SIGNALS = (
    "you need to enable javascript to run this app",
    "please enable javascript to continue",
    "javascript is required",
    "enable javascript and refresh",
    "this site requires javascript",
)

_BOILERPLATE_PATTERNS = (
    r"cookie\s+policy",
    r"privacy\s+policy",
    r"terms\s+of\s+(?:service|use)",
    r"all\s+rights\s+reserved",
    r"copyright\s+\d{4}",
    r"manage\s+cookies",
    r"accept\s+all\s+cookies",
)


@dataclass(frozen=True)
class QualityAssessment:
    score: int
    is_acceptable: bool
    is_empty_shell: bool
    prose_chars: int
    heading_count: int
    failure_reason: str | None = None


def detect_empty_spa_shell(text: str, html: str = "") -> bool:
    combined = f"{text[:2000]} {html[:4000]}".lower()
    if any(sig in combined for sig in _EMPTY_SPA_SIGNALS):
        return True

    # Check for empty root container pattern in HTML when text is tiny
    if len(text.strip()) < 250 and html:
        shell_patterns = (
            r'<div\s+id=["\'](?:root|app|__next)["\']\s*>\s*</div>',
            r'<div\s+id=["\'](?:root|app|__next)["\']\s*><noscript>[^<]*</noscript>\s*</div>',
            r'<main\s+id=["\'](?:root|app)["\']\s*>\s*</main>',
        )
        for pattern in shell_patterns:
            if re.search(pattern, html, flags=re.IGNORECASE):
                return True
    return False


def evaluate_extraction_quality(
    extracted_text: str, html: str = ""
) -> QualityAssessment:
    clean = extracted_text.strip()
    char_count = len(clean)

    if char_count == 0:
        return QualityAssessment(
            score=0,
            is_acceptable=False,
            is_empty_shell=True,
            prose_chars=0,
            heading_count=0,
            failure_reason="NO_CONTENT",
        )

    is_shell = detect_empty_spa_shell(clean, html)
    if is_shell and char_count < 350:
        return QualityAssessment(
            score=15,
            is_acceptable=False,
            is_empty_shell=True,
            prose_chars=char_count,
            heading_count=0,
            failure_reason="EMPTY_SPA_SHELL",
        )

    # Heading hierarchy check
    headings = re.findall(r"^#{1,6}\s+.+$", clean, flags=re.MULTILINE)
    heading_count = len(headings)

    # Paragraph structure check (meaningful blocks with at least 5 words)
    paragraphs = [p.strip() for p in re.split(r"\n\n+", clean) if p.strip()]
    prose_paragraphs = [
        p for p in paragraphs if len(p.split()) >= 6 and not p.startswith(("#", "-", "*", "|"))
    ]
    prose_chars = sum(len(p) for p in prose_paragraphs)

    # Boilerplate detection
    boilerplate_matches = 0
    lower_text = clean.lower()
    for bp_pat in _BOILERPLATE_PATTERNS:
        if re.search(bp_pat, lower_text):
            boilerplate_matches += 1

    # Scoring rubric (0 to 100)
    score = 0

    # Base volume score (up to 40 pts)
    if char_count >= 1500:
        score += 40
    elif char_count >= 800:
        score += 30
    elif char_count >= 400:
        score += 20
    elif char_count >= 150:
        score += 10
    else:
        score += 5

    # Prose density score (up to 30 pts)
    if len(prose_paragraphs) >= 4:
        score += 30
    elif len(prose_paragraphs) >= 2:
        score += 20
    elif len(prose_paragraphs) == 1:
        score += 10

    # Heading hierarchy score (up to 20 pts)
    if heading_count >= 3:
        score += 20
    elif heading_count >= 1:
        score += 12

    # Structured elements bonus (Markdown tables or bulleted lists: up to 10 pts)
    has_tables = "|" in clean and "---" in clean
    has_lists = bool(re.search(r"^\s*[-*]\s+", clean, flags=re.MULTILINE))
    if has_tables:
        score += 6
    if has_lists:
        score += 4

    # Penalties
    if boilerplate_matches >= 3 and char_count < 600:
        score = max(10, score - 25)

    if is_shell:
        score = min(score, 30)

    score = min(100, max(0, score))
    is_acceptable = score >= 60

    failure_reason = None
    if not is_acceptable:
        if is_shell:
            failure_reason = "EMPTY_SPA_SHELL"
        elif char_count < 200:
            failure_reason = "INSUFFICIENT_TEXT_LENGTH"
        else:
            failure_reason = "LOW_PROSE_DENSITY"

    return QualityAssessment(
        score=score,
        is_acceptable=is_acceptable,
        is_empty_shell=is_shell,
        prose_chars=prose_chars,
        heading_count=heading_count,
        failure_reason=failure_reason,
    )

