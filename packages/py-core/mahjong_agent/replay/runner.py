from __future__ import annotations

import json
import sys
from collections.abc import Iterable
from pathlib import Path

from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.state.table_state import TableState
from mahjong_agent.state.validator import ValidationIssue, validate_table_state


class ReplayValidationError(RuntimeError):
    def __init__(
        self, event_index: int, event_type: str, issues: list[ValidationIssue]
    ) -> None:
        self.event_index = event_index
        self.event_type = event_type
        self.issues = issues
        details = "; ".join(
            f"{issue.code}: {issue.message}" for issue in issues if issue.severity == "error"
        )
        super().__init__(
            f"Validation failed after event {event_index} ({event_type}): {details}"
        )


def load_mjai_jsonl(path: str | Path) -> list[MjaiEvent]:
    events = []
    with Path(path).open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                raw = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_number}: {exc}") from exc
            if not isinstance(raw, dict):
                raise ValueError(f"Expected JSON object on line {line_number}.")
            events.append(MjaiEvent.from_dict(raw))
    return events


def replay_events(
    events: Iterable[MjaiEvent], *, validate: bool = True
) -> TableState:
    table = TableState()
    for event_index, event in enumerate(events):
        table.update(event)
        if validate:
            issues = validate_table_state(table)
            errors = [issue for issue in issues if issue.severity == "error"]
            if errors:
                raise ReplayValidationError(event_index, event.type, issues)
    return table


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("Usage: python -m mahjong_agent.replay.runner <path-to-jsonl>")
        return 2

    path = args[0]
    events = load_mjai_jsonl(path)
    table = replay_events(events)
    print(
        f"Replayed {len(events)} events. "
        f"Last event: {table.last_event.type if table.last_event else 'none'}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
