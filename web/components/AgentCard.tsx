"use client";

import { motion, AnimatePresence } from "framer-motion";
import { Loader2, Wrench, CheckCircle2, AlertCircle, ExternalLink, Sparkles } from "lucide-react";
import {
  AGENT_LABEL,
  SPONSOR_OF,
  SPONSOR_LABEL,
  SPONSOR_PULSE_CLASS,
  SPONSOR_TEXT_CLASS,
  type AgentName,
  type ClawEvent,
  type ResearcherPayload,
  type PatternMatcherPayload,
  type SynthesizerPayload,
  type CodexToolBuilderPayload,
} from "@/lib/types";
import { cn } from "@/lib/cn";
import { SponsorIcon } from "@/components/SponsorIcon";

interface Props {
  agent: AgentName;
  events: ClawEvent[];
}

type Status = "idle" | "thinking" | "tool_call" | "result" | "error";

function statusOf(events: ClawEvent[]): Status {
  if (!events.length) return "idle";
  const last = events[events.length - 1];
  return last.phase as Status;
}

function StatusBadge({ status }: { status: Status }) {
  switch (status) {
    case "idle":
      return <span className="text-[10px] uppercase tracking-widest text-[var(--muted-foreground)]">idle</span>;
    case "thinking":
      return (
        <span className="inline-flex items-center gap-1.5 text-[10px] uppercase tracking-widest text-[var(--foreground)]">
          <Loader2 className="h-3 w-3 animate-spin" /> thinking
        </span>
      );
    case "tool_call":
      return (
        <span className="inline-flex items-center gap-1.5 text-[10px] uppercase tracking-widest text-[var(--foreground)]">
          <Wrench className="h-3 w-3" /> tool call
        </span>
      );
    case "result":
      return (
        <span className="inline-flex items-center gap-1.5 text-[10px] uppercase tracking-widest text-[var(--good)]">
          <CheckCircle2 className="h-3 w-3" /> done
        </span>
      );
    case "error":
      return (
        <span className="inline-flex items-center gap-1.5 text-[10px] uppercase tracking-widest text-[var(--danger)]">
          <AlertCircle className="h-3 w-3" /> error
        </span>
      );
  }
}

export function AgentCard({ agent, events }: Props) {
  const sponsor = SPONSOR_OF[agent];
  const status = statusOf(events);
  const result = events.find((e): e is Extract<ClawEvent, { phase: "result" }> => e.phase === "result");
  const lastNote = events
    .filter((e): e is Extract<ClawEvent, { phase: "thinking" }> => e.phase === "thinking")
    .at(-1)?.note;
  const lastTool = events
    .filter((e): e is Extract<ClawEvent, { phase: "tool_call" }> => e.phase === "tool_call")
    .at(-1);

  const isPulsing = status === "thinking" || status === "tool_call";

  return (
    <motion.article
      layout
      className={cn(
        "rounded-2xl border border-white/5 bg-[var(--surface)] p-4 transition-colors",
        isPulsing && SPONSOR_PULSE_CLASS[sponsor],
      )}
    >
      <header className="mb-3 flex items-baseline gap-2">
        <h3 className="text-sm font-semibold tracking-tight">{AGENT_LABEL[agent]}</h3>
        <span className={cn("inline-flex items-center gap-1.5 text-[10px] uppercase tracking-widest", SPONSOR_TEXT_CLASS[sponsor])}>
          <SponsorIcon sponsor={sponsor} size={12} />
          {SPONSOR_LABEL[sponsor]}
        </span>
        <span className="ml-auto"><StatusBadge status={status} /></span>
      </header>

      {status === "idle" && (
        <p className="text-xs text-[var(--muted-foreground)]">Awaiting claw run</p>
      )}

      {(status === "thinking" || status === "tool_call") && (
        <div className="space-y-1 text-xs text-[var(--muted-foreground)]">
          {lastNote && <p>{lastNote}</p>}
          {lastTool && (
            <p className="font-mono text-[11px] text-[var(--foreground)]/80">
              <span className={SPONSOR_TEXT_CLASS[sponsor]}>{lastTool.tool}</span>({lastTool.args_summary})
            </p>
          )}
        </div>
      )}

      {result && (
        <AnimatePresence>
          <motion.div
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.25 }}
          >
            {agent === "researcher" && <ResearcherView p={result.payload as ResearcherPayload} />}
            {agent === "pattern_matcher" && <PatternMatcherView p={result.payload as PatternMatcherPayload} />}
            {agent === "synthesizer" && <SynthesizerView p={result.payload as SynthesizerPayload} />}
            {agent === "codex_tool_builder" && <CodexToolBuilderView p={result.payload as CodexToolBuilderPayload} />}
          </motion.div>
        </AnimatePresence>
      )}
    </motion.article>
  );
}

// ─── Per-agent result renderers ──────────────────────────────────────────

