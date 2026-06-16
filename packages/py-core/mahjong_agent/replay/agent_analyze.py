from __future__ import annotations

import argparse
import json
from collections.abc import Iterable

from mahjong_agent.agent.realtime_agent import RealtimeAgent
from mahjong_agent.engines.base import DecisionEngine
from mahjong_agent.engines.mock_engine import MockDecisionEngine
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.replay.runner import load_mjai_jsonl
from mahjong_agent.services.session_service import (
    run_session_events,
    session_step_result_to_dict,
)


def analyze_replay_with_agent(
    events: Iterable[MjaiEvent],
    agent: RealtimeAgent,
    *,
    actor: int = 0,
    validate: bool = True,
) -> list[dict]:
    return [
        session_step_result_to_dict(result)
        for result in run_session_events(
            events,
            actor=actor,
            agent=agent,
            validate=validate,
        )
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Analyze an mjai JSONL replay with the realtime agent."
    )
    parser.add_argument("path", help="Path to an mjai JSONL replay file.")
    parser.add_argument("--actor", type=int, default=0, help="Seat index to analyze.")
    parser.add_argument(
        "--engine",
        choices=("mock", "none"),
        default="mock",
        help="Decision engine to coordinate with the agent.",
    )
    parser.add_argument(
        "--no-validate",
        action="store_true",
        help="Skip validation after each event.",
    )
    args = parser.parse_args(argv)

    events = load_mjai_jsonl(args.path)
    agent = RealtimeAgent(engine=_engine_from_name(args.engine))
    records = analyze_replay_with_agent(
        events,
        agent,
        actor=args.actor,
        validate=not args.no_validate,
    )
    print(json.dumps(records, ensure_ascii=False, indent=2))
    return 0


def _engine_from_name(name: str) -> DecisionEngine | None:
    if name == "mock":
        return MockDecisionEngine()
    if name == "none":
        return None
    raise ValueError(f"Unsupported engine: {name}")


if __name__ == "__main__":
    raise SystemExit(main())
