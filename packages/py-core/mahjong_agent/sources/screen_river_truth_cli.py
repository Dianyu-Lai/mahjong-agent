from __future__ import annotations

import argparse
import json

from mahjong_agent.sources.screen_table_layout import (
    audit_river_truth_manifest,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Validate and audit manually transcribed discard-river truth."
        )
    )
    parser.add_argument("--manifest", required=True)
    args = parser.parse_args()

    audit = audit_river_truth_manifest(args.manifest)
    print(json.dumps(audit, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
