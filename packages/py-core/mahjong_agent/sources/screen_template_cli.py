from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from mahjong_agent.sources.screen_recognizer import (
    ScreenRecognitionConfig,
    ScreenRecognitionError,
    list_windows,
    save_region_templates,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Capture tile templates from configured screen regions."
    )
    parser.add_argument("--config", help="Screen recognizer JSON config path.")
    parser.add_argument(
        "--labels",
        help="Comma-separated mjai labels for each configured hand region, e.g. 1m,2m,3m,E.",
    )
    parser.add_argument(
        "--region-indices",
        help=(
            "Optional comma-separated zero-based hand-region indices. Labels "
            "map to these exact slots instead of the first N regions."
        ),
    )
    parser.add_argument(
        "--out-dir",
        help="Template output directory. Defaults to config.template_dir.",
    )
    parser.add_argument(
        "--source-image",
        help=(
            "Optional existing screenshot. If omitted, captures the current "
            "screen automatically."
        ),
    )
    parser.add_argument(
        "--window-title",
        help="Capture only the first visible window whose title contains this text.",
    )
    parser.add_argument(
        "--window-hwnd",
        type=int,
        help="Capture a specific window handle from --list-windows.",
    )
    parser.add_argument(
        "--list-windows",
        action="store_true",
        help="List visible window titles and exit.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace existing template files.",
    )
    parser.add_argument(
        "--slot-variants",
        action="store_true",
        help=(
            "Save label__slotN.png variants so the same tile can have "
            "position/background-specific templates."
        ),
    )
    parser.add_argument(
        "--variant-tag",
        help=(
            "Optional provenance tag for a slot variant, producing names such "
            "as 6s__slot9-20260715.png without replacing an older variant."
        ),
    )
    args = parser.parse_args(argv)

    try:
        if args.list_windows:
            _print_json([window.to_dict() for window in list_windows()])
            return 0
        if not args.config:
            raise ScreenRecognitionError("--config is required unless --list-windows is set.")
        if not args.labels:
            raise ScreenRecognitionError("--labels is required unless --list-windows is set.")
        if args.variant_tag and not args.slot_variants:
            raise ScreenRecognitionError("--variant-tag requires --slot-variants.")
        if args.variant_tag and (
            not args.variant_tag.replace("-", "").isalnum()
        ):
            raise ScreenRecognitionError(
                "--variant-tag must contain only letters, digits, or hyphens."
            )
        config = ScreenRecognitionConfig.from_path(args.config)
        labels = [label.strip() for label in args.labels.split(",") if label.strip()]
        region_indices = _select_region_indices(
            args.region_indices,
            label_count=len(labels),
            region_count=len(config.hand_regions),
        )
        regions = [config.hand_regions[index] for index in region_indices]
        written = []
        if args.slot_variants:
            seen: set[str] = set()
            base_labels = []
            base_regions = []
            for label, region in zip(labels, regions):
                if label in seen:
                    continue
                seen.add(label)
                base_path = Path(args.out_dir or config.template_dir) / f"{label}.png"
                if not args.overwrite and base_path.exists():
                    continue
                base_labels.append(label)
                base_regions.append(region)
            if base_labels:
                written.extend(
                    save_region_templates(
                        labels=base_labels,
                        regions=base_regions,
                        output_dir=args.out_dir or config.template_dir,
                        source_image_path=args.source_image,
                        window_title=args.window_title,
                        window_hwnd=args.window_hwnd,
                        overwrite=args.overwrite,
                    )
                )
        written.extend(save_region_templates(
            labels=labels,
            regions=regions,
            output_dir=args.out_dir or config.template_dir,
            source_image_path=args.source_image,
            window_title=args.window_title,
            window_hwnd=args.window_hwnd,
            overwrite=args.overwrite,
            filename_suffixes=(
                [
                    (
                        f"slot{index}-{args.variant_tag}"
                        if args.variant_tag
                        else f"slot{index}"
                    )
                    for index in region_indices
                ]
                if args.slot_variants
                else None
            ),
        ))
        _print_json(
            {
                "template_count": len(written),
                "templates": [str(path) for path in written],
            }
        )
        return 0
    except (OSError, ScreenRecognitionError, ValueError) as exc:
        print(f"screen template error: {exc}", file=sys.stderr)
        return 2


def _select_region_indices(
    raw: str | None,
    *,
    label_count: int,
    region_count: int,
) -> list[int]:
    if label_count < 1:
        raise ScreenRecognitionError("At least one template label is required.")
    if raw is None:
        if label_count > region_count:
            raise ScreenRecognitionError(
                f"Label count ({label_count}) exceeds hand region count ({region_count})."
            )
        return list(range(label_count))
    try:
        indices = [int(value.strip()) for value in raw.split(",") if value.strip()]
    except ValueError as exc:
        raise ScreenRecognitionError(
            "--region-indices must contain comma-separated integers."
        ) from exc
    if len(indices) != label_count:
        raise ScreenRecognitionError(
            f"Region index count ({len(indices)}) must match label count ({label_count})."
        )
    if len(set(indices)) != len(indices):
        raise ScreenRecognitionError("--region-indices must not contain duplicates.")
    invalid = [index for index in indices if index not in range(region_count)]
    if invalid:
        raise ScreenRecognitionError(
            f"Region indices out of range 0..{region_count - 1}: {invalid}."
        )
    return indices


def _print_json(payload) -> None:
    sys.stdout.buffer.write(
        json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8") + b"\n"
    )
    sys.stdout.buffer.flush()


if __name__ == "__main__":
    raise SystemExit(main())
