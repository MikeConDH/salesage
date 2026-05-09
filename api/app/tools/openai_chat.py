"""OpenAI structured chat with file cache + fallback.

Same shape as `tavily_search.search`: hits the live API the first time, replays
from disk thereafter. Cache key is supplied by the caller so the agent owns the
key derivation (typically: customer_id + content hash).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from openai import AsyncOpenAI


CACHE_DIR = Path(__file__).resolve().parent.parent.parent.parent / "data" / "_cache" / "openai"


def _cache_path(cache_key: str) -> Path:
    safe = cache_key.replace("/", "_")
    return CACHE_DIR / f"{safe}.json"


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


async def structured_chat(
    *,
    system: str,
    user: str,
    cache_key: str,
    model: str | None = None,
    use_cache_only: bool = False,
) -> dict[str, Any]:
    """Send a chat completion that must return JSON, with caching.

    Returns the parsed JSON response (a dict). Caller is responsible for
    validating the shape.

    use_cache_only=True forces cache-replay (set on demo day to avoid live calls).
    """
    cache_path = _cache_path(cache_key)
    cached = _load_cache(cache_path)
    if cached is not None:
        return cached

    if use_cache_only:
        raise RuntimeError(f"No cached OpenAI result for cache_key: {cache_key!r}")

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY not set in environment")

    # gpt-5-codex (a common .env default) is /v1/responses-only and 404s on
    # chat.completions, so we don't fall through to OPENAI_MODEL. Default to
    # gpt-4o which is chat.completions-compatible and good at email drafting.
    chosen_model = model or os.environ.get("OPENAI_SYNTH_MODEL", "gpt-4o")

    client = AsyncOpenAI(api_key=api_key)
    response = await client.chat.completions.create(
        model=chosen_model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        response_format={"type": "json_object"},
    )

    content_str = response.choices[0].message.content or "{}"
    parsed = json.loads(content_str)
    _save_cache(cache_path, parsed)
    return parsed
