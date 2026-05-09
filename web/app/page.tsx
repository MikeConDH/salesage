import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { CASE_LABEL, type InboxLead } from "@/lib/types";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

async function getInbox(): Promise<InboxLead[]> {
  try {
    const res = await fetch(`${API_BASE}/api/inbox`, { cache: "no-store" });
    if (!res.ok) throw new Error(`status ${res.status}`);
    return res.json();
  } catch (err) {
    console.error("inbox fetch failed", err);
    return [];
  }
}

const CASE_TINT: Record<string, string> = {
  hesitant_close: "border-[var(--codex)]/40 bg-[var(--codex)]/5",
  cold_inbound: "border-[var(--tavily)]/30 bg-[var(--tavily)]/5",
  existing_renewal: "border-[var(--vultr)]/30 bg-[var(--vultr)]/5",
  info_gatherer: "border-white/10 bg-white/[0.02]",
  abusive_call: "border-[var(--warn)]/30 bg-[var(--warn)]/5",
};

export default async function InboxPage() {
  const leads = await getInbox();

  return (
    <div className="mx-auto max-w-5xl px-4 py-8">
      <section className="mb-8 overflow-hidden rounded-3xl border border-white/5 bg-[var(--surface)]">
        <div className="grid grid-cols-1 md:grid-cols-[1fr_320px]">
          <div className="flex flex-col justify-center gap-3 p-8 md:p-10">
            <p className="text-[10px] font-semibold uppercase tracking-[0.3em] text-[var(--codex)]">
              SAGE · saviour of sales
            </p>
            <h2 className="text-3xl font-semibold leading-tight tracking-tight md:text-4xl">
              I don&apos;t chase deals.{" "}
              <span className="text-[var(--codex)]">I close them.</span>
            </h2>
            <p className="max-w-md text-sm text-[var(--muted-foreground)]">
              <span className="text-[var(--foreground)]">PREP · PROC · POST.</span>{" "}
              Salesage turns pipeline into performance — research the customer, run the call, write the
              follow-up. Five leads triaged below; one ready for the full claw.
            </p>
          </div>
          <div className="relative h-64 md:h-auto md:min-h-[420px]">
            <img
              src="/hero/sage.png"
              alt="SAGE — AI Sales Advisor"
              className="absolute inset-0 h-full w-full object-cover object-top"
            />
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-y-0 left-0 w-16 bg-gradient-to-r from-[var(--surface)] to-transparent md:block hidden"
            />
          </div>
        </div>
      </section>

      <header className="mb-6">
        <h1 className="text-2xl font-semibold tracking-tight">Inbox</h1>
        <p className="text-sm text-[var(--muted-foreground)]">
          Sales calls contain weak signals. Great sellers catch them. Average sellers miss them.{" "}
          <span className="text-[var(--foreground)]">Salesage makes them visible — and acts.</span>
        </p>
      </header>

      <ul className="space-y-2">
        {leads.map((lead) => {
          const isHero = lead.case === "hesitant_close";
          return (
            <li key={lead.id}>
              <Link
                href={`/customer/${lead.id}/post-meeting`}
                className={`group flex items-center gap-4 rounded-2xl border p-4 transition-colors ${CASE_TINT[lead.case] ?? "border-white/10"} hover:border-white/30`}
              >
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-baseline gap-2">
                    <h3 className="text-base font-medium tracking-tight">{lead.company}</h3>
                    <span className="text-[10px] uppercase tracking-widest text-[var(--muted-foreground)]">
                      {CASE_LABEL[lead.case]}
                    </span>
                    {isHero && (
                      <span className="rounded-full bg-[var(--codex)] px-2 py-0.5 text-[10px] font-semibold uppercase tracking-widest text-black">
                        Hero · run claw
                      </span>
                    )}
                  </div>
                  <p className="mt-1 text-sm text-[var(--foreground)]/85">{lead.headline}</p>
                  <p className="mt-1 text-xs italic text-[var(--muted-foreground)]">
                    Recommended: {lead.recommended_treatment}
                  </p>
                </div>
                <img
                  src={`/avatars/${lead.id}.svg`}
                  alt=""
                  width={56}
                  height={56}
                  className="h-14 w-14 shrink-0 rounded-full bg-[var(--surface)] ring-1 ring-white/10 transition-colors group-hover:ring-white/30"
                />
                <ArrowRight className="h-4 w-4 text-[var(--muted-foreground)] transition-colors group-hover:text-[var(--foreground)]" />
              </Link>
            </li>
          );
        })}
        {leads.length === 0 && (
          <li className="rounded-2xl border border-dashed border-white/10 p-8 text-center text-sm text-[var(--muted-foreground)]">
            API not reachable yet — start with{" "}
            <code className="rounded bg-black/40 px-1.5 py-0.5 font-mono text-xs">cd api && uv run uvicorn app.main:app --reload</code>
          </li>
        )}
      </ul>
    </div>
  );
}
