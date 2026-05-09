"""Synthesizer — combines transcript + customer context, scores the deal,
drafts the follow-up email in the rep's voice, and decides if a Codex runtime
tool is needed.

Uses OpenAI structured chat (cached). Falls back to canned output if the API
is unreachable AND no cache exists.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from app.agents.base import Agent
from app.schemas import (
    ActionItem,
    AgentName,
    ResultEvent,
    ScoreDimension,
    Signal,
    SignalType,
    Sponsor,
    SynthesizerPayload,
    ThinkingEvent,
    ToolCallEvent,
)
from app.tools import openai_chat


DATA_DIR = Path(__file__).resolve().parent.parent.parent.parent / "data"


# ── Context loaders ─────────────────────────────────────────────────────────

def _load_transcript(customer_id: str) -> dict[str, Any] | None:
    path = DATA_DIR / "transcripts" / f"{customer_id}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text())


def _load_persona(customer_id: str) -> dict[str, Any] | None:
    path = DATA_DIR / "customers" / f"{customer_id}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text())


def _load_history(customer_id: str) -> list[dict[str, Any]]:
    path = DATA_DIR / "customer_history" / f"{customer_id}.jsonl"
    if not path.exists():
        return []
    out = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def _load_past_wins() -> list[dict[str, Any]]:
    path = DATA_DIR / "past_wins.jsonl"
    if not path.exists():
        return []
    out = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def _load_voice_corpus() -> list[str]:
    """Return all email_*.txt files concatenated as a list of bodies."""
    voice_dir = DATA_DIR / "voice_corpus"
    if not voice_dir.exists():
        return []
    return [p.read_text() for p in sorted(voice_dir.glob("email_*.txt"))]


# ── Prompt construction ────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are Salesage's Synthesizer agent. You read a sales call transcript plus contextual data, and produce a structured post-meeting analysis.

Your job:
1. Score the closeness of the deal across 5 dimensions (each 0–2): discovery, engagement, buying_signals, champion_pattern_fit, sentiment_trajectory. Cite specific transcript turns as evidence.
2. Detect 4–6 weak signals from the transcript across these types: buying, risk, hidden, political, urgency, follow_up, tone_mismatch. Cite the turn_idx (0-based) and the customer's exact words.
3. Draft a follow-up email FROM THE REP TO THE CUSTOMER. The email MUST mirror the rep's voice as captured in the voice corpus provided — match sentence rhythm, hedge-words ("may be worth", "I think we'd"), sign-off conventions, plain professional tone, no SaaS-bro language. Sign as "Mike". Address the customer by their first name. The email should reference the customer history when relevant — particularly any earlier inbound where the customer expressed frustration with their current vendor (this is a high-value emotional callback).
4. Produce 2–4 concrete action items (title, when, owner). Owners are "rep", "Salesage", or a named team.
5. Produce 3 follow-up questions the rep should keep ready.
6. Decide if the call needs a runtime tool that Codex should generate on demand. Lean toward YES when:
   - The customer has a quantitative bar a stakeholder needs to clear (payback period, ROI threshold, MTBF comparison) — a CUSTOM model/calculator helps the rep land it
   - The customer references prior vendor burn / platform trauma that needs a comparative analysis
   - The customer's register / style requires a specialized analysis (GenZ resonance, technical-jargon density)
   Set needs_runtime_tool to a short snake_case tool name (e.g., "payback_period_modeler", "switching_cost_simulator", "mtbf_comparator", "genz_resonance_analyzer"). Use null only when no such custom tool would help.

OUTPUT FORMAT — STRICT JSON matching this exact shape (no commentary, no markdown):
{
  "closeness_breakdown": [
    {"dimension": "discovery", "score": 0|1|2, "evidence": "specific quote or turn ref"},
    {"dimension": "engagement", "score": 0|1|2, "evidence": "..."},
    {"dimension": "buying_signals", "score": 0|1|2, "evidence": "..."},
    {"dimension": "champion_pattern_fit", "score": 0|1|2, "evidence": "..."},
    {"dimension": "sentiment_trajectory", "score": 0|1|2, "evidence": "..."}
  ],
  "signals": [
    {"type": "buying|risk|hidden|political|urgency|follow_up|tone_mismatch", "text": "short label", "evidence": "exact quote", "turn_idx": <int>}
  ],
  "drafted_email": "Hi <Name>,\\n\\n...\\n\\n— Mike",
  "action_items": [
    {"title": "...", "when": "...", "owner": "rep|Salesage|<team>"}
  ],
  "follow_up_questions": ["...", "...", "..."],
  "needs_runtime_tool": "<snake_case_name>" | null
}"""


