from __future__ import annotations

import gc
import hashlib
import logging
import math
import threading
from pathlib import Path
from typing import Any, Protocol

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_MULTILINGUAL_ONNX_FALLBACK = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
_HF_BGE_M3_URL = (
    "https://router.huggingface.co/hf-inference/models/BAAI/bge-m3/pipeline/feature-extraction"
)
_embedder_lock = threading.Lock()


class Embedder(Protocol):
    dimension: int

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        ...

    def embed_query(self, query: str) -> list[float]:
        ...


class FakeEmbedder:
    dimension: int = 384

    def _hash_to_vector(self, text: str) -> list[float]:
        raw_hash = hashlib.sha256(text.encode("utf-8")).digest()
        vec = []
        for i in range(self.dimension):
            byte_val = raw_hash[i % len(raw_hash)]
            val = (byte_val / 127.5) - 1.0 + (math.sin(i + byte_val) * 0.1)
            vec.append(val)
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [round(x / norm, 6) for x in vec]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._hash_to_vector(t) for t in texts]

    def embed_query(self, query: str) -> list[float]:
        return self._hash_to_vector(query)


class FastEmbedder:
    """
    Zero-fee multilingual embedder supporting BAAI/bge-m3 via HuggingFace Inference API
    (when HF_API_TOKEN is set) and FastEmbed ONNX Runtime on CPU with memory bounds
    tailored for Render's 512MB RAM environment.
    """

    dimension: int = 384

    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5", hf_api_token: str = "") -> None:
        self.requested_model = model_name
        self.hf_api_token = hf_api_token.strip()
        self.model: Any = None
        self._fallback_embedder = FakeEmbedder()
        self._inference_lock = threading.Lock()
        cache_dir = str(Path(__file__).resolve().parents[2] / ".fastembed_cache")

        try:
            from fastembed import TextEmbedding

            supported = {m["model"]: int(m["dim"]) for m in TextEmbedding.list_supported_models()}
            if model_name in supported and supported[model_name] <= 768:
                onnx_model = model_name
                self.dimension = supported[model_name]
            else:
                # Map BAAI/bge-m3 or unsupported models to lightweight multilingual ONNX model
                onnx_model = _MULTILINGUAL_ONNX_FALLBACK
                self.dimension = supported.get(_MULTILINGUAL_ONNX_FALLBACK, 384)

            self.onnx_model_name = onnx_model
            self.model = TextEmbedding(
                model_name=onnx_model,
                cache_dir=cache_dir,
                threads=1,
                enable_cpu_mem_arena=False,
            )
            logger.info("FastEmbedder initialized successfully with model: %s", onnx_model)
        except Exception as e:
            logger.error(
                "FastEmbedder initialization failed (%s); using FakeEmbedder fallback: %s",
                model_name,
                e,
            )
            self.model = None

    def _try_hf_bge_m3(self, texts: list[str]) -> list[list[float]] | None:
        if not self.hf_api_token or self.requested_model.lower() != "baai/bge-m3":
            return None
        try:
            headers = {"Authorization": f"Bearer {self.hf_api_token}"}
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(
                    _HF_BGE_M3_URL,
                    headers=headers,
                    json={"inputs": texts, "options": {"wait_for_model": True}},
                )
                resp.raise_for_status()
                data = resp.json()
                if isinstance(data, list) and data and isinstance(data[0], list):
                    self.dimension = len(data[0])
                    return [[float(x) for x in vec] for vec in data]
        except Exception as e:
            logger.warning("HF BGE-M3 inference fallback to local ONNX: %s", e)
        return None

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        hf_vecs = self._try_hf_bge_m3(texts)
        if hf_vecs is not None:
            return hf_vecs

        if self.model is None:
            return self._fallback_embedder.embed_documents(texts)

        try:
            results: list[list[float]] = []
            with self._inference_lock:
                for i in range(0, len(texts), 4):
                    sub_batch = texts[i : i + 4]
                    for emb in self.model.embed(sub_batch, batch_size=4):
                        results.append([float(x) for x in emb.tolist()])
                    gc.collect()
            return results
        except Exception as e:
            logger.error("FastEmbedder.embed_documents failed; falling back to FakeEmbedder: %s", e)
            return self._fallback_embedder.embed_documents(texts)

    def embed_query(self, query: str) -> list[float]:
        hf_vecs = self._try_hf_bge_m3([query])
        if hf_vecs:
            return hf_vecs[0]

        if self.model is None:
            return self._fallback_embedder.embed_query(query)

        try:
            with self._inference_lock:
                embedding = next(iter(self.model.embed([query], batch_size=1)))
                return [float(x) for x in embedding.tolist()]
        except Exception as e:
            logger.error("FastEmbedder.embed_query failed; falling back to FakeEmbedder: %s", e)
            return self._fallback_embedder.embed_query(query)


_embedder_instance: Embedder | None = None


def get_embedder() -> Embedder:
    global _embedder_instance
    if _embedder_instance is None:
        with _embedder_lock:
            if _embedder_instance is None:
                settings = get_settings()
                if settings.embedding_provider in ("fastembed", "huggingface"):
                    try:
                        _embedder_instance = FastEmbedder(
                            model_name=settings.embedding_model,
                            hf_api_token=settings.hf_api_token,
                        )
                    except Exception as e:
                        logger.error("FastEmbedder construction error; using FakeEmbedder: %s", e)
                        _embedder_instance = FakeEmbedder()
                else:
                    _embedder_instance = FakeEmbedder()
    return _embedder_instance
