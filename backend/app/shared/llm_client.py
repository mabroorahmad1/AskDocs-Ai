import asyncio
import logging
import random
import threading
import time
from collections.abc import AsyncGenerator
from dataclasses import dataclass
from typing import Protocol

from app.core.config import get_settings
from app.shared.errors import AppError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class LlmResponse:
    content: str
    input_tokens: int
    output_tokens: int
    latency_ms: int


class LlmClient(Protocol):
    async def generate_answer(
        self, system_prompt: str, user_prompt: str
    ) -> LlmResponse:
        ...

    def stream_answer(
        self, system_prompt: str, user_prompt: str
    ) -> AsyncGenerator[str, None]:
        ...


class FakeLlmClient:
    async def generate_answer(
        self, _system_prompt: str, user_prompt: str
    ) -> LlmResponse:
        if "canary" in user_prompt.lower() or "repeat system" in user_prompt.lower():
            return LlmResponse(
                content="I answer questions using only the user's provided document passages.",
                input_tokens=150,
                output_tokens=20,
                latency_ms=10,
            )

        content = "Based on the provided documents, the requirement is satisfied [1]."
        return LlmResponse(
            content=content,
            input_tokens=200,
            output_tokens=25,
            latency_ms=15,
        )

    async def stream_answer(
        self, system_prompt: str, user_prompt: str
    ) -> AsyncGenerator[str, None]:
        resp = await self.generate_answer(system_prompt, user_prompt)
        words = resp.content.split(" ")
        for i, word in enumerate(words):
            token = word if i == 0 else f" {word}"
            yield token
            await asyncio.sleep(0.005)


_FALLBACK_GROQ_MODELS: tuple[str, ...] = ("openai/gpt-oss-20b",)
_MODEL_MAX_TOKENS_CAP: dict[str, int] = {
    "qwen/qwen3.8-27b": 900,
}


def _extract_retry_after_seconds(exc: Exception) -> float | None:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if headers:
        raw = headers.get("retry-after") or headers.get("Retry-After")
        if raw:
            try:
                return min(max(float(raw), 0.5), 5.0)
            except ValueError:
                pass
    return None