def _build_user_prompt(
    persona: dict[str, Any] | None,
    transcript: dict[str, Any] | None,
    history: list[dict[str, Any]],
    past_wins: list[dict[str, Any]],
    voice_corpus: list[str],
) -> str:
    chunks: list[str] = []

    if persona:
        chunks.append("=== CUSTOMER PERSONA ===\n" + json.dumps(persona, indent=2))

    if transcript:
        chunks.append("=== TRANSCRIPT (turn-indexed, 0-based) ===")
        lines = [
            f"[{i}] {turn['speaker']} [{turn['ts']}]: {turn['text']}"
            for i, turn in enumerate(transcript.get("turns", []))
        ]
        chunks.append("\n".join(lines))

    if history:
        chunks.append("=== CUSTOMER HISTORY (prior touches) ===")
        chunks.append(
            "\n".join(
                f"- {t.get('ts','')} {t.get('direction','')} from {t.get('from','')}: {t.get('summary','')}"
                + (f"\n    excerpt: \"{t.get('excerpt','')[:280]}\"" if t.get('excerpt') else "")
                for t in history
            )
        )

    if past_wins:
        # Top 4 by similarity / cluster overlap with this customer would be ideal,
        # but cheap version: just include all 10 and let the model pick.
        chunks.append("=== PAST WINS COHORT (for case-study references) ===")
        chunks.append(
            "\n".join(
                f"- {w['company']} ({w.get('sector','')}, ${w.get('deal_size_usd','?')}, "
                f"closed {w.get('days_to_close','?')}d): "
                f"played {w.get('sequence_played',[])}, tags {w.get('cluster_tags',[])}"
                for w in past_wins
            )
        )

    if voice_corpus:
        chunks.append("=== REP VOICE CORPUS — match this rep's voice exactly when drafting the email ===")
        for i, email in enumerate(voice_corpus, 1):
            chunks.append(f"--- voice sample {i} ---\n{email.strip()}")

    chunks.append(
        "=== TASK ===\n"
        "Produce the post-meeting synthesis as STRICT JSON matching the schema in the system message. "
        "The drafted_email field is the highest-stakes output — match the rep's voice from the corpus. "
        "If the customer history contains a prior inbound where the customer expressed frustration "
        "with their current vendor, work that callback into the email."
    )
    return "\n\n".join(chunks)


# ── Payload validation + fallback ──────────────────────────────────────────

def _payload_from_dict(d: dict[str, Any]) -> SynthesizerPayload:
    """Coerce the model's JSON into a SynthesizerPayload, tolerantly."""
    return SynthesizerPayload(
        closeness_breakdown=[ScoreDimension(**c) for c in d.get("closeness_breakdown", [])],
        signals=[
            Signal(
                type=SignalType(s["type"]),
                text=s.get("text", ""),
                evidence=s.get("evidence", ""),
                turn_idx=s.get("turn_idx"),
            )
            for s in d.get("signals", [])
        ],
        drafted_email=d.get("drafted_email", ""),
        action_items=[ActionItem(**a) for a in d.get("action_items", [])],
        follow_up_questions=d.get("follow_up_questions", []),
        needs_runtime_tool=d.get("needs_runtime_tool"),
    )


def _fallback_payload(reason: str) -> SynthesizerPayload:
    """Used if OpenAI is unreachable AND no cache exists. Demo-safe."""
    return SynthesizerPayload(
        closeness_breakdown=[
            ScoreDimension(dimension="discovery", score=2, evidence="(fallback: live model unavailable)"),
            ScoreDimension(dimension="engagement", score=2, evidence="(fallback)"),
            ScoreDimension(dimension="buying_signals", score=1, evidence="(fallback)"),
            ScoreDimension(dimension="champion_pattern_fit", score=1, evidence="(fallback)"),
            ScoreDimension(dimension="sentiment_trajectory", score=0, evidence="(fallback)"),
        ],
        signals=[],
        drafted_email=f"[Synthesizer fallback — live model call failed: {reason}]",
        action_items=[],
        follow_up_questions=[],
        needs_runtime_tool=None,
    )


# ── Cache key ──────────────────────────────────────────────────────────────

def _cache_key(customer_id: str, transcript: dict[str, Any] | None) -> str:
    """Stable per (customer, transcript-content). Re-running same demo replays."""
    if transcript:
        h = hashlib.sha256(json.dumps(transcript, sort_keys=True).encode()).hexdigest()[:8]
    else:
        h = "no-transcript"
    return f"synth_{customer_id}_{h}"


# ── Agent ──────────────────────────────────────────────────────────────────

class Synthesizer(Agent):
    name = AgentName.SYNTHESIZER
    sponsor = Sponsor.CODEX

    async def run(self) -> AsyncIterator[ThinkingEvent | ToolCallEvent | ResultEvent]:
        customer_id = self.ctx.get("customer_id", "")
        persona = _load_persona(customer_id)
        transcript = _load_transcript(customer_id)
        history = _load_history(customer_id)
        past_wins = _load_past_wins()
        voice_corpus = _load_voice_corpus()

        # Build prompts
        user_prompt = _build_user_prompt(persona, transcript, history, past_wins, voice_corpus)
        cache_key = _cache_key(customer_id, transcript)

        # Visual pacing — start the API call in background, yield thinking events
        # so the UI feels alive even on a cold cache.
        yield self.thinking("Reading transcript + persona + customer history")
        call_task: asyncio.Task[dict[str, Any]] = asyncio.create_task(
            openai_chat.structured_chat(
                system=SYSTEM_PROMPT,
                user=user_prompt,
                cache_key=cache_key,
            )
        )
        await asyncio.sleep(0.5)

        yield self.thinking(f"Loading rep voice corpus ({len(voice_corpus)} emails) for tone-matching")
        await asyncio.sleep(0.6)

        yield self.thinking("Scoring 5 dimensions against MEDDIC rubric")
        await asyncio.sleep(0.6)

        yield self.tool_call(
            tool="openai.structured_chat",
            args_summary=f"voice=rep_corpus_{len(voice_corpus)} · history_callback · past_wins_cohort",
        )
        await asyncio.sleep(0.8)

        try:
            raw = await call_task
            payload = _payload_from_dict(raw)
            # If the model decided we need a runtime tool, emit one more thinking event
            if payload.needs_runtime_tool:
                yield self.thinking(
                    f"Detected register/pattern needing runtime help — requesting {payload.needs_runtime_tool} from Codex"
                )
                await asyncio.sleep(0.3)
        except Exception as e:
            payload = _fallback_payload(str(e))

        # Synthesizer aggregates; doesn't add to score. Researcher / PM / Codex each contribute +1.
        yield self.result(payload=payload.model_dump(), score_delta=0)
