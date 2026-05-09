"use client";

import { motion, AnimatePresence } from "framer-motion";
import {
  AGENT_LABEL,
  SPONSOR_OF,
  SPONSOR_TEXT_CLASS,
  type AgentName,
} from "@/lib/types";
import { cn } from "@/lib/cn";

interface Props {
  value: number;        // current closeness 0..10
  baseline: number;     // baseline (4 for Sarah)
  deltas: { agent: AgentName; delta: number; key: string }[];
}

const LADDER = [
  "Cold",
  "First reply",
  "Discovery booked",
  "Discovery complete",
  "Pain qualified",
  "Champion identified",
  "Proposal delivered",
  "Pricing discussed",
  "Verbal commit + procurement",
  "Contract negotiation",
  "Signed",
];

export function ClosenessMeter({ value, baseline, deltas }: Props) {
  const clamped = Math.max(0, Math.min(10, value));
  const pct = (clamped / 10) * 100;

  return (
    <div className="rounded-2xl border border-white/5 bg-[var(--surface)] p-5">
      <header className="mb-4 flex items-baseline gap-3">
        <h2 className="text-sm font-semibold tracking-tight">Closeness to close</h2>
        <span className="text-[10px] uppercase tracking-widest text-[var(--muted-foreground)]">
          MEDDIC · 5 dims × 2 pts
        </span>
        <span className="ml-auto text-xs text-[var(--muted-foreground)]">
          baseline <span className="text-[var(--foreground)]">{baseline}</span> · now{" "}
        </span>
        <motion.span
          key={clamped}
          initial={{ scale: 0.8, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          transition={{ type: "spring", stiffness: 320, damping: 18 }}
          className="text-3xl font-semibold tabular-nums"
        >
          {clamped}
          <span className="text-base text-[var(--muted-foreground)]"> / 10</span>
        </motion.span>
      </header>

      <div className="relative mb-3 h-3 rounded-full bg-white/5">
        <motion.div
          className="absolute inset-y-0 left-0 rounded-full bg-gradient-to-r from-[var(--tavily)] via-[var(--vultr)] to-[var(--codex)]"
          initial={{ width: `${(baseline / 10) * 100}%` }}
          animate={{ width: `${pct}%` }}
          transition={{ type: "spring", stiffness: 80, damping: 18 }}
        />
        <div
          className="absolute -top-0.5 h-4 w-px bg-white/40"
          style={{ left: `${(baseline / 10) * 100}%` }}
          title={`Baseline ${baseline}: ${LADDER[baseline]}`}
        />
      </div>

      <div className="grid grid-cols-11 gap-1 text-[9px] uppercase tracking-widest text-[var(--muted-foreground)]">
        {LADDER.map((label, i) => (
          <div key={i} className={cn("text-center leading-tight", i === clamped && "font-semibold text-[var(--foreground)]")}>
            <div>{i}</div>
            <div className="hidden md:block">{label}</div>
          </div>
        ))}
      </div>

      {/* +1 floats */}
      <div className="mt-4 flex h-6 items-center gap-2 text-xs">
        <span className="text-[10px] uppercase tracking-widest text-[var(--muted-foreground)]">Contributions</span>
        <AnimatePresence>
          {deltas.map((d) => {
            const sponsor = SPONSOR_OF[d.agent];
            return (
              <motion.span
                key={d.key}
                initial={{ y: 18, opacity: 0, scale: 0.8 }}
                animate={{ y: 0, opacity: 1, scale: 1 }}
                exit={{ opacity: 0 }}
                transition={{ type: "spring", stiffness: 220, damping: 16 }}
                className={cn(
                  "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px]",
                  "border-white/10 bg-black/30",
                  SPONSOR_TEXT_CLASS[sponsor],
                )}
              >
                +{d.delta} {AGENT_LABEL[d.agent]}
              </motion.span>
            );
          })}
        </AnimatePresence>
      </div>
    </div>
  );
}
