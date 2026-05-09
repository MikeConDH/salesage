// TS mirror of api/app/schemas.py — keep in sync.

export type AgentName = "researcher" | "pattern_matcher" | "synthesizer" | "codex_tool_builder";
export type Sponsor = "tavily" | "qdrant" | "vultr" | "codex";

export type SignalType =
  | "buying" | "risk" | "hidden" | "political" | "urgency" | "follow_up" | "tone_mismatch";

export type CallCase =
  | "hesitant_close" | "cold_inbound" | "existing_renewal" | "info_gatherer" | "abusive_call";

export interface Citation { label: string; url?: string | null }
export interface WindowFlag { icon: string; label: string; rationale: string }
export interface PauseFlag  { icon: string; label: string; rationale: string }

export interface ResearcherPayload {
  findings: string[];
  citations: Citation[];
  window_flags: WindowFlag[];
  pause_flags: PauseFlag[];
}

export interface SimilarWin {
  company: string;
  deal_size_usd: number;
  similarity: number;
  days_to_close: number;
  sequence_played: string[];
  cluster_tags: string[];
}

export interface PatternMatcherPayload {
  similar_wins: SimilarWin[];
  personality_cluster: string;
  cohort_size: number;
  cohort_match: string;
  recommended_plays: string[];
}

export interface ScoreDimension { dimension: string; score: number; evidence: string }
export interface Signal { type: SignalType; text: string; evidence: string; turn_idx?: number | null }
export interface ActionItem { title: string; when: string; owner: string }

export interface SynthesizerPayload {
  closeness_breakdown: ScoreDimension[];
  signals: Signal[];
  drafted_email: string;
  action_items: ActionItem[];
  follow_up_questions: string[];
  needs_runtime_tool?: string | null;
}

export interface GeneratedTool {
  tool_name: string;
  code: string;
  output_json: string;
  elapsed_ms: number;
}

export interface CodexToolBuilderPayload {
  requested_by: AgentName;
  purpose: string;
  tool: GeneratedTool;
}

export type Phase = "thinking" | "tool_call" | "result" | "error";

interface BaseEvent {
  agent: AgentName;
  sponsor_used: Sponsor;
  timestamp: string;
  score_delta: number;
  phase: Phase;
}

export interface ThinkingEvent extends BaseEvent { phase: "thinking"; note: string }
export interface ToolCallEvent extends BaseEvent { phase: "tool_call"; tool: string; args_summary: string }
export interface ResultEvent  extends BaseEvent {
  phase: "result";
  payload: ResearcherPayload | PatternMatcherPayload | SynthesizerPayload | CodexToolBuilderPayload | Record<string, unknown>;
  evidence?: string | null;
}
export interface ErrorEvent extends BaseEvent { phase: "error"; message: string }

export type ClawEvent = ThinkingEvent | ToolCallEvent | ResultEvent | ErrorEvent;

export interface InboxLead {
  id: string;
  case: CallCase;
  company: string;
  headline: string;
  recommended_treatment: string;
}

export interface TranscriptTurn { speaker: "rep" | "customer"; text: string; ts: string }
export interface TranscriptAnnotation { turn_idx: number; type: SignalType; note: string }
export interface Transcript {
  customer_id: string;
  duration_min: number;
  rep_name: string;
  turns: TranscriptTurn[];
  annotations: TranscriptAnnotation[];
}

// Sponsor styling helpers
export const SPONSOR_OF: Record<AgentName, Sponsor> = {
  researcher: "tavily",
  pattern_matcher: "qdrant",
  synthesizer: "codex",
  codex_tool_builder: "codex",
};

export const AGENT_LABEL: Record<AgentName, string> = {
  researcher: "Researcher",
  pattern_matcher: "Pattern Matcher",
  synthesizer: "Synthesizer",
  codex_tool_builder: "Codex Tool-Builder",
};

export const SPONSOR_LABEL: Record<Sponsor, string> = {
  tavily: "Tavily",
  qdrant: "Qdrant",
  vultr: "Vultr",
  codex: "OpenAI Codex",
};

export const SPONSOR_PULSE_CLASS: Record<Sponsor, string> = {
  tavily: "fs-pulse-tavily",
  qdrant: "fs-pulse-qdrant",
  vultr: "fs-pulse-vultr",
  codex: "fs-pulse-codex",
};

export const SPONSOR_TEXT_CLASS: Record<Sponsor, string> = {
  tavily: "text-[var(--tavily)]",
  qdrant: "text-[var(--qdrant)]",
  vultr: "text-[var(--vultr)]",
  codex: "text-[var(--codex)]",
};

export const CASE_LABEL: Record<CallCase, string> = {
  hesitant_close: "Hesitant — close range",
  cold_inbound: "Cold inbound",
  existing_renewal: "Existing customer · renewal",
  info_gatherer: "Info-gatherer",
  abusive_call: "Abusive · escalation",
};
