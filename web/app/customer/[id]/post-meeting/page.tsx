"use client";

import { Fragment, useEffect, useMemo, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import {
  Play,
  Mail,
  ArrowLeft,
  ShieldAlert,
  Send,
  Pause,
  FileText,
  CheckCircle2,
  Clock,
  Route,
} from "lucide-react";
import { AgentCard } from "@/components/AgentCard";
import { TranscriptViewer } from "@/components/TranscriptViewer";
import { ClosenessMeter } from "@/components/ClosenessMeter";
import { useClawStream } from "@/lib/sse";
import {
  CASE_LABEL,
  type AgentName,
  type CallCase,
  type Transcript,
  type SynthesizerPayload,
  type ClawEvent,
  type InboxLead,
} from "@/lib/types";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";
const BASELINE = 4;
const AGENTS: AgentName[] = ["researcher", "pattern_matcher", "synthesizer"];

function displayName(id: string): string {
  if (id === "anonymous-yelling") return "Anonymous caller";
  return id
    .split("-")
    .map((s) => s.charAt(0).toUpperCase() + s.slice(1))
    .join(" ");
}

const TRIAGE_RATIONALE: Record<CallCase, string> = {
  hesitant_close: "",
  cold_inbound:
    "Cold inbound, no qualifying signals yet. Marketing-grade follow-up; no rep cycles spent until they reply with intent markers.",
  existing_renewal:
    "Existing customer in renewal window. CSM owns the cadence; Salesage stages the expansion deck for the renewal call.",
  info_gatherer:
    "Pattern: 4 touches, zero commitment markers, no decision-maker contact. Public collateral + deprioritize. Re-evaluate if a DM gets added.",
  abusive_call:
    "Hostile tone detected on the call. De-escalation acknowledgment logged; routed to a human Sales Rep — no agent action.",
};

const TRIAGE_TONE: Record<CallCase, string> = {
  hesitant_close: "",
  cold_inbound: "border-[var(--tavily)]/30 bg-[var(--tavily)]/5",
  existing_renewal: "border-[var(--vultr)]/30 bg-[var(--vultr)]/5",
  info_gatherer: "border-white/10 bg-white/[0.02]",
  abusive_call: "border-[var(--warn)]/30 bg-[var(--warn)]/5",
};

const TRIAGE_ICON: Record<CallCase, React.ComponentType<{ className?: string }>> = {
  hesitant_close: Play,
  cold_inbound: Send,
  existing_renewal: FileText,
  info_gatherer: Pause,
  abusive_call: ShieldAlert,
};

type StagedItem = { label: string; value: string; status: "ready" | "scheduled" | "routed" };
type StagedBlock = { items: StagedItem[]; ctas: { label: string; primary?: boolean }[] };

const TRIAGE_STAGED: Record<CallCase, StagedBlock | null> = {
  hesitant_close: null,
  cold_inbound: {
    items: [
      { label: "Drafted reply", value: "Warm acknowledgment + capability one-pager link · ready to send", status: "ready" },
      { label: "Capability brief", value: "/collateral/cf-dashboard-k12-overview.pdf", status: "ready" },
      { label: "Discovery slot", value: "Wed 2:00 PM ET (15 min) · pre-filled invite ready", status: "scheduled" },
    ],
    ctas: [{ label: "Send reply", primary: true }, { label: "Edit slot" }],
  },
  existing_renewal: {
    items: [
      { label: "Customer history", value: "3 prior touches · last activity 14d ago · champion role-changed (procurement → VP Eng)", status: "ready" },
      { label: "Expansion deck", value: "/collateral/cf-edge-x1-stamping-press.pdf · refreshed for FY27", status: "ready" },
      { label: "Catch-up agenda", value: "Coffee · congrats on promotion · CF-EDGE-X1 scope · FY27 budget timing", status: "ready" },
      { label: "Proposed slot", value: "30 min in-person · Cedarbluff · Halmark Display Case visit", status: "scheduled" },
    ],
    ctas: [{ label: "Open deck", primary: true }, { label: "Send invite" }],
  },
  info_gatherer: {
    items: [
      { label: "Public collateral", value: "/collateral/lh-international-partnership-overview.pdf", status: "ready" },
      { label: "Routing", value: "Forwarded to Cordell Banks (International Channel) — white-label feasibility review", status: "routed" },
      { label: "Hold reason", value: "Partnership / white-label asks fall outside North-American rep cycles", status: "routed" },
    ],
    ctas: [{ label: "View routing log" }],
  },
  abusive_call: {
    items: [
      { label: "De-escalation acknowledgment", value: "Drafted · empathetic, no commitments, names Sales Rep contact within 24h · ready to send", status: "ready" },
      { label: "Churn risk", value: "8.7 / 10 · drivers: 2 blown PC-VLV seals on 2-shift line, $4k/hr loss claim, competitor named (Brassmore)", status: "ready" },
      { label: "Escalations", value: "Quality (PC-VLV batch lookup) · Sales Owner (Sam Lock account) · Customer Support (incident log)", status: "routed" },
    ],
    ctas: [{ label: "Send acknowledgment", primary: true }, { label: "View incident log" }],
  },
};

const STATUS_META: Record<StagedItem["status"], { icon: React.ComponentType<{ className?: string }>; tint: string; label: string }> = {
  ready: { icon: CheckCircle2, tint: "text-[var(--good)]", label: "ready" },
  scheduled: { icon: Clock, tint: "text-[var(--codex)]", label: "scheduled" },
  routed: { icon: Route, tint: "text-[var(--vultr)]", label: "routed" },
};

function LifecycleBreadcrumb({ active }: { active: "prep" | "proc" | "post" }) {
  const stages: { id: "prep" | "proc" | "post"; label: string; note: string }[] = [
    { id: "prep", label: "PREP", note: "research · pitch plan · simulation" },
    { id: "proc", label: "PROC", note: "in-call queue · live grade" },
    { id: "post", label: "POST", note: "retro · action plan · follow-up" },
  ];
  return (
    <div className="mb-4 flex items-center gap-2 text-[10px] uppercase tracking-widest">
      <span className="text-[var(--muted-foreground)]">Salesage</span>
      {stages.map((s, i) => (
        <Fragment key={s.id}>
          {i > 0 && <span className="text-white/15">›</span>}
          <span
            title={s.note}
            className={
              active === s.id
                ? "rounded-full border border-[var(--codex)] bg-[var(--codex)]/10 px-2 py-0.5 text-[var(--codex)]"
                : "rounded-full border border-white/10 px-2 py-0.5 text-[var(--muted-foreground)]"
            }
          >
            {s.label}
          </span>
        </Fragment>
      ))}
      <span className="text-[var(--muted-foreground)]">— you are here: {active.toUpperCase()}</span>
    </div>
  );
}

function StagedValueCard({ block }: { block: StagedBlock }) {
  return (
    <section className="mb-4 rounded-2xl border border-white/5 bg-[var(--surface)] p-5">
      <div className="mb-3 flex items-baseline gap-2">
        <p className="text-[10px] uppercase tracking-widest text-[var(--codex)]">Salesage staged for you</p>
        <span className="text-[10px] uppercase tracking-widest text-[var(--muted-foreground)]">
          ready to act on · no rep cycles spent
        </span>
      </div>
      <ul className="space-y-2.5">
        {block.items.map((item, i) => {
          const meta = STATUS_META[item.status];
          const StatusIcon = meta.icon;
          return (
            <li key={i} className="flex items-start gap-3 text-sm">
              <StatusIcon className={`mt-0.5 h-4 w-4 shrink-0 ${meta.tint}`} />
              <div className="min-w-0">
                <p className="text-[var(--foreground)]">
                  <span className="text-xs uppercase tracking-wider text-[var(--muted-foreground)]">{item.label}</span>
                  <span className="mx-2 text-white/20">·</span>
                  <span>{item.value}</span>
                </p>
              </div>
            </li>
          );
        })}
      </ul>
      <div className="mt-4 flex flex-wrap gap-2">
        {block.ctas.map((cta, i) => (
          <button
            key={i}
            className={
              cta.primary
                ? "rounded-full bg-[var(--codex)] px-4 py-1.5 text-xs font-medium text-black hover:bg-[var(--codex)]/90"
                : "rounded-full border border-white/10 px-4 py-1.5 text-xs text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
            }
          >
            {cta.label}
          </button>
        ))}
      </div>
    </section>
  );
}

export default function PostMeetingPage() {
  const params = useParams<{ id: string }>();
  const customerId = params.id;

  const [lead, setLead] = useState<InboxLead | null>(null);
  const [leadError, setLeadError] = useState<string | null>(null);

  useEffect(() => {
    fetch(`${API_BASE}/api/inbox`)
      .then((r) => {
        if (!r.ok) throw new Error(`inbox status ${r.status}`);
        return r.json();
      })
      .then((leads: InboxLead[]) => {
        const match = leads.find((l) => l.id === customerId);
        if (!match) setLeadError(`No lead with id "${customerId}" in inbox.`);
        else setLead(match);
      })
      .catch((e) => setLeadError(String(e)));
  }, [customerId]);

  if (leadError) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12 text-center">
        <p className="text-sm text-[var(--danger)]">{leadError}</p>
        <Link href="/" className="mt-4 inline-block text-xs text-[var(--muted-foreground)] hover:text-[var(--foreground)]">
          ← Back to inbox
        </Link>
      </div>
    );
  }

  if (!lead) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-6 text-sm text-[var(--muted-foreground)]">Loading lead…</div>
    );
  }

  if (lead.case === "hesitant_close") {
    return <FullClawFlow lead={lead} customerId={customerId} />;
  }
  return <TriagePanel lead={lead} customerId={customerId} />;
}

