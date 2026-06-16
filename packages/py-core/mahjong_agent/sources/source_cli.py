from __future__ import annotations

import argparse
import json

from mahjong_agent.agent.realtime_agent import RealtimeAgent
from mahjong_agent.engines.mock_engine import MockDecisionEngine
from mahjong_agent.services.source_runner import run_source_to_dicts
from mahjong_agent.sources.replay_source import ReplayEventSource


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run an event source through MahjongSession."
    )
    parser.add_argument("path", help="Path to an mjai JSONL replay file.")
    parser.add_argument("--actor", type=int, default=0)
    parser.add_argument("--engine", choices=("mock", "none"), default="mock")
    args = parser.parse_args(argv)

    engine = MockDecisionEngine() if args.engine == "mock" else None
    source = ReplayEventSource(args.path)
    records = run_source_to_dicts(
        source,
        actor=args.actor,
        agent=RealtimeAgent(engine=engine),
    )
    print(json.dumps(records, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
