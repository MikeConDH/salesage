"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { ClawEvent } from "./types";

export interface ClawState {
  events: ClawEvent[];
  running: boolean;
  done: boolean;
  closeness: number;
  deltas: { agent: ClawEvent["agent"]; delta: number; key: string }[];
}

const INITIAL: ClawState = { events: [], running: false, done: false, closeness: 4, deltas: [] };

export function useClawStream(customerId: string, apiBase = "http://localhost:8000") {
  const [state, setState] = useState<ClawState>(INITIAL);
  const abortRef = useRef<AbortController | null>(null);

  const start = useCallback(() => {
    if (state.running) return;
    setState({ ...INITIAL, running: true });

    const ctrl = new AbortController();
    abortRef.current = ctrl;

    (async () => {
      try {
        const resp = await fetch(`${apiBase}/api/customers/${customerId}/run-post-meeting`, {
          method: "POST",
          signal: ctrl.signal,
        });
        if (!resp.body) throw new Error("no response body");

        const reader = resp.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");

          // Parse SSE: events separated by \n\n; lines begin with `event:` or `data:`.
          let idx;
          while ((idx = buffer.indexOf("\n\n")) >= 0) {
            const block = buffer.slice(0, idx);
            buffer = buffer.slice(idx + 2);
            const lines = block.split("\n");
            const eventLine = lines.find((l) => l.startsWith("event:"));
            const dataLine  = lines.find((l) => l.startsWith("data:"));
            if (!dataLine) continue;
            const payload = dataLine.replace(/^data:\s*/, "");
            if (eventLine?.includes("done")) {
              setState((s) => ({ ...s, running: false, done: true }));
              continue;
            }
            try {
              const ev = JSON.parse(payload) as ClawEvent;
              setState((s) => {
                const events = [...s.events, ev];
                const closeness = s.closeness + (ev.score_delta || 0);
                const deltas =
                  ev.score_delta && ev.score_delta !== 0
                    ? [...s.deltas, { agent: ev.agent, delta: ev.score_delta, key: `${ev.agent}-${events.length}` }]
                    : s.deltas;
                return { ...s, events, closeness, deltas };
              });
            } catch (err) {
              console.warn("SSE parse failed", err, payload);
            }
          }
        }
      } catch (err) {
        if (!ctrl.signal.aborted) console.error("claw stream error", err);
        setState((s) => ({ ...s, running: false }));
      }
    })();
  }, [apiBase, customerId, state.running]);

  const reset = useCallback(() => {
    abortRef.current?.abort();
    setState(INITIAL);
  }, []);

  useEffect(() => () => abortRef.current?.abort(), []);

  return { ...state, start, reset };
}
