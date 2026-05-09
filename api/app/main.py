"""FastAPI entrypoint. SSE endpoint streams claw events to the browser."""

from __future__ import annotations

import json
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sse_starlette.sse import EventSourceResponse

# Load .env from repo root (one level up from api/) before any agent imports run.
load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")

from app.orchestrator import run_claw  # noqa: E402
from app.schemas import InboxLead, Transcript  # noqa: E402


DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"

app = FastAPI(title="Salesage", version="0.0.1")
_default_origins = "http://localhost:3000"
_cors_origins = [o.strip() for o in os.environ.get("CORS_ORIGINS", _default_origins).split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "fieldsage-api"}


@app.get("/api/inbox")
async def get_inbox() -> list[InboxLead]:
    path = DATA_DIR / "inbox.json"
    if not path.exists():
        return _fallback_inbox()
    raw = json.loads(path.read_text())
    return [InboxLead(**item) for item in raw]


@app.get("/api/customers/{customer_id}/transcript")
async def get_transcript(customer_id: str) -> Transcript:
    path = DATA_DIR / "transcripts" / f"{customer_id}.json"
    if not path.exists():
        return _fallback_transcript(customer_id)
    return Transcript(**json.loads(path.read_text()))


@app.post("/api/customers/{customer_id}/run-post-meeting")
async def run_post_meeting(customer_id: str) -> EventSourceResponse:
    async def event_stream():
        async for event in run_claw(customer_id):
            yield {
                "event": event.phase,
                "data": event.model_dump_json(),
            }
        yield {"event": "done", "data": "{}"}

    return EventSourceResponse(event_stream())


# ── Fallback fixtures (used until Mike drops real data) ────────────────────

def _fallback_inbox() -> list[InboxLead]:
    """Returned when data/inbox.json is missing — keeps FE dev unblocked."""
    return [
        InboxLead(id="sarah-chen", case="hesitant_close", company="Apex Manufacturing",
                  headline="Discovery call complete, level 4 → push to 7",
                  recommended_treatment="DEEP — full claw run"),
        InboxLead(id="tom-brennan", case="cold_inbound", company="Cascadia Mill",
                  headline="First reply from cold outreach",
                  recommended_treatment="Send capability one-pager, schedule 15-min discovery"),
        InboxLead(id="linda-park", case="existing_renewal", company="Northwoods Equipment",
                  headline="Renewal in 47 days, expansion to second site possible",
                  recommended_treatment="Send expansion deck Tuesday, set renewal call"),
        InboxLead(id="ryan-kowalski", case="info_gatherer", company="Plainfield Tooling",
                  headline="4 touches, no commitment markers, no decision-maker",
                  recommended_treatment="Send public collateral, deprioritize, no rep time"),
        InboxLead(id="anonymous-yelling", case="abusive_call", company="(redacted)",
                  headline="Hostile tone, escalation triggered",
                  recommended_treatment="De-escalation acknowledgment, log, Sales Sage decides"),
    ]


def _fallback_transcript(customer_id: str) -> Transcript:
    return Transcript(
        customer_id=customer_id,
        duration_min=30,
        rep_name="Mike",
        turns=[
            {"speaker": "rep", "text": "(transcript not yet loaded — drop data/transcripts/sarah-chen.json)", "ts": "00:00"},
        ],
    )
