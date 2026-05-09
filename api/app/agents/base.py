"""Agent base class. Each agent is an async generator that yields ClawEvents."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from typing import Any

from app.schemas import AgentName, Sponsor, ThinkingEvent, ToolCallEvent, ResultEvent


class Agent(ABC):
    name: AgentName
    sponsor: Sponsor

    def __init__(self, ctx: dict[str, Any]):
        self.ctx = ctx

    @abstractmethod
    async def run(self) -> AsyncIterator[ThinkingEvent | ToolCallEvent | ResultEvent]:
        """Yield events as the agent works. Must end with a ResultEvent."""
        # `yield` here is for mypy; actual implementations override.
        if False:
            yield  # type: ignore[unreachable]

    def thinking(self, note: str, score_delta: int = 0) -> ThinkingEvent:
        return ThinkingEvent(agent=self.name, sponsor_used=self.sponsor, note=note, score_delta=score_delta)

    def tool_call(self, tool: str, args_summary: str) -> ToolCallEvent:
        return ToolCallEvent(agent=self.name, sponsor_used=self.sponsor, tool=tool, args_summary=args_summary)

    def result(self, payload: dict[str, Any], score_delta: int = 0, evidence: str | None = None) -> ResultEvent:
        return ResultEvent(
            agent=self.name,
            sponsor_used=self.sponsor,
            payload=payload,
            score_delta=score_delta,
            evidence=evidence,
        )
