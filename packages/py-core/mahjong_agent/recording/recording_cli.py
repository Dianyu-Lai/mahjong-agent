from __future__ import annotations

import argparse
import json
from pathlib import Path

from mahjong_agent.recording.store import RecordingStore


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Inspect or export local mahjong-agent recording artifacts."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect = subparsers.add_parser("inspect", help="Print manifest JSON.")
    inspect.add_argument("path", help="Path to recordings/<recording_id>.")

    export_events = subparsers.add_parser(
        "export-events",
        help="Print events.jsonl.",
    )
    export_events.add_argument("path", help="Path to recordings/<recording_id>.")

    export_steps = subparsers.add_parser(
        "export-steps",
        help="Print steps.jsonl.",
    )
    export_steps.add_argument("path", help="Path to recordings/<recording_id>.")

    args = parser.parse_args(argv)
    recording_dir = Path(args.path)
    if args.command == "inspect":
        data = RecordingStore.read_json(recording_dir / "manifest.json")
        print(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2))
        return 0
    if args.command == "export-events":
        print(RecordingStore.read_text(recording_dir / "events.jsonl"), end="")
        return 0
    if args.command == "export-steps":
        print(RecordingStore.read_text(recording_dir / "steps.jsonl"), end="")
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