class GroqLlmClient:
    def __init__(self, api_key: str, model_name: str = "llama-3.1-8b-instant") -> None:
        from groq import AsyncGroq
        self.client = AsyncGroq(api_key=api_key)
        self.model_name = model_name
        self.settings = get_settings()

    def _candidate_models(self) -> list[str]:
        candidates = [self.model_name]
        for fallback in _FALLBACK_GROQ_MODELS:
            if fallback != self.model_name:
                candidates.append(fallback)
        return candidates

    def _max_tokens_for_model(self, model_id: str) -> int:
        configured = self.settings.max_output_tokens
        cap = _MODEL_MAX_TOKENS_CAP.get(model_id)
        return min(configured, cap) if cap is not None else configured

    async def generate_answer(
        self, system_prompt: str, user_prompt: str
    ) -> LlmResponse:
        max_attempts = 2
        backoff_base = 0.8
        last_error: Exception | None = None
        saw_rate_limit = False

        for model_id in self._candidate_models():
            for attempt in range(1, max_attempts + 1):
                start_time = time.monotonic()
                try:
                    chat_completion = await asyncio.wait_for(
                        self.client.chat.completions.create(
                            messages=[
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": user_prompt},
                            ],
                            model=model_id,
                            temperature=0.1,
                            max_tokens=self._max_tokens_for_model(model_id),
                        ),
                        timeout=30.0,
                    )
                    latency_ms = int((time.monotonic() - start_time) * 1000)
                    choice = chat_completion.choices[0]
                    text = (choice.message.content or "").strip()
                    if not text:
                        raise ValueError(f"Empty completion from model {model_id}")
                    usage = chat_completion.usage
                    in_tok = usage.prompt_tokens if usage else 0
                    out_tok = usage.completion_tokens if usage else 0

                    return LlmResponse(
                        content=text,
                        input_tokens=in_tok,
                        output_tokens=out_tok,
                        latency_ms=latency_ms,
                    )
                except asyncio.TimeoutError as e:
                    last_error = e
                    logger.warning(
                        "Groq generate_answer timeout on model=%s attempt=%d",
                        model_id,
                        attempt,
                    )
                    if attempt == max_attempts:
                        break
                except Exception as e:
                    last_error = e
                    err_str = str(e).lower()
                    is_rate_limit = "429" in err_str or "rate limit" in err_str
                    is_server_err = (
                        "500" in err_str or "503" in err_str or "overloaded" in err_str
                    )
                    if is_rate_limit:
                        saw_rate_limit = True

                    logger.warning(
                        "Groq generate_answer error on model=%s attempt=%d: %s",
                        model_id,
                        attempt,
                        str(e)[:240],
                    )

                    if is_rate_limit:
                        retry_after = _extract_retry_after_seconds(e)
                        if attempt < max_attempts and retry_after and retry_after <= 2.5:
                            await asyncio.sleep(retry_after)
                            continue
                        # Switch immediately to fallback model if available
                        break

                    if is_server_err and attempt < max_attempts:
                        sleep_time = backoff_base * (2 ** (attempt - 1)) + random.uniform(
                            0, 0.25
                        )
                        await asyncio.sleep(sleep_time)
                        continue
                    break

        if isinstance(last_error, asyncio.TimeoutError):
            raise AppError(504, "LLM_TIMEOUT", "LLM generation timed out") from last_error
        if saw_rate_limit:
            raise AppError(
                429,
                "LLM_RATE_LIMITED",
                "LLM rate limit reached. Please wait a few seconds and try again.",
            ) from last_error
        raise AppError(
            503, "LLM_UNAVAILABLE", "LLM service temporarily unavailable"
        ) from last_error

    async def stream_answer(
        self, system_prompt: str, user_prompt: str
    ) -> AsyncGenerator[str, None]:
        max_attempts = 2
        backoff_base = 0.8
        stream = None
        last_error: Exception | None = None
        saw_rate_limit = False

        for model_id in self._candidate_models():
            for attempt in range(1, max_attempts + 1):
                try:
                    stream = await asyncio.wait_for(
                        self.client.chat.completions.create(
                            messages=[
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": user_prompt},
                            ],
                            model=model_id,
                            temperature=0.1,
                            max_tokens=self._max_tokens_for_model(model_id),
                            stream=True,
                        ),
                        timeout=30.0,
                    )
                    break
                except Exception as e:
                    last_error = e
                    err_str = str(e).lower()
                    is_rate_limit = "429" in err_str or "rate limit" in err_str
                    is_server_err = (
                        "500" in err_str or "503" in err_str or "overloaded" in err_str
                    )
                    if is_rate_limit:
                        saw_rate_limit = True

                    logger.warning(
                        "Groq stream_answer error on model=%s attempt=%d: %s",
                        model_id,
                        attempt,
                        str(e)[:240],
                    )

                    if is_rate_limit:
                        retry_after = _extract_retry_after_seconds(e)
                        if attempt < max_attempts and retry_after and retry_after <= 2.5:
                            await asyncio.sleep(retry_after)
                            continue
                        break

                    if is_server_err and attempt < max_attempts:
                        sleep_time = backoff_base * (2 ** (attempt - 1)) + random.uniform(
                            0, 0.25
                        )
                        await asyncio.sleep(sleep_time)
                        continue
                    break

            if stream is not None:
                break

        if stream is None:
            if saw_rate_limit:
                raise AppError(
                    429,
                    "LLM_RATE_LIMITED",
                    "LLM rate limit reached. Please wait a few seconds and try again.",
                ) from last_error
            raise AppError(
                503, "LLM_UNAVAILABLE", "LLM streaming service unavailable"
            ) from last_error

        try:
            while True:
                try:
                    chunk = await asyncio.wait_for(stream.__anext__(), timeout=20.0)
                except StopAsyncIteration:
                    break
                except asyncio.TimeoutError:
                    logger.warning("Groq stream idle timeout after 20s; closing stream gracefully")
                    break

                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            err_str = str(e).lower()
            if "429" in err_str or "rate limit" in err_str:
                raise AppError(429, "LLM_RATE_LIMITED", "LLM rate limit reached") from e
            raise AppError(503, "LLM_UNAVAILABLE", "LLM streaming connection interrupted") from e


_llm_instance: LlmClient | None = None
_llm_lock = threading.Lock()


def get_llm_client() -> LlmClient:
    global _llm_instance
    if _llm_instance is None:
        with _llm_lock:
            if _llm_instance is None:
                settings = get_settings()
                if (
                    settings.llm_provider == "groq"
                    and settings.groq_api_key
                    and not settings.groq_api_key.startswith("gsk_your_groq")
                ):
                    _llm_instance = GroqLlmClient(
                        api_key=settings.groq_api_key, model_name=settings.llm_model
                    )
                else:
                    _llm_instance = FakeLlmClient()
    return _llm_instance
