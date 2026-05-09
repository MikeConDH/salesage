"use client";

import { cn } from "@/lib/cn";
import type { Transcript, SignalType } from "@/lib/types";
import { SponsorIcon } from "@/components/SponsorIcon";

const SIGNAL_GLYPH: Record<SignalType, { emoji: string; class: string }> = {
  buying:        { emoji: "✅", class: "text-[var(--good)]" },
  risk:          { emoji: "⚠️", class: "text-[var(--warn)]" },
  hidden:        { emoji: "🫥", class: "text-[var(--muted-foreground)]" },
  political:     { emoji: "♟️", class: "text-[var(--vultr)]" },
  urgency:       { emoji: "⏰", class: "text-[var(--qdrant)]" },
  follow_up:     { emoji: "📨", class: "text-[var(--tavily)]" },
  tone_mismatch: { emoji: "🎭", class: "text-[var(--warn)]" },
};

export function TranscriptViewer({ transcript }: { transcript: Transcript }) {
  const annotationByTurn = new Map(transcript.annotations.map((a) => [a.turn_idx, a]));

  return (
    <div className="rounded-2xl border border-white/5 bg-[var(--surface)] p-4">
      <header className="mb-3 flex items-baseline gap-3">
        <h2 className="text-sm font-semibold tracking-tight">Call transcript</h2>
        <span className="inline-flex items-center gap-1.5 text-[10px] uppercase tracking-widest text-[var(--muted-foreground)]">
          Whisper · <SponsorIcon sponsor="vultr" size={12} /> Vultr edge · {transcript.duration_min} min · {transcript.turns.length} turns
        </span>
      </header>
      <div className="max-h-[28rem] space-y-2 overflow-auto pr-2">
        {transcript.turns.map((turn, i) => {
          const ann = annotationByTurn.get(i);
          const isRep = turn.speaker === "rep";
          return (
            <div key={i} className={cn("flex gap-3 text-sm", isRep && "opacity-70")}>
              <span className="w-12 shrink-0 font-mono text-[11px] text-[var(--muted-foreground)]">{turn.ts}</span>
              <span className={cn("w-16 shrink-0 text-[11px] uppercase tracking-widest", isRep ? "text-[var(--muted-foreground)]" : "text-[var(--foreground)]")}>
                {turn.speaker}
              </span>
              <span className="flex-1 leading-snug">{turn.text}</span>
              {ann && (
                <span
                  title={ann.note}
                  className={cn("shrink-0 text-base leading-none", SIGNAL_GLYPH[ann.type].class)}
                >
                  {SIGNAL_GLYPH[ann.type].emoji}
                </span>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
