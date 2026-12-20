"""Independent configurable embedding provider (HuggingFace, OpenAI, Jina, Ollama, or local fallback)."""

from __future__ import annotations

import hashlib
import logging
import math
import re
from typing import List

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _local_deterministic_embedding(text: str, dim: int = 384) -> List[float]:
    """Deterministic L2-normalized token + character-trigram projection for offline/dev similarity."""
    vec = [0.0] * dim
    cleaned = re.sub(r"[^a-z0-9.\s]", " ", text.lower())
    tokens = cleaned.split()
    if not tokens:
        return vec

    features: List[str] = []
    for tok in tokens:
        features.append(f"w:{tok}")
        if len(tok) >= 3:
            for i in range(len(tok) - 2):
                features.append(f"c:{tok[i:i+3]}")
    for i in range(len(tokens) - 1):
        features.append(f"b:{tokens[i]}_{tokens[i+1]}")

    for feat in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        weight = 1.5 if feat.startswith("w:") else 0.7
        vec[idx] += sign * weight

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [round(v / norm, 6) for v in vec]
    return vec


def generate_embedding(text: str) -> tuple[List[float], str]:
    """Generate an embedding vector using the independently configured embedding provider."""
    settings = get_settings()
    provider = settings.embedding_provider.lower().strip()
    dim = settings.embedding_dimension

    if provider == "openai" and settings.embedding_api_key:
        try:
            resp = httpx.post(
                settings.embedding_api_url or "https://api.openai.com/v1/embeddings",
                headers={"Authorization": f"Bearer {settings.embedding_api_key}"},
                json={"model": settings.embedding_model, "input": text[:8000]},
                timeout=15.0,
            )
            resp.raise_for_status()
            emb = resp.json()["data"][0]["embedding"]
            return emb, f"openai:{settings.embedding_model}"
        except Exception as exc:
            logger.warning("OpenAI embedding request failed (%s); using offline fallback.", exc)

    elif provider == "huggingface" and settings.embedding_api_key:
        try:
            url = (
                settings.embedding_api_url
                or f"https://router.huggingface.co/hf-inference/models/{settings.embedding_model}/pipeline/feature-extraction"
            )
            resp = httpx.post(
                url,
                headers={"Authorization": f"Bearer {settings.embedding_api_key}"},
                json={"inputs": text[:4000]},
                timeout=20.0,
            )
            resp.raise_for_status()
            data = resp.json()
            if isinstance(data, list) and data and isinstance(data[0], list):
                data = data[0]
            if isinstance(data, list) and len(data) > 0:
                return [float(x) for x in data], f"huggingface:{settings.embedding_model}"
        except Exception as exc:
            logger.warning("HuggingFace embedding request failed (%s); using offline fallback.", exc)

    elif provider == "jina" and settings.embedding_api_key:
        try:
            resp = httpx.post(
                settings.embedding_api_url or "https://api.jina.ai/v1/embeddings",
                headers={"Authorization": f"Bearer {settings.embedding_api_key}"},
                json={"model": settings.embedding_model, "input": [text[:6000]]},
                timeout=15.0,
            )
            resp.raise_for_status()
            emb = resp.json()["data"][0]["embedding"]
            return emb, f"jina:{settings.embedding_model}"
        except Exception as exc:
            logger.warning("Jina embedding request failed (%s); using offline fallback.", exc)

    elif provider == "ollama":
        try:
            resp = httpx.post(
                settings.embedding_api_url or "http://127.0.0.1:11434/api/embeddings",
                json={"model": settings.embedding_model, "prompt": text[:4000]},
                timeout=15.0,
            )
            resp.raise_for_status()
            emb = resp.json()["embedding"]
            return emb, f"ollama:{settings.embedding_model}"
        except Exception as exc:
            logger.warning("Ollama embedding request failed (%s); using offline fallback.", exc)

    return _local_deterministic_embedding(text, dim=dim), f"local_hash:{dim}d"


def cosine_similarity(a: List[float], b: List[float]) -> float:
    """Compute cosine similarity between two equal-length float vectors."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)
