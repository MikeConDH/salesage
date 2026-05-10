<div align="center">

![Salesage hero](docs/hero.png)

# Salesage

**The leverage layer for the modern sales agent.**

Adaptive Sales Claw — built for the AGI House SF *Autonomous GTM* Hackathon, May 9, 2026.

</div>

---

## What it is

Salesage is an AI sage that processes a sales call. It scores the conversation, surfaces signals, drafts a follow-up email in the rep's voice, and generates the runtime tool the next stakeholder needs — all in about 6 seconds.

Today's demo is the **POST** phase (after-call retro). The architecture extends to **PREP** (pre-call brief) and **PROC** (in-call coaching) — same claw, different inputs.

```
PREP  ›  PROC  ›  POST   ← demo lives here
```

## The claw — 4 agents, real APIs

| Agent | Sponsor | What it does |
|---|---|---|
| **Researcher** | Tavily | Live news + market signals → window flags & pause flags |
| **Pattern Matcher** | Qdrant Cloud | Embeds deal-state, queries past-wins memory, returns cohort + recommended plays |
| **Synthesizer** | OpenAI gpt-4o | Reads transcript + persona + customer history + voice corpus → MEDDIC score, signals, drafted email |
| **Codex Tool-Builder** | OpenAI Codex | Generates a runtime Python tool on demand (e.g., `model_payback_period()`) when the call needs a number the shelf doesn't have |

Three fan out in parallel. The fourth fires sequentially when the Synthesizer flags a quantitative gap.

## Live screenshot

![Salesage in action](docs/screenshot-claw.png)

Closeness meter ticks live as each agent's result lands. Every score cites a specific transcript turn. The drafted email references the rep's prior call with this customer.

## Stack

- **Vultr** — Cloud Compute, one box, three services (FastAPI :8000, Next.js :3000, nginx :80)
- **Tavily** — Researcher grounding (live news, citations)
- **Qdrant Cloud** — Past-wins vector memory (cosine, 1536-dim, `text-embedding-3-small`)
- **OpenAI** — Synthesizer (gpt-4o, JSON mode), embeddings, runtime tool generation
- **FastAPI + sse-starlette** — Agent orchestration + SSE event stream
- **Next.js 16 (Turbopack)** — Live UI panel, streaming meter

## Two lines that prove it isn't a wrapper

> **"4 of 6 wins in this cohort played the same sequence."** — that's memory, not hallucination.

> **"That tool didn't exist when this call started."** — Codex generates the Python on demand.

## Quick start (local dev)

```bash
# clone, then:
cp .env.example .env   # fill in TAVILY_API_KEY, OPENAI_API_KEY, QDRANT_URL, QDRANT_API_KEY

# Backend
cd api && uv sync
uv run python scripts/seed_qdrant.py        # one-time: embeds past_wins into Qdrant
uv run uvicorn app.main:app --reload --port 8000

# Frontend (separate terminal)
cd ../web && npm install && npm run dev
```

Open http://localhost:3000 → click into Steelcrest Hamtramck → hit the green button.

## One-shot Vultr deploy

```bash
# from your laptop, with PROJECT_DIR rsynced to root@<ip>:/root/salesage
ssh root@<ip>
cd /root/salesage
export PUBLIC_IP=<your-vultr-ip>
bash deploy/server-setup.sh   # API + web + systemd
bash deploy/nginx-setup.sh    # nginx :80 fronts both
```

## Repo layout

```
api/                 FastAPI service + 4 agents + tools (Tavily, Qdrant, OpenAI)
  app/agents/        researcher · pattern_matcher · synthesizer · codex_tool_builder
  app/tools/         tavily_search · qdrant_search · openai_chat
  scripts/           seed_qdrant.py — embeds & upserts past_wins
web/                 Next.js 16 frontend (Turbopack)
  app/customer/[id]/post-meeting/   the live claw page
  lib/sse.ts         POST + ReadableStream SSE client
data/
  inbox.json         5 leads (1 hero, 4 triage cases)
  transcripts/       30-turn hero transcript with annotation icons
  customers/         persona files
  past_wins.jsonl    10 records seeded into Qdrant
  voice_corpus/      14 emails for tone-matching the drafted reply
  customer_history/  prior touches → callback evidence
  _cache/            on-disk cache for cache-only / dry-run mode
deploy/              server-setup.sh · nginx-setup.sh
docs/                README assets
```

## Built by

**Mike Chrabaszcz** — AGI House SF Autonomous GTM Hackathon, May 9, 2026.

---

<div align="center">
<sub>Tavily · Qdrant · OpenAI · Vultr — all live, all in 6 seconds.</sub>
</div>
