from __future__ import annotations

import argparse
import json

from mahjong_agent.sources.screen_river_recognition import (
    evaluate_river_slot_recognition,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate static discard-river slot recognition."
    )
    parser.add_argument("--truth-manifest", required=True)
    parser.add_argument("--evidence-report", required=True)
    parser.add_argument("--recognizer-config", required=True)
    args = parser.parse_args()

    report = evaluate_river_slot_recognition(
        args.truth_manifest,
        args.evidence_report,
        args.recognizer_config,
    )
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