function PageHeader({ lead, customerId }: { lead: InboxLead; customerId: string }) {
  return (
    <header className="mb-6 flex flex-wrap items-baseline gap-x-4 gap-y-1">
      <Link
        href="/"
        className="inline-flex items-center gap-1 text-xs text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
      >
        <ArrowLeft className="h-3 w-3" /> Inbox
      </Link>
      <h1 className="text-2xl font-semibold tracking-tight">{lead.company}</h1>
      <span className="text-sm text-[var(--muted-foreground)]">
        {displayName(customerId)} · {CASE_LABEL[lead.case]}
      </span>
    </header>
  );
}

function FullClawFlow({ lead, customerId }: { lead: InboxLead; customerId: string }) {
  const [transcript, setTranscript] = useState<Transcript | null>(null);

  useEffect(() => {
    fetch(`${API_BASE}/api/customers/${customerId}/transcript`)
      .then((r) => r.json())
      .then(setTranscript)
      .catch(console.error);
  }, [customerId]);

  const { events, running, done, closeness, deltas, start, reset } = useClawStream(customerId, API_BASE);

  const eventsByAgent = useMemo(() => {
    const map: Record<AgentName, ClawEvent[]> = {
      researcher: [],
      pattern_matcher: [],
      synthesizer: [],
      codex_tool_builder: [],
    };
    for (const ev of events) map[ev.agent].push(ev);
    return map;
  }, [events]);

  const codexFired = eventsByAgent.codex_tool_builder.length > 0;
  const synthResult = eventsByAgent.synthesizer.find(
    (e): e is Extract<ClawEvent, { phase: "result" }> => e.phase === "result",
  );
  const draftedEmail = (synthResult?.payload as SynthesizerPayload | undefined)?.drafted_email;

  return (
    <div className="mx-auto max-w-7xl px-4 py-6">
      <LifecycleBreadcrumb active="post" />
      <div className="mb-6 flex flex-wrap items-baseline gap-x-4 gap-y-1">
        <Link
          href="/"
          className="inline-flex items-center gap-1 text-xs text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
        >
          <ArrowLeft className="h-3 w-3" /> Inbox
        </Link>
        <h1 className="text-2xl font-semibold tracking-tight">{lead.company}</h1>
        <span className="text-sm text-[var(--muted-foreground)]">
          {displayName(customerId)} · {CASE_LABEL[lead.case]} · post-meeting
        </span>
        <div className="ml-auto flex items-center gap-2">
          {!running && !done && (
            <button
              onClick={start}
              className="inline-flex items-center gap-2 rounded-full bg-[var(--codex)] px-4 py-2 text-sm font-medium text-black hover:bg-[var(--codex)]/90"
            >
              <Play className="h-4 w-4" /> Run Post-Meeting Claw
            </button>
          )}
          {(running || done) && (
            <button
              onClick={reset}
              className="inline-flex items-center gap-2 rounded-full border border-white/10 px-3 py-1.5 text-xs text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
            >
              Reset
            </button>
          )}
        </div>
      </div>

      <section className="mb-6">
        {transcript ? (
          <TranscriptViewer transcript={transcript} />
        ) : (
          <div className="rounded-2xl border border-dashed border-white/10 bg-[var(--surface)] p-8 text-center text-sm text-[var(--muted-foreground)]">
            Loading transcript…
          </div>
        )}
      </section>

      <section className="mb-6">
        <ClosenessMeter value={closeness} baseline={BASELINE} deltas={deltas} />
      </section>

      <section className="mb-6 grid grid-cols-1 gap-3 md:grid-cols-3">
        {AGENTS.map((a) => (
          <AgentCard key={a} agent={a} events={eventsByAgent[a]} />
        ))}
      </section>

      {codexFired && (
        <section className="mb-6">
          <div className="mb-2 flex items-baseline gap-2">
            <h2 className="text-sm font-semibold tracking-tight">Runtime tool</h2>
            <span className="text-[10px] uppercase tracking-widest text-[var(--muted-foreground)]">
              Spawned on demand by Synthesizer
            </span>
          </div>
          <AgentCard agent="codex_tool_builder" events={eventsByAgent.codex_tool_builder} />
        </section>
      )}

      {draftedEmail && (
        <section className="mb-6">
          <div className="mb-2 flex items-center gap-2">
            <Mail className="h-4 w-4 text-[var(--codex)]" />
            <h2 className="text-sm font-semibold tracking-tight">Drafted follow-up — ready to send</h2>
            <span className="text-[10px] uppercase tracking-widest text-[var(--muted-foreground)]">
              Tone-calibrated · evidence-cited
            </span>
            <button className="ml-auto rounded-full bg-[var(--foreground)] px-4 py-1.5 text-xs font-medium text-[var(--background)]">
              Send via HubSpot ✓
            </button>
          </div>
          <pre className="whitespace-pre-wrap rounded-2xl border border-white/5 bg-[var(--surface)] p-5 font-sans text-sm leading-relaxed">
            {draftedEmail}
          </pre>
        </section>
      )}
    </div>
  );
}

