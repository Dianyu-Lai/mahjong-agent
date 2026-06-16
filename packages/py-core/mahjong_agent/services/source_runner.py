from __future__ import annotations

from mahjong_agent.agent.realtime_agent import RealtimeAgent
from mahjong_agent.services.session_service import (
    MahjongSession,
    SessionStepResult,
    session_step_result_to_dict,
)
from mahjong_agent.sources.base import EventSource
from mahjong_agent.view.session_view import session_step_result_to_view


def run_source(
    source: EventSource,
    *,
    actor: int = 0,
    agent: RealtimeAgent | None = None,
    validate: bool = True,
) -> list[SessionStepResult]:
    session = MahjongSession(actor=actor, agent=agent, validate=validate)
    return [session.apply_event(event) for event in source.events()]


def run_source_to_dicts(
    source: EventSource,
    *,
    actor: int = 0,
    agent: RealtimeAgent | None = None,
    validate: bool = True,
) -> list[dict]:
    session = MahjongSession(actor=actor, agent=agent, validate=validate)
    records = []
    for event in source.events():
        result = session.apply_event(event)
        records.append(
            {
                **session_step_result_to_dict(result),
                "view": session_step_result_to_view(result, table=session.table),
            }
        )
    return records