function ResearcherView({ p }: { p: ResearcherPayload }) {
  return (
    <div className="space-y-3">
      <ul className="space-y-1.5 text-sm">
        {p.findings.map((f, i) => (
          <li key={i} className="flex gap-2 leading-snug">
            <span className="mt-1 inline-block h-1.5 w-1.5 shrink-0 rounded-full bg-[var(--tavily)]" />
            <span>
              {f}{" "}
              {p.citations[i] && (
                <a
                  href={p.citations[i].url ?? "#"}
                  className="ml-1 inline-flex items-center gap-0.5 rounded bg-[var(--tavily)]/15 px-1 py-0.5 text-[10px] font-mono text-[var(--tavily)] hover:bg-[var(--tavily)]/30"
                  target="_blank"
                  rel="noreferrer"
                >
                  [{i + 1}] <ExternalLink className="h-2.5 w-2.5" />
                </a>
              )}
            </span>
          </li>
        ))}
      </ul>
      {p.window_flags.length > 0 && (
        <div className="space-y-1 border-t border-white/5 pt-2">
          {p.window_flags.map((f, i) => (
            <div key={i} className="text-xs">
              <span className="mr-1">{f.icon}</span>
              <span className="text-[var(--good)]">{f.label}</span>
              <span className="text-[var(--muted-foreground)]"> — {f.rationale}</span>
            </div>
          ))}
        </div>
      )}
      {p.pause_flags.length > 0 && (
        <div className="space-y-1 border-t border-white/5 pt-2">
          {p.pause_flags.map((f, i) => (
            <div key={i} className="text-xs">
              <span className="mr-1">{f.icon}</span>
              <span className="text-[var(--warn)]">{f.label}</span>
              <span className="text-[var(--muted-foreground)]"> — {f.rationale}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function PatternMatcherView({ p }: { p: PatternMatcherPayload }) {
  return (
    <div className="space-y-3 text-sm">
      <div className="rounded-lg border border-[var(--qdrant)]/30 bg-[var(--qdrant)]/5 p-2 text-xs leading-snug">
        <span className="font-semibold text-[var(--qdrant)]">{p.cohort_match}</span>
      </div>
      <div className="text-[10px] uppercase tracking-widest text-[var(--muted-foreground)]">
        Top {p.similar_wins.length} of {p.cohort_size} · {p.personality_cluster}
      </div>
      <ul className="space-y-1.5">
        {p.similar_wins.map((w) => (
          <li key={w.company} className="flex items-baseline gap-2 text-xs leading-snug">
            <span className="font-medium text-[var(--foreground)]">{w.company}</span>
            <span className="text-[var(--muted-foreground)]">${(w.deal_size_usd / 1000).toFixed(0)}k · {w.days_to_close}d</span>
            <span className="ml-auto font-mono text-[10px] text-[var(--qdrant)]">
              {(w.similarity * 100).toFixed(0)}%
            </span>
          </li>
        ))}
      </ul>
      <div className="space-y-1 border-t border-white/5 pt-2 text-xs">
        <div className="text-[10px] uppercase tracking-widest text-[var(--muted-foreground)]">Recommended plays</div>
        {p.recommended_plays.map((play, i) => (
          <div key={i} className="flex gap-2 leading-snug">
            <span className="text-[var(--qdrant)]">→</span>
            <span>{play}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function SynthesizerView({ p }: { p: SynthesizerPayload }) {
  return (
    <div className="space-y-3 text-sm">
      <div className="grid grid-cols-2 gap-1.5 text-xs">
        {p.closeness_breakdown.map((d) => (
          <div key={d.dimension} className="rounded border border-white/5 bg-black/20 p-1.5">
            <div className="flex items-center justify-between">
              <span className="text-[10px] uppercase tracking-widest text-[var(--muted-foreground)]">
                {d.dimension.replace(/_/g, " ")}
              </span>
              <span className="font-mono text-[11px] tabular-nums">{d.score}/2</span>
            </div>
            <div className="mt-0.5 line-clamp-2 text-[11px] text-[var(--foreground)]/75">{d.evidence}</div>
          </div>
        ))}
      </div>
      <div className="space-y-1 border-t border-white/5 pt-2">
        <div className="text-[10px] uppercase tracking-widest text-[var(--muted-foreground)]">Signals detected</div>
        <div className="flex flex-wrap gap-1">
          {p.signals.map((s, i) => (
            <span
              key={i}
              title={s.evidence}
              className="rounded-full border border-white/10 bg-black/30 px-2 py-0.5 text-[10px] uppercase tracking-widest"
            >
              {s.type.replace("_", " ")} · {s.text}
            </span>
          ))}
        </div>
      </div>
      {p.needs_runtime_tool && (
        <div className="flex items-center gap-2 rounded-lg border border-[var(--codex)]/30 bg-[var(--codex)]/10 p-2 text-xs">
          <Sparkles className="h-3.5 w-3.5 text-[var(--codex)]" />
          Spawning runtime tool: <span className="font-mono">{p.needs_runtime_tool}</span>
        </div>
      )}
    </div>
  );
}

function CodexToolBuilderView({ p }: { p: CodexToolBuilderPayload }) {
  return (
    <div className="space-y-3 text-xs">
      <div className="text-[var(--muted-foreground)]">
        <span className="text-[var(--foreground)]">Purpose:</span> {p.purpose}
      </div>
      <div>
        <div className="mb-1 flex items-baseline gap-2">
          <span className="text-[10px] uppercase tracking-widest text-[var(--muted-foreground)]">
            Generated · {p.tool.tool_name}
          </span>
          <span className="ml-auto font-mono text-[10px] text-[var(--codex)]">{p.tool.elapsed_ms}ms</span>
        </div>
        <pre className="overflow-x-auto rounded-lg border border-white/5 bg-black/40 p-2 font-mono text-[11px] leading-relaxed text-[var(--foreground)]/90">
          {p.tool.code}
        </pre>
      </div>
      <div>
        <div className="mb-1 text-[10px] uppercase tracking-widest text-[var(--muted-foreground)]">Sandboxed output</div>
        <pre className="overflow-x-auto rounded-lg border border-[var(--codex)]/30 bg-[var(--codex)]/5 p-2 font-mono text-[11px] leading-relaxed">
          {p.tool.output_json}
        </pre>
      </div>
    </div>
  );
}
