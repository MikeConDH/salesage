"""Researcher — Tavily-grounded external context.

Loads customer persona, builds an industry-context query, runs it through Tavily
(with disk cache for stage-safety), maps results to ResearcherPayload.

Window/pause flags are still hand-derived per customer for now — interpreting
search results into them is an OpenAI Friday-night extension.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from app.agents.base import Agent
from app.schemas import (
    AgentName,
    Citation,
    PauseFlag,
    ResearcherPayload,
    ResultEvent,
    Sponsor,
    ThinkingEvent,
    ToolCallEvent,
    WindowFlag,
)
from app.tools import tavily_search


DATA_DIR = Path(__file__).resolve().parent.parent.parent.parent / "data"


# ── Per-customer interpretation: window flags + pause flags ────────────────
# These are judgments a senior rep would make from the search results +
# customer context. We hand-curate per hero customer for now.

CUSTOMER_FLAGS: dict[str, dict[str, list[dict[str, str]]]] = {
    "steelcrest-hamtramck": {
        "window": [
            {
                "icon": "🎯",
                "label": "Champion-forming window",
                "rationale": "New VP Ops Diane at 47-day mark; quick-win 90-day window in 43 days",
            },
            {
                "icon": "💰",
                "label": "Capex cliff",
                "rationale": "Q2 close June 30 — capex lands or punts to FY27",
            },
            {
                "icon": "🏭",
                "label": "Detroit Tier 2 momentum",
                "rationale": "Industry capex up across automotive Tier 2 suppliers Q2 2026",
            },
        ],
        "pause": [
            {
                "icon": "⚠️",
                "label": "Plainfield switching-cost trauma",
                "rationale": "Prior platform ripped out after 14 months — bundle disclosure non-negotiable",
            },
        ],
    },
}


def _build_query(persona: dict[str, Any] | None) -> tuple[str, str]:
    """Return (display_query, search_query) for the customer's industry context."""
    if persona:
        company = persona["company"]
        industry = company.get("industry", "industrial manufacturing")
        # Short, news-friendly query — news topic ranks recent articles, so
        # we keep the query general (no city/Tier/year cruft).
        search_q = f"{industry} capital expenditure 2026"
        display_q = f"{industry} · capex outlook"
        return display_q, search_q

    return ("industrial manufacturing capex 2026", "industrial manufacturing capital expenditure 2026")


def _is_clean_text(s: str, min_len: int = 40) -> bool:
    """Reject results whose content is binary-junk or vocab-list-like."""
    if not s or len(s) < min_len:
        return False
    # Garbage-ratio heuristic: spreadsheet/binary dumps are dense in
    # non-printable / non-ASCII chars. Real prose is mostly ASCII letters.
    ascii_letters = sum(1 for c in s if c.isalpha() and ord(c) < 128)
    if ascii_letters / len(s) < 0.45:
        return False
    # Vocab-list-like: lots of single-word tokens, very few sentences.
    if s.count(" ") > 30 and s.count(".") < 2:
        return False
    return True


def _persona_for(customer_id: str) -> dict[str, Any] | None:
    path = DATA_DIR / "customers" / f"{customer_id}.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def _good_results(response: dict[str, Any], n: int = 3) -> list[dict[str, Any]]:
    """Pick the top N results that pass the clean-text filter."""
    out: list[dict[str, Any]] = []
    for r in response.get("results", []):
        snippet = (r.get("content") or "").strip().replace("\n", " ")
        title = (r.get("title") or "").strip()
        if not _is_clean_text(snippet) or not title:
            continue
        out.append({**r, "_clean_snippet": snippet})
        if len(out) >= n:
            break
    return out


def _findings_from_results(results: list[dict[str, Any]]) -> list[str]:
    findings: list[str] = []
    for r in results:
        title = r.get("title", "").strip()
        snippet = r.get("_clean_snippet", "")
        first = snippet.split(". ")[0]
        if not first.endswith("."):
            first += "."
        if len(first) > 200:
            first = first[:200].rsplit(" ", 1)[0] + "…"
        findings.append(f"{title} — {first}")
    return findings


def _citations_from_results(results: list[dict[str, Any]]) -> list[Citation]:
    return [
        Citation(label=(r.get("title") or r.get("url", ""))[:80], url=r.get("url"))
        for r in results
        if r.get("url")
    ]


def _fallback_payload(customer_id: str, reason: str) -> ResearcherPayload:
    """Used when Tavily is unreachable AND no cache exists."""
    flags = CUSTOMER_FLAGS.get(customer_id, {})
    return ResearcherPayload(
        findings=[
            "Industry context unavailable — running on cached fallback fixtures.",
            f"(Tavily unreachable: {reason})",
        ],
        citations=[],
        window_flags=[WindowFlag(**f) for f in flags.get("window", [])],
        pause_flags=[PauseFlag(**f) for f in flags.get("pause", [])],
    )


class Researcher(Agent):
    name = AgentName.RESEARCHER
    sponsor = Sponsor.TAVILY

    async def run(self) -> AsyncIterator[ThinkingEvent | ToolCallEvent | ResultEvent]:
        customer_id = self.ctx.get("customer_id", "")
        persona = _persona_for(customer_id)
        company_name = persona["company"]["name"] if persona else "this customer"
        display_q, search_q = _build_query(persona)

        yield self.thinking(f"Pulling industry context for {company_name}")

        # Fire the network call concurrent with the visual pacing pause.
        search_task = asyncio.create_task(tavily_search.search(search_q, max_results=5))
        await asyncio.sleep(0.6)

        yield self.tool_call(tool="tavily.search", args_summary=display_q)
        await asyncio.sleep(0.9)

        try:
            response = await search_task
            results = _good_results(response, n=3)
            if not results:
                raise RuntimeError("no clean results after filtering")
            findings = _findings_from_results(results)
            citations = _citations_from_results(results)

            flags = CUSTOMER_FLAGS.get(customer_id, {})
            payload = ResearcherPayload(
                findings=findings,
                citations=citations,
                window_flags=[WindowFlag(**f) for f in flags.get("window", [])],
                pause_flags=[PauseFlag(**f) for f in flags.get("pause", [])],
            )
        except Exception as e:
            payload = _fallback_payload(customer_id, str(e))

        yield self.result(payload=payload.model_dump(), score_delta=1)
