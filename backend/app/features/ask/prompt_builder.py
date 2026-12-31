from pathlib import Path

from app.features.documents.chunk_index import RetrievedChunk

_PROMPT_TEMPLATE_PATH = Path(__file__).parent / "prompts" / "answer_v1.md"


def get_system_prompt(canary: str) -> str:
    template = _PROMPT_TEMPLATE_PATH.read_text(encoding="utf-8")
    return template.replace("{{PROMPT_CANARY}}", canary)


def build_user_prompt(
    question: str,
    passages: list[RetrievedChunk],
    conversation_history: list[dict[str, str]] | None = None,
) -> str:
    xml_parts: list[str] = []
    if conversation_history:
        xml_parts.append("<conversation_context>")
        for turn in conversation_history:
            role = turn.get("role", "user")
            content = turn.get("content", "").strip()
            if content:
                xml_parts.append(f'  <turn role="{role}">\n{content}\n  </turn>')
        xml_parts.append("</conversation_context>\n")

    xml_parts.append("<passages>")
    for idx, p in enumerate(passages, start=1):
        clean_text = p.text.strip()
        xml_parts.append(
            f'  <passage index="{idx}" id="{p.chunk_id}" page="{p.page_start}">'
            f"\n{clean_text}\n  </passage>"
        )
    xml_parts.append("</passages>\n")
    xml_parts.append(f"Question: {question.strip()}")

    return "\n".join(xml_parts)
