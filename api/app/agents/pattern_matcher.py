"""Pattern Matcher — Qdrant-backed cohort + outcome correlation.

Builds a query embedding from the customer's persona, searches the past_wins
collection in Qdrant Cloud, computes cohort statistics ("X of N took the same
play"), and returns a PatternMatcherPayload.

Sequence-step names map to human-readable plays via PLAY_DESCRIPTIONS.
"""

from __future__ import annotations

import asyncio
import json
from collections import Counter
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from app.agents.base import Agent
from app.schemas import (
    AgentName,
    PatternMatcherPayload,
    ResultEvent,
    SimilarWin,
    Sponsor,
    ThinkingEvent,
    ToolCallEvent,
)
from app.tools import qdrant_search


DATA_DIR = Path(__file__).resolve().parent.parent.parent.parent / "data"


# ── Per-play human-readable descriptions ────────────────────────────────────
# Synthesizer uses these recommended_plays as guidance for action items;
# clear sentences > snake_case tokens.

PLAY_DESCRIPTIONS: dict[str, str] = {
    "mtbf_data_drop": "Send MTBF white paper within 48h (high-moisture in-spec data)",
    "payback_calculator": "Deliver payback model targeting <14 months to clear Marcus's bar",
    "new_vp_named_intro": "Day-5 follow-up naming Diane (new VP, 47-day champion window)",
    "champion_brief": "Brief Brent as floor champion ahead of EOD Monday window",
    "case_study": "Send relevant case study within 48h",
    "champion_question": "Day-5 champion-finding question naming the new VP",
    "reference_call": "Schedule peer reference call week 2",
    "roi_calculator": "Build ROI calculator against named operational metrics",
    "demo": "Schedule technical demo with engineering",
    "rfq_response": "Lock RFQ response inside the EOD Monday window",
    "quick_win_calculator": "Quick-win calculator for the VP's 90-day stake",
    "platform_demo": "Schedule platform-wide capability demo",
    "renewal_review": "Send renewal review with usage trends",
    "discovery": "Send a structured discovery questionnaire",
    "brand_alignment": "Build brand-alignment one-pager",
    "public_collateral": "Send public collateral (no rep cycles spent)",
    "no_rep_action": "Hold rep action — wait for explicit DM signal",
    "seasonal_pricing": "Send seasonal pricing sheet",
}


# ── Persona → query string ─────────────────────────────────────────────────
# Mirror the seed doc format so the embedding lands in the same neighborhood.

INDUSTRY_TO_SECTOR: dict[str, str] = {
    "automotive driveline components": "automotive_tier_2",
    "automotive driveline": "automotive_tier_2",
    "industrial manufacturing": "industrial_metal_fab",
    "industrial controls": "industrial",
}


def _load_persona(customer_id: str) -> dict[str, Any] | None:
    path = DATA_DIR / "customers" / f"{customer_id}.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def _build_query_text(persona: dict[str, Any] | None) -> str:
    """Mirror past_wins doc format for embedding alignment."""
    if not persona:
        return (
            "Company sector: industrial_metal_fab. Size: mid_market. "
            "Contact role: ops_manager. Buyer state at level 4: new_boss, fiscal_pressure. "
            "Cluster tags: industrial, midwest, new_vp_window, fiscal_pressure. Outcome: won"
        )

    company = persona.get("company", {})
    industry = company.get("industry", "")
    sector = INDUSTRY_TO_SECTOR.get(industry, industry.lower().replace(" ", "_") or "industrial")
    size = company.get("size", "mid_market")
    role = (persona.get("role", "facility_manager") or "").lower().replace(" ", "_")

    journey = persona.get("journey_state", {}) or {}
    blocking = " ".join(journey.get("blocking_factors", []) or []).lower()
    accelerators = " ".join(journey.get("accelerators", []) or []).lower()

    state_l4: list[str] = []
    if any(token in blocking + accelerators for token in ["new vp", "new boss", "champion-window", "champion window"]):
        state_l4.append("new_boss")
    if any(token in blocking + accelerators for token in ["payback", "marcus", "skeptic", "finance"]):
        state_l4.append("skeptic_finance")
    if any(token in blocking + accelerators for token in ["capex", "fiscal", "deadline", "june 30", "q2 close"]):
        state_l4.append("fiscal_pressure")
    if not state_l4:
        state_l4 = ["new_boss", "fiscal_pressure"]

    cluster_tags = ["industrial", "midwest", sector, "new_vp_window", "fiscal_pressure", "skeptic_finance"]

    return (
        f"Company sector: {sector}. Size: {size}. Contact role: {role}. "
        f"Buyer state at level 4: {', '.join(state_l4)}. "
        f"Cluster tags: {', '.join(cluster_tags)}. Outcome: won"
    )


