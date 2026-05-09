"""Tavily-backed search with file cache + fallback.

Designed for hackathon stage-safety:
  - First call hits the live API and writes the response to disk.
  - Subsequent calls with the same query replay from disk (instant + offline-safe).
  - On API failure, falls back to cache; if no cache exists, raises.

Cache key = sha256(query)[:16] → /data/_cache/tavily/<key>.json.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

from tavily import AsyncTavilyClient


CACHE_DIR = Path(__file__).resolve().parent.parent.parent.parent / "data" / "_cache" / "tavily"


def _cache_path(query: str, max_results: int) -> Path:
    key = hashlib.sha256(f"{query}|{max_results}".encode()).hexdigest()[:16]
    return CACHE_DIR / f"{key}.json"


def _load_cache(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def _save_cache(path: Path, response: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(response, indent=2, default=str))


async def search(
    query: str,
    *,
    max_results: int = 8,
    include_answer: bool = True,
    use_cache_only: bool = False,
    topic: str = "news",
    time_range: str = "month",
) -> dict[str, Any]:
    """Search Tavily with caching. Returns the raw Tavily response dict.

    Defaults: news topic, last month. Both reduce the rate of garbage hits
    (binary file dumps, vocab lists, spam SEO pages) that "general" search
    sometimes returns. max_results bumped because we filter aggressively
    downstream.

    use_cache_only=True forces cache-replay (set on demo day to avoid live calls).
    """
    cache_path = _cache_path(query, max_results)
    cached = _load_cache(cache_path)

    if cached is not None:
        return cached

    if use_cache_only:
        raise RuntimeError(f"No cached Tavily result for query: {query!r}")

    api_key = os.environ.get("TAVILY_API_KEY")
    if not api_key:
        raise RuntimeError("TAVILY_API_KEY not set in environment")

    client = AsyncTavilyClient(api_key=api_key)
    response = await client.search(
        query=query,
        max_results=max_results,
        include_answer=include_answer,
        search_depth="basic",
        topic=topic,
        time_range=time_range,
    )
    _save_cache(cache_path, response)
    return response
