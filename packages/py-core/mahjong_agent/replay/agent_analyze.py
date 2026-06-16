from __future__ import annotations

import argparse
import json
from collections.abc import Iterable

from mahjong_agent.agent.realtime_agent import RealtimeAgent
from mahjong_agent.engines.config import build_decision_engine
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
        choices=("mock", "none", "mjai-process", "mortal"),
        default="mock",
        help="Decision engine to coordinate with the agent.",
    )
    parser.add_argument(
        "--engine-command",
        default=None,
        help="Local subprocess command for mjai-process or mortal engines.",
    )
    parser.add_argument(
        "--engine-timeout",
        type=float,
        default=5.0,
        help="Subprocess timeout in seconds for external engines.",
    )
    parser.add_argument(
        "--engine-lifecycle",
        choices=("one-shot", "persistent"),
        default="one-shot",
        help="Subprocess lifecycle for mjai-process or mortal engines.",
    )
    parser.add_argument(
        "--no-validate",
        action="store_true",
        help="Skip validation after each event.",
    )
    args = parser.parse_args(argv)

    events = load_mjai_jsonl(args.path)
    engine_config = {
        "kind": args.engine,
        "command": args.engine_command,
        "timeout_seconds": args.engine_timeout,
        "lifecycle": args.engine_lifecycle,
        "actor": args.actor,
    }
    agent = RealtimeAgent(
        engine=build_decision_engine(engine_config, allow_external=True)
    )
    records = analyze_replay_with_agent(
        events,
        agent,
        actor=args.actor,
        validate=not args.no_validate,
    )
    print(json.dumps(records, ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