# ── Hits → PatternMatcherPayload ────────────────────────────────────────────

def _build_payload(hits: list[dict[str, Any]]) -> PatternMatcherPayload:
    if not hits:
        return PatternMatcherPayload(
            similar_wins=[],
            personality_cluster="(empty cohort)",
            cohort_size=0,
            cohort_match="No matching cohort",
            recommended_plays=[],
        )

    # Top-3 for the similar_wins panel
    similar_wins = [
        SimilarWin(
            company=h["payload"].get("company", "?"),
            deal_size_usd=int(h["payload"].get("deal_size_usd", 0)),
            similarity=round(h["score"], 2),
            days_to_close=int(h["payload"].get("days_to_close", 0)),
            sequence_played=list(h["payload"].get("sequence_played", [])),
            cluster_tags=list(h["payload"].get("cluster_tags", [])),
        )
        for h in hits[:3]
    ]

    # Cohort analysis: among won deals in the result set, what sequence is most common?
    won_hits = [h for h in hits if h["payload"].get("outcome") == "won"]
    seq_counts = Counter(tuple(h["payload"].get("sequence_played", [])) for h in won_hits)

    if seq_counts:
        top_seq, top_count = seq_counts.most_common(1)[0]
        # Strip empty tuples
        if top_seq:
            seq_pretty = " -> ".join(top_seq)
            cohort_match = f"{top_count} of {len(won_hits)} wins in this cohort played: {seq_pretty}"
            recommended_plays = [
                PLAY_DESCRIPTIONS.get(step, step.replace("_", " ").title())
                for step in top_seq
            ]
        else:
            cohort_match = f"{len(won_hits)} of {len(hits)} hits closed; sequences vary"
            recommended_plays = []
    else:
        cohort_match = f"{len(hits)} similar deals; outcomes mixed"
        recommended_plays = []

    # Personality cluster: derive a punchy line from the dominant cluster_tags.
    all_tags = Counter(
        tag for h in hits for tag in h["payload"].get("cluster_tags", [])
    )
    half = max(1, len(hits) // 2)
    skeptic = all_tags.get("skeptic_finance", 0) >= half
    new_vp = all_tags.get("new_vp_window", 0) >= half
    automotive = all_tags.get("automotive_tier_2", 0) >= half
    if skeptic and new_vp:
        cluster_line = "pragmatic-skeptical industrial buyer in a new-VP champion-forming window"
    elif automotive and new_vp:
        cluster_line = "automotive Tier-2 supplier in a new-VP capex window"
    elif automotive:
        cluster_line = "automotive Tier-2 supplier, capex-pressured mid-market"
    elif new_vp:
        cluster_line = "industrial buyer in a new-VP champion-forming window"
    else:
        cluster_line = "industrial mid-market buyer"

    return PatternMatcherPayload(
        similar_wins=similar_wins,
        personality_cluster=cluster_line,
        cohort_size=len(hits),
        cohort_match=cohort_match,
        recommended_plays=recommended_plays[:4],
    )


def _fallback_payload(reason: str) -> PatternMatcherPayload:
    return PatternMatcherPayload(
        similar_wins=[],
        personality_cluster=f"(Qdrant unreachable: {reason[:60]})",
        cohort_size=0,
        cohort_match="Cohort lookup failed; running on defaults.",
        recommended_plays=[],
    )


# ── Agent ───────────────────────────────────────────────────────────────────

class PatternMatcher(Agent):
    name = AgentName.PATTERN_MATCHER
    sponsor = Sponsor.QDRANT

    async def run(self) -> AsyncIterator[ThinkingEvent | ToolCallEvent | ResultEvent]:
        customer_id = self.ctx.get("customer_id", "")
        persona = _load_persona(customer_id)
        query_text = _build_query_text(persona)
        customer_name = persona.get("name", "this customer") if persona else "this customer"

        yield self.thinking(f"Embedding deal-state vector for {customer_name}")
        search_task = asyncio.create_task(qdrant_search.search(query_text, limit=6))
        await asyncio.sleep(0.5)

        yield self.tool_call(
            tool="qdrant.query_points",
            args_summary=f"collection=past_wins, k=6, embed=text-embedding-3-small",
        )
        await asyncio.sleep(0.9)

        try:
            hits = await search_task
            payload = _build_payload(hits)
        except Exception as e:
            payload = _fallback_payload(str(e))

        yield self.result(payload=payload.model_dump(), score_delta=1)
