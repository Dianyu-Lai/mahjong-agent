from __future__ import annotations

import argparse
import json

from mahjong_agent.agent.realtime_agent import RealtimeAgent
from mahjong_agent.engines.config import build_decision_engine
from mahjong_agent.services.source_runner import run_source_to_dicts
from mahjong_agent.sources.replay_source import ReplayEventSource


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run an event source through MahjongSession."
    )
    parser.add_argument("path", help="Path to an mjai JSONL replay file.")
    parser.add_argument("--actor", type=int, default=0)
    parser.add_argument(
        "--engine",
        choices=("mock", "none", "mjai-process", "mortal"),
        default="mock",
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
    args = parser.parse_args(argv)

    engine = build_decision_engine(
        {
            "kind": args.engine,
            "command": args.engine_command,
            "timeout_seconds": args.engine_timeout,
            "lifecycle": args.engine_lifecycle,
            "actor": args.actor,
        },
        allow_external=True,
    )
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
