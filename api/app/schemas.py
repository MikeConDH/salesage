"""SSE event contract — locked Day 1. FE/BE seam.

Every claw run is a stream of ClawEvent objects. The browser routes events to
the matching AgentCard by `agent` field; payload shape is determined by agent.

Per-agent payload models live alongside so agents can construct typed payloads
internally and dump to dict at the SSE boundary.
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field


# ── Enums ──────────────────────────────────────────────────────────────────

class AgentName(str, Enum):
    RESEARCHER = "researcher"
    PATTERN_MATCHER = "pattern_matcher"
    SYNTHESIZER = "synthesizer"
    CODEX_TOOL_BUILDER = "codex_tool_builder"


class Sponsor(str, Enum):
    TAVILY = "tavily"
    QDRANT = "qdrant"
    VULTR = "vultr"
    CODEX = "codex"


class SignalType(str, Enum):
    """Peer-tightened taxonomy. Used as overlay labels in the UI."""
    BUYING = "buying"
    RISK = "risk"
    HIDDEN = "hidden"
    POLITICAL = "political"
    URGENCY = "urgency"
    FOLLOW_UP = "follow_up"
    TONE_MISMATCH = "tone_mismatch"


# ── Shared types ───────────────────────────────────────────────────────────

class Citation(BaseModel):
    label: str
    url: str | None = None


class WindowFlag(BaseModel):
    """Favorable timing signal. Modifier layer — does not affect score."""
    icon: str
    label: str
    rationale: str


class PauseFlag(BaseModel):
    """Unfavorable timing or ethics signal. Pauses or softens action."""
    icon: str
    label: str
    rationale: str


# ── Per-agent payload models ───────────────────────────────────────────────

class ResearcherPayload(BaseModel):
    findings: list[str]
    citations: list[Citation]
    window_flags: list[WindowFlag] = []
    pause_flags: list[PauseFlag] = []


class SimilarWin(BaseModel):
    company: str
    deal_size_usd: int
    similarity: float
    days_to_close: int
    sequence_played: list[str]
    cluster_tags: list[str]


class PatternMatcherPayload(BaseModel):
    similar_wins: list[SimilarWin]
    personality_cluster: str
    cohort_size: int
    cohort_match: str
    recommended_plays: list[str]


class ScoreDimension(BaseModel):
    dimension: str
    score: int
    evidence: str


class Signal(BaseModel):
    type: SignalType
    text: str
    evidence: str
    turn_idx: int | None = None


class ActionItem(BaseModel):
    title: str
    when: str
    owner: str


class SynthesizerPayload(BaseModel):
    closeness_breakdown: list[ScoreDimension]
    signals: list[Signal]
    drafted_email: str
    action_items: list[ActionItem]
    follow_up_questions: list[str]
    needs_runtime_tool: str | None = None


class GeneratedTool(BaseModel):
    tool_name: str
    code: str
    output_json: str
    elapsed_ms: int


class CodexToolBuilderPayload(BaseModel):
    requested_by: AgentName
    purpose: str
    tool: GeneratedTool


# ── Event envelope (discriminated by `phase`) ──────────────────────────────

class BaseEvent(BaseModel):
    agent: AgentName
    sponsor_used: Sponsor
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    score_delta: int = 0


class ThinkingEvent(BaseEvent):
    phase: Literal["thinking"] = "thinking"
    note: str


class ToolCallEvent(BaseEvent):
    phase: Literal["tool_call"] = "tool_call"
    tool: str
    args_summary: str


class ResultEvent(BaseEvent):
    phase: Literal["result"] = "result"
    payload: dict[str, Any]
    evidence: str | None = None


class ErrorEvent(BaseEvent):
    phase: Literal["error"] = "error"
    message: str


ClawEvent = Annotated[
    ThinkingEvent | ToolCallEvent | ResultEvent | ErrorEvent,
    Field(discriminator="phase"),
]


# ── Customer / lead models ─────────────────────────────────────────────────

class CallCase(str, Enum):
    HESITANT_CLOSE = "hesitant_close"
    COLD_INBOUND = "cold_inbound"
    EXISTING_RENEWAL = "existing_renewal"
    INFO_GATHERER = "info_gatherer"
    ABUSIVE_CALL = "abusive_call"


class InboxLead(BaseModel):
    id: str
    case: CallCase
    company: str
    headline: str
    recommended_treatment: str


class TranscriptTurn(BaseModel):
    speaker: Literal["rep", "customer"]
    text: str
    ts: str


class TranscriptAnnotation(BaseModel):
    turn_idx: int
    type: SignalType
    note: str


class Transcript(BaseModel):
    customer_id: str
    duration_min: int
    rep_name: str
    turns: list[TranscriptTurn]
    annotations: list[TranscriptAnnotation] = []
