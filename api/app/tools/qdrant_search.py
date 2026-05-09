"""Qdrant search with OpenAI embeddings and file cache.

Same shape as the other sponsor helpers: live first call, cache replay after.
Embedding model: text-embedding-3-small (1536-dim, $0.02/M tokens).
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

from openai import AsyncOpenAI
from qdrant_client import AsyncQdrantClient


CACHE_DIR = Path(__file__).resolve().parent.parent.parent.parent / "data" / "_cache" / "qdrant"
COLLECTION = "past_wins"
EMBED_MODEL = "text-embedding-3-small"


def _cache_path(query_text: str, limit: int) -> Path:
    key = hashlib.sha256(f"{query_text}|{limit}".encode()).hexdigest()[:16]
    return CACHE_DIR / f"{key}.json"


def _load_cache(path: Path) -> list[dict[str, Any]] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def _save_cache(path: Path, hits: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(hits, indent=2, default=str))


async def search(
    query_text: str,
    *,
    limit: int = 6,
    use_cache_only: bool = False,
) -> list[dict[str, Any]]:
    """Embed `query_text` via OpenAI, search Qdrant, return list of hits.

    Each hit is {score: float, payload: dict}.
    """
    cache_path = _cache_path(query_text, limit)
    cached = _load_cache(cache_path)
    if cached is not None:
        return cached

    if use_cache_only:
        raise RuntimeError(f"No cached Qdrant result for query: {query_text!r}")

    openai_key = os.environ.get("OPENAI_API_KEY")
    qdrant_url = os.environ.get("QDRANT_URL")
    qdrant_key = os.environ.get("QDRANT_API_KEY")
    if not (openai_key and qdrant_url and qdrant_key):
        raise RuntimeError("Missing OPENAI_API_KEY, QDRANT_URL, or QDRANT_API_KEY")

    openai_client = AsyncOpenAI(api_key=openai_key)
    embed_resp = await openai_client.embeddings.create(model=EMBED_MODEL, input=[query_text])
    vector = embed_resp.data[0].embedding
    await openai_client.close()

    qdrant = AsyncQdrantClient(url=qdrant_url, api_key=qdrant_key)
    response = await qdrant.query_points(
        collection_name=COLLECTION,
        query=vector,
        limit=limit,
    )
    hits = [{"score": float(h.score), "payload": dict(h.payload or {})} for h in response.points]
    await qdrant.close()

    _save_cache(cache_path, hits)
    return hits
