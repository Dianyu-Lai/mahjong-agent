from __future__ import annotations

import argparse
import json
from collections.abc import Iterable

from mahjong_agent.engines.base import DecisionEngine, engine_decision_to_dict
from mahjong_agent.engines.mock_engine import MockDecisionEngine
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.replay.runner import load_mjai_jsonl
from mahjong_agent.rules.analyzer import RuleAnalyzer, rule_analysis_to_dict
from mahjong_agent.state.table_state import TableState
from mahjong_agent.state.validator import validate_table_state


def analyze_replay_with_engine(
    events: Iterable[MjaiEvent],
    engine: DecisionEngine,
    *,
    actor: int = 0,
    validate: bool = True,
) -> list[dict]:
    table = TableState()
    rule_analyzer = RuleAnalyzer()
    records = []

    for event_index, event in enumerate(events):
        record = {
            "event_index": event_index,
            "event_type": event.type,
            "actor": actor,
        }

        try:
            table.update(event)
        except Exception as exc:  # pragma: no cover - defensive boundary
            record["analysis_error"] = f"state_update_failed: {exc}"
            records.append(record)
            continue

        if validate:
            issues = validate_table_state(table)
            errors = [issue for issue in issues if issue.severity == "error"]
            if errors:
                record["validation_errors"] = [
                    {
                        "code": issue.code,
                        "message": issue.message,
                        "severity": issue.severity,
                    }
                    for issue in errors
                ]
                record["analysis_error"] = "validation_failed"
                records.append(record)
                continue

        if not 0 <= actor < len(table.players):
            record["analysis_error"] = f"invalid_actor: {actor}"
            records.append(record)
            continue

        if not table.players[actor].hand:
            record["analysis_error"] = "hand_unavailable"
            records.append(record)
            continue

        try:
            rule_analysis = rule_analyzer.analyze_player(table, actor)
        except Exception as exc:  # pragma: no cover - defensive boundary
            record["rule_analysis_error"] = f"rule_analysis_failed: {exc}"
        else:
            record["rule_analysis"] = rule_analysis_to_dict(rule_analysis)

        try:
            engine_decision = engine.predict(table, actor)
        except Exception as exc:  # pragma: no cover - defensive boundary
            record["engine_error"] = f"engine_failed: {exc}"
        else:
            record["engine_decision"] = engine_decision_to_dict(engine_decision)

        records.append(record)

    return records


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Analyze an mjai JSONL replay with rules and a decision engine."
    )
    parser.add_argument("path", help="Path to an mjai JSONL replay file.")
    parser.add_argument("--actor", type=int, default=0, help="Seat index to analyze.")
    parser.add_argument(
        "--engine",
        choices=("mock",),
        default="mock",
        help="Decision engine to use.",
    )
    parser.add_argument(
        "--no-validate",
        action="store_true",
        help="Skip validation after each event.",
    )
    args = parser.parse_args(argv)

    engine = MockDecisionEngine()
    events = load_mjai_jsonl(args.path)
    records = analyze_replay_with_engine(
        events,
        engine,
        actor=args.actor,
        validate=not args.no_validate,
    )
    print(json.dumps(records, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
