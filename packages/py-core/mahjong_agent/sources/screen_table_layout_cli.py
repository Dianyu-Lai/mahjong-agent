from __future__ import annotations

import argparse
import json

from mahjong_agent.sources.screen_table_layout import (
    extract_table_region_evidence,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Extract and orientation-normalize passive table-region evidence."
        )
    )
    parser.add_argument("--config", required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    report = extract_table_region_evidence(
        args.image,
        args.config,
        args.output_dir,
        overwrite=args.overwrite,
    )
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
