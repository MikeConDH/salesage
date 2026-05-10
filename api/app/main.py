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


# ── Fallback fixtures (used when data files are missing) ───────────────────

def _fallback_inbox() -> list[InboxLead]:
    """Returned when data/inbox.json is missing. Mirrors the demo dataset."""
    return [
        InboxLead(id="steelcrest-hamtramck", case="hesitant_close", company="Steelcrest Driveline",
                  headline="RFQ for Q3 line modernization · 5 specific asks · June 30 vendor cutoff",
                  recommended_treatment="DEEP — full claw run"),
        InboxLead(id="berks-valley-usd", case="cold_inbound", company="Berks Valley School District",
                  headline="First-touch demo request · CF dashboard for Maintenance + Tech staff",
                  recommended_treatment="Send capability one-pager, schedule 15-min discovery, no rep time yet"),
        InboxLead(id="halmark-tractor", case="existing_renewal", company="Halmark Tractor Works",
                  headline="Champion promoted to VP Eng · FY27 budget planning · CF-EDGE-X1 interest",
                  recommended_treatment="Send expansion deck, schedule in-person catch-up, prep CF-EDGE-X1 numbers"),
        InboxLead(id="andatech-brasil", case="info_gatherer", company="AndaTech Soluções Industriais",
                  headline="Brazil partnership / white-label inquiry · public + private sector ask",
                  recommended_treatment="Send public collateral, route to international channel review, deprioritize rep time"),
        InboxLead(id="lock-steel-works", case="abusive_call", company="Lock Steel Works",
                  headline="PC-VLV failures on 2-shift line · $4k/hr downtime · threatening to leave",
                  recommended_treatment="De-escalation acknowledgment, route to Quality + human Sales Rep, log churn risk"),
    ]


def _fallback_transcript(customer_id: str) -> Transcript:
    return Transcript(
        customer_id=customer_id,
        duration_min=30,
        rep_name="rep",
        turns=[
            {"speaker": "rep", "text": f"(transcript not yet loaded — drop data/transcripts/{customer_id}.json)", "ts": "00:00"},
        ],
    )
