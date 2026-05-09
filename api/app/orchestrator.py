"""Claw orchestrator — fans out 3 parallel agents, then runs Codex tool-builder
if Synthesizer requests one. Yields events in real time as they arrive.

The simplicity is the point: no LangGraph, no CrewAI. asyncio.gather +
queue-merging is enough for 3 agents.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any

from app.agents.base import Agent
from app.agents.codex_tool_builder import CodexToolBuilder
from app.agents.pattern_matcher import PatternMatcher
from app.agents.researcher import Researcher
from app.agents.synthesizer import Synthesizer
from app.schemas import AgentName, ClawEvent, ResultEvent


async def _drain_into_queue(agent: Agent, queue: asyncio.Queue[ClawEvent | None]) -> None:
    """Drain an agent's events into a shared queue, then sentinel."""
    async for event in agent.run():
        await queue.put(event)
    await queue.put(None)


async def run_claw(customer_id: str, ctx: dict[str, Any] | None = None) -> AsyncIterator[ClawEvent]:
    """Run the post-meeting claw and yield events as they arrive.

    1. Fan out Researcher, Pattern Matcher, Synthesizer in parallel (asyncio.gather).
    2. As Synthesizer's ResultEvent passes through, check `payload.needs_runtime_tool`.
    3. If set, run CodexToolBuilder afterward and stream its events.
    """
    ctx = ctx or {"customer_id": customer_id}

    agents: list[Agent] = [Researcher(ctx), PatternMatcher(ctx), Synthesizer(ctx)]
    queue: asyncio.Queue[ClawEvent | None] = asyncio.Queue()

    drainers = [asyncio.create_task(_drain_into_queue(a, queue)) for a in agents]

    finished = 0
    needs_runtime_tool: str | None = None
    while finished < len(agents):
        event = await queue.get()
        if event is None:
            finished += 1
            continue

        # Detect Synthesizer's request for a runtime tool by looking at result events
        if (
            isinstance(event, ResultEvent)
            and event.agent == AgentName.SYNTHESIZER
            and isinstance(event.payload, dict)
        ):
            needs_runtime_tool = event.payload.get("needs_runtime_tool")

        yield event

    await asyncio.gather(*drainers)

    if needs_runtime_tool:
        async for event in CodexToolBuilder({**ctx, "tool": needs_runtime_tool}).run():
            yield event