function TriagePanel({ lead, customerId }: { lead: InboxLead; customerId: string }) {
  const Icon = TRIAGE_ICON[lead.case];
  const staged = TRIAGE_STAGED[lead.case];
  return (
    <div className="mx-auto max-w-3xl px-4 py-6">
      <LifecycleBreadcrumb active="post" />
      <PageHeader lead={lead} customerId={customerId} />

      <section className="mb-4 rounded-2xl border border-white/5 bg-[var(--surface)] p-5">
        <p className="text-[10px] uppercase tracking-widest text-[var(--muted-foreground)]">Lead summary</p>
        <p className="mt-2 text-base text-[var(--foreground)]">{lead.headline}</p>
      </section>

      {staged && <StagedValueCard block={staged} />}

      <section className={`mb-4 rounded-2xl border p-5 ${TRIAGE_TONE[lead.case]}`}>
        <div className="flex items-center gap-2">
          <Icon className="h-4 w-4" />
          <p className="text-[10px] uppercase tracking-widest">Triage rationale</p>
          <span className="text-[10px] uppercase tracking-widest text-[var(--muted-foreground)]">
            why we held the full claw
          </span>
        </div>
        <p className="mt-3 text-base leading-relaxed text-[var(--foreground)]">{lead.recommended_treatment}</p>
        <p className="mt-3 text-xs italic text-[var(--muted-foreground)]">{TRIAGE_RATIONALE[lead.case]}</p>
      </section>

      <section className="rounded-2xl border border-dashed border-white/10 p-5 text-xs text-[var(--muted-foreground)]">
        <p>
          The full agent claw (Researcher · Pattern Matcher · Synthesizer + on-demand Codex tool-builder) only
          fires on <span className="text-[var(--codex)]">hesitant_close</span> leads where weak signals warrant
          the compute. Conserving Tavily / Qdrant / OpenAI quota across {`{`}leads × reps{`}`} is a feature, not a
          limitation.
        </p>
      </section>
    </div>
  );
}
