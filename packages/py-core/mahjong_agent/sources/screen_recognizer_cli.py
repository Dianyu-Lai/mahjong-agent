from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from mahjong_agent.protocol.tiles import HONORS, SUITS, Tile
from mahjong_agent.sources.screen_hand_analysis import infer_fixed_melds
from mahjong_agent.sources.screen_observation_recording import (
    ObservationRecorder,
    verify_observation_recording,
)
from mahjong_agent.sources.screen_observation_pipeline import (
    ObservationKey,
    ObservationStabilizer,
    build_observation_payload as _build_payload,
    observation_key as _observation_key,
)
from mahjong_agent.sources.screen_table_observation import load_table_observation
from mahjong_agent.sources.screen_recognizer import (
    IMAGE_SUFFIXES,
    ScreenRecognitionConfig,
    ScreenRecognitionError,
    TemplateTileRecognizer,
    capture_screen_image,
    capture_window_image,
    list_windows,
    low_confidence_tiles,
    recognize_hand_from_image,
    recognized_tiles_to_hand,
)


CANONICAL_TEMPLATE_TILE_LABELS = tuple(
    label
    for suit in SUITS
    for label in (
        f"1{suit}",
        f"2{suit}",
        f"3{suit}",
        f"4{suit}",
        f"5{suit}",
        f"0{suit}",
        f"6{suit}",
        f"7{suit}",
        f"8{suit}",
        f"9{suit}",
    )
) + HONORS


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Recognize a fixed hand region from a screenshot using tile templates."
    )
    parser.add_argument("--image", help="Screenshot image path for one-shot recognition.")
    parser.add_argument(
        "--image-dir",
        help="Run one-process recognition-gate QA for every image in this directory.",
    )
    parser.add_argument(
        "--recursive",
        action="store_true",
        help="Include nested directories with --image-dir.",
    )
    parser.add_argument(
        "--require-all-gates",
        action="store_true",
        help="Return exit code 1 when any --image-dir case fails a gate.",
    )
    parser.add_argument(
        "--require-all-ready",
        action="store_true",
        help=(
            "Return exit code 1 when any --image-dir frame is not a usable "
            "concealed-hand observation, even if raw template gates pass."
        ),
    )
    parser.add_argument(
        "--capture-out",
        help=(
            "Capture the selected window/screen to this image path and exit; "
            "useful for region/template calibration."
        ),
    )
    parser.add_argument("--config", help="Screen recognizer JSON config path.")
    parser.add_argument(
        "--template-audit",
        action="store_true",
        help="Report present and missing canonical tile-face labels, then exit.",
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
        "--watch",
        action="store_true",
        help="Continuously capture the screen and recognize the configured hand regions.",
    )
    parser.add_argument(
        "--interval-seconds",
        type=float,
        default=0.5,
        help="Seconds between automatic screenshots in --watch mode.",
    )
    parser.add_argument(
        "--max-frames",
        type=int,
        help="Optional frame limit for --watch mode; useful for smoke tests.",
    )
    parser.add_argument(
        "--stable-frames",
        type=int,
        default=2,
        help=(
            "Consecutive identical reliable frames required before emitting "
            "a changed hand. Recognition-gate failures emit immediately."
        ),
    )
    parser.add_argument(
        "--emit-every-frame",
        action="store_true",
        help="Print/post every recognized frame instead of only changed hands.",
    )
    parser.add_argument(
        "--failure-capture-dir",
        help=(
            "With --watch, save each newly emitted recognition-gate failure "
            "frame here for later template calibration."
        ),
    )
    output_group = parser.add_mutually_exclusive_group()
    output_group.add_argument(
        "--compact",
        action="store_true",
        help="Print only hand, recognition gate, frame metadata, and analysis.",
    )
    output_group.add_argument(
        "--human",
        action="store_true",
        help="Print one concise human-readable status line per emitted observation.",
    )
    parser.add_argument(
        "--analyze-hand",
        action="store_true",
        help=(
            "Attach passive shanten/wait or ranked discard analysis to each "
            "high-confidence recognized hand."
        ),
    )
    parser.add_argument(
        "--fixed-melds",
        type=_parse_fixed_melds,
        default=None,
        metavar="auto|0|1|2|3|4",
        help=(
            "Completed melds excluded from the hand regions. Defaults to auto, "
            "which infers 0-4 from the stable concealed tile count."
        ),
    )
    parser.add_argument(
        "--top-discard-options",
        type=int,
        default=5,
        help="Maximum ranked discard options included with --analyze-hand.",
    )
    parser.add_argument(
        "--as-start-kyoku",
        action="store_true",
        help="Emit a start_kyoku event instead of only recognized tiles.",
    )
    parser.add_argument("--dora-marker", help="Optional dora marker to include in start_kyoku.")
    parser.add_argument(
        "--observed-context",
        help=(
            "Optional passive_table_observation_v1 JSON. Only explicitly "
            "covered fields can unlock point or defense analysis."
        ),
    )
    parser.add_argument(
        "--record-observations",
        help=(
            "Write emitted full payloads and frozen analysis context to a "
            "passive_observation_recording_v1 JSONL file."
        ),
    )
    parser.add_argument(
        "--overwrite-observation-recording",
        action="store_true",
        help="Explicitly replace an existing --record-observations file.",
    )
    parser.add_argument(
        "--replay-observations",
        help=(
            "Verify hashes and deterministically re-run analysis from an "
            "existing passive observation recording, then exit."
        ),
    )
    parser.add_argument(
        "--calibration-manifest",
        help=(
            "Run a versioned real-image calibration session from a "
            "screen_calibration_manifest_v1 JSON file."
        ),
    )
    parser.add_argument(
        "--calibration-report",
        help="Output screen_calibration_report_v1 JSON path.",
    )
    parser.add_argument(
        "--calibration-recording",
        help="Output passive observation JSONL used by the calibration report.",
    )
    parser.add_argument(
        "--verify-calibration-report",
        help=(
            "Verify report/evidence hashes, rerun image recognition, and replay "
            "the bound observation recording."
        ),
    )
    parser.add_argument(
        "--overwrite-calibration-output",
        action="store_true",
        help="Explicitly replace calibration report and recording outputs.",
    )
    parser.add_argument(
        "--post-live-url",
        help=(
            "Optional full live endpoint URL, e.g. "
            "http://127.0.0.1:8000/sessions/{id}/live/events."
        ),
    )
    args = parser.parse_args(argv)

    try:
        if args.verify_calibration_report:
            if args.calibration_manifest:
                raise ScreenRecognitionError(
                    "--verify-calibration-report cannot be combined with "
                    "--calibration-manifest."
                )
            from mahjong_agent.sources.screen_calibration import (
                verify_calibration_report,
            )

            _print_json(verify_calibration_report(args.verify_calibration_report))
            return 0
        if args.calibration_manifest:
            if not args.calibration_report or not args.calibration_recording:
                raise ScreenRecognitionError(
                    "--calibration-manifest requires --calibration-report and "
                    "--calibration-recording."
                )
            conflicting = any(
                (
                    args.config,
                    args.image,
                    args.image_dir,
                    args.capture_out,
                    args.window_title,
                    args.window_hwnd is not None,
                    args.watch,
                    args.template_audit,
                    args.record_observations,
                    args.replay_observations,
                )
            )
            if conflicting:
                raise ScreenRecognitionError(
                    "--calibration-manifest cannot be combined with ordinary "
                    "recognition, capture, recording, or replay inputs."
                )
            from mahjong_agent.sources.screen_calibration import (
                run_calibration_session,
            )

            result = run_calibration_session(
                args.calibration_manifest,
                report_path=args.calibration_report,
                recording_path=args.calibration_recording,
                overwrite=args.overwrite_calibration_output,
            )
            report = result["report"]
            verification = result["verification"]
            _print_json(
                {
                    "schema": report["schema"],
                    "session_id": report["session_id"],
                    "report_path": verification["path"],
                    "report_sha256": verification["report_sha256"],
                    "recording_path": report["recording"]["path"],
                    "summary": report["summary"],
                    "acceptance": report["acceptance"],
                    "verified": verification["verified"],
                }
            )
            return 0 if report["acceptance"]["passed"] else 1
        if args.calibration_report or args.calibration_recording:
            raise ScreenRecognitionError(
                "--calibration-report and --calibration-recording require "
                "--calibration-manifest."
            )
        if args.replay_observations:
            if args.record_observations:
                raise ScreenRecognitionError(
                    "--replay-observations cannot be combined with "
                    "--record-observations."
                )
            _print_json(
                verify_observation_recording(args.replay_observations)
            )
            return 0
        if args.list_windows:
            _print_json([window.to_dict() for window in list_windows()])
            return 0
        if args.capture_out:
            image = (
                capture_window_image(args.window_title, hwnd=args.window_hwnd)
                if args.window_title or args.window_hwnd is not None
                else capture_screen_image()
            )
            try:
                output_path = Path(args.capture_out)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                image.save(output_path)
                _print_json(
                    {
                        "capture": str(output_path.resolve()),
                        "width": image.size[0],
                        "height": image.size[1],
                    }
                )
            finally:
                _close_image(image)
            return 0
        if not args.config:
            raise ScreenRecognitionError(
                "--config is required unless --list-windows or --capture-out is set."
            )
        config = ScreenRecognitionConfig.from_path(args.config)
        observed_context = (
            load_table_observation(args.observed_context)
            if args.observed_context
            else None
        )
        if args.template_audit:
            if (
                args.image
                or args.image_dir
                or args.watch
                or args.window_title
                or args.window_hwnd is not None
            ):
                raise ScreenRecognitionError(
                    "--template-audit cannot be combined with image, watch, or window input."
                )
            recognizer = TemplateTileRecognizer.from_directory(config.template_dir)
            _print_json(_template_coverage_report(recognizer))
            return 0
        if args.image_dir:
            if args.image or args.watch or args.window_title or args.window_hwnd is not None:
                raise ScreenRecognitionError(
                    "--image-dir cannot be combined with --image, --watch, or window capture."
                )
            if args.human or args.compact or args.as_start_kyoku or args.post_live_url:
                raise ScreenRecognitionError(
                    "--image-dir emits its own JSON report and cannot use output/event flags."
                )
            return _qa_image_directory(
                Path(args.image_dir),
                config=config,
                recursive=args.recursive,
                require_all_gates=args.require_all_gates,
                require_all_ready=args.require_all_ready,
            )
        if args.recursive or args.require_all_gates or args.require_all_ready:
            raise ScreenRecognitionError(
                "--recursive, --require-all-gates, and --require-all-ready "
                "require --image-dir."
            )
        if args.failure_capture_dir and not args.watch:
            raise ScreenRecognitionError("--failure-capture-dir requires --watch.")
        if args.watch:
            if args.post_live_url:
                raise ScreenRecognitionError(
                    "--post-live-url is not supported with --watch: changing screen "
                    "hands are not yet authoritative mjai events."
                )
            return _watch_screen(args=args, config=config)
        if not args.image:
            if not args.window_title and args.window_hwnd is None:
                raise ScreenRecognitionError(
                    "--image, --window-title, or --window-hwnd is required "
                    "unless --watch is set."
                )
            image = capture_window_image(args.window_title, hwnd=args.window_hwnd)
            try:
                recognizer = TemplateTileRecognizer.from_directory(config.template_dir)
                recognized = recognizer.recognize_image(image, config.hand_regions)
            finally:
                _close_image(image)
        else:
            recognized = recognize_hand_from_image(Path(args.image), config)

        payload = _build_payload(
            recognized=recognized,
            config=config,
            as_start_kyoku=args.as_start_kyoku,
            dora_marker=args.dora_marker,
            analyze_hand=args.analyze_hand,
            fixed_melds=args.fixed_melds,
            top_discard_options=args.top_discard_options,
            observed_context=(
                observed_context
            ),
        )
        if args.record_observations:
            with ObservationRecorder(
                args.record_observations,
                config=config,
                observed_context=observed_context,
                analyze_hand=args.analyze_hand,
                fixed_melds=args.fixed_melds,
                top_discard_options=args.top_discard_options,
                overwrite=args.overwrite_observation_recording,
            ) as recorder:
                recorder.record(payload)
        _emit_payload(
            payload,
            args.post_live_url,
            compact=args.compact,
            human=args.human,
        )
        return 0
    except KeyboardInterrupt:
        return 130
    except (OSError, ScreenRecognitionError, ValueError) as exc:
        print(f"screen recognizer error: {exc}", file=sys.stderr)
        return 2


def _watch_screen(*, args: argparse.Namespace, config: ScreenRecognitionConfig) -> int:
    recognizer = TemplateTileRecognizer.from_directory(config.template_dir)
    stabilizer = ObservationStabilizer(args.stable_frames)
    observed_context = (
        load_table_observation(args.observed_context)
        if args.observed_context
        else None
    )
    recorder = (
        ObservationRecorder(
            args.record_observations,
            config=config,
            observed_context=observed_context,
            analyze_hand=args.analyze_hand,
            fixed_melds=args.fixed_melds,
            top_discard_options=args.top_discard_options,
            overwrite=args.overwrite_observation_recording,
        )
        if args.record_observations
        else None
    )
    previous_output: ObservationKey | None = None
    frame = 0
    try:
        while args.max_frames is None or frame < args.max_frames:
            image = (
                capture_window_image(args.window_title, hwnd=args.window_hwnd)
                if args.window_title or args.window_hwnd is not None
                else capture_screen_image()
            )
            try:
                recognized = recognizer.recognize_image(image, config.hand_regions)
                observation = _observation_key(recognized, config=config)
                stabilized_change = stabilizer.observe(observation)
                should_emit = args.emit_every_frame or stabilized_change
                if should_emit:
                    changed = observation != previous_output
                    payload = _build_payload(
                        recognized=recognized,
                        config=config,
                        as_start_kyoku=args.as_start_kyoku,
                        dora_marker=args.dora_marker,
                        analyze_hand=args.analyze_hand,
                        fixed_melds=args.fixed_melds,
                        top_discard_options=args.top_discard_options,
                        observed_context=observed_context,
                        frame=frame,
                        changed=changed,
                        stability={
                            "required_frames": args.stable_frames,
                            "observed_frames": stabilizer.candidate_frames,
                            "gate_failure_immediate": bool(observation[1]),
                        },
                    )
                    if (
                        observation[1]
                        and args.failure_capture_dir
                        and stabilized_change
                    ):
                        capture_path = _save_failure_capture(
                            image,
                            Path(args.failure_capture_dir),
                            frame=frame,
                        )
                        recognition = payload.get("recognition", payload)
                        recognition["failure_capture"] = str(
                            capture_path.resolve()
                        )
                    if recorder is not None:
                        recorder.record(payload)
                    _emit_payload(
                        payload,
                        args.post_live_url,
                        compact=args.compact,
                        human=args.human,
                    )
                    previous_output = observation
                    if args.emit_every_frame:
                        stabilizer.mark_emitted(observation)
            finally:
                _close_image(image)
            frame += 1
            if args.max_frames is None or frame < args.max_frames:
                time.sleep(max(0.05, args.interval_seconds))
        return 0
    finally:
        if recorder is not None:
            recorder.close()


def _qa_image_directory(
    image_dir: Path,
    *,
    config: ScreenRecognitionConfig,
    recursive: bool,
    require_all_gates: bool,
    require_all_ready: bool,
) -> int:
    if not image_dir.is_dir():
        raise ScreenRecognitionError(f"Image directory does not exist: {image_dir}")
    iterator = image_dir.rglob("*") if recursive else image_dir.iterdir()
    image_paths = sorted(
        path
        for path in iterator
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    )
    if not image_paths:
        raise ScreenRecognitionError(f"No supported images found in: {image_dir}")

    recognizer = TemplateTileRecognizer.from_directory(config.template_dir)
    started = time.perf_counter()
    cases = []
    for image_path in image_paths:
        recognized = recognizer.recognize_regions(image_path, config.hand_regions)
        failed = low_confidence_tiles(
            recognized,
            min_confidence=config.min_confidence,
            min_margin=config.min_margin,
        )
        hand = recognized_tiles_to_hand(recognized)
        observation_ready = (
            not failed and infer_fixed_melds(len(hand)) is not None
        )
        cases.append(
            {
                "path": str(image_path.relative_to(image_dir)),
                "hand": hand,
                "gate_passed": not failed,
                "failed_region_indices": [tile.region_index for tile in failed],
                "observation_ready": observation_ready,
                "readiness_reason": (
                    "ready"
                    if observation_ready
                    else (
                        "recognition_gate_failed"
                        if failed
                        else "unexpected_concealed_tile_count"
                    )
                ),
            }
        )
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    passed_count = sum(case["gate_passed"] for case in cases)
    ready_count = sum(case["observation_ready"] for case in cases)
    report = {
        "image_count": len(cases),
        "passed_count": passed_count,
        "failed_count": len(cases) - passed_count,
        "all_gates_passed": passed_count == len(cases),
        "ready_count": ready_count,
        "not_ready_count": len(cases) - ready_count,
        "all_observations_ready": ready_count == len(cases),
        "template_count": len(recognizer.templates),
        "elapsed_ms": round(elapsed_ms, 2),
        "ms_per_image": round(elapsed_ms / len(cases), 2),
        "template_coverage": _template_coverage_report(recognizer),
        "cases": cases,
    }
    _print_json(report)
    failed_requirement = (
        require_all_gates and bool(report["failed_count"])
    ) or (
        require_all_ready and bool(report["not_ready_count"])
    )
    return 1 if failed_requirement else 0


def _emit_payload(
    payload: dict[str, Any],
    post_live_url: str | None,
    *,
    compact: bool = False,
    human: bool = False,
) -> None:
    if post_live_url:
        if "event" not in payload:
            raise ScreenRecognitionError("--post-live-url requires --as-start-kyoku for now.")
        if payload["recognition"]["low_confidence"]:
            raise ScreenRecognitionError(
                "Refusing to post a low-confidence recognition result."
            )
        _post_json(post_live_url, {"event": payload["event"]})
    if human:
        _print_text(_human_payload(payload))
    else:
        _print_json(_compact_payload(payload) if compact else payload)


def _compact_payload(payload: dict[str, Any]) -> dict[str, Any]:
    recognition = payload.get("recognition", payload)
    low_confidence = recognition.get("low_confidence", [])
    compact: dict[str, Any] = {
        "hand": recognition.get("hand", []),
        "recognition_gate": {
            "passed": not low_confidence,
            "failed_region_indices": [
                item.get("region_index") for item in low_confidence
            ],
        },
    }
    for key in ("frame", "changed", "stability", "analysis"):
        if key in recognition:
            compact[key] = (
                _compact_analysis(recognition[key])
                if key == "analysis"
                else recognition[key]
            )
    if "failure_capture" in recognition:
        compact["failure_capture"] = recognition["failure_capture"]
    if "event" in payload:
        compact["event"] = payload["event"]
    return compact


def _compact_analysis(analysis: dict[str, Any]) -> dict[str, Any]:
    compact = {
        key: analysis[key]
        for key in (
            "status",
            "reason",
            "phase",
            "tile_count",
            "fixed_melds",
            "fixed_melds_source",
            "visibility",
            "context_audit",
            "best_shanten",
            "total_effective_tiles",
            "expected_tile_counts",
            "low_confidence_region_indices",
        )
        if key in analysis
    }
    if "shanten" in analysis:
        compact["shanten"] = analysis["shanten"]["best"]
    for key in ("waits", "ukeire"):
        if key in analysis:
            compact[key] = analysis[key]
    if "discard_options" in analysis:
        compact["discard_option_count"] = analysis.get("discard_option_count", 0)
        compact["discard_options"] = [
            {
                "rank": option["rank"],
                "discard": option["discard"],
                "shanten": option["shanten"]["best"],
                "effective_tiles": [
                    item["tile"] for item in (option["waits"] or option["ukeire"])
                ],
                "total_effective_tiles": option["total_effective_tiles"],
            }
            for option in analysis["discard_options"]
        ]
    table_analysis = analysis.get("table_analysis")
    if isinstance(table_analysis, dict):
        advice = table_analysis.get("discard_advice")
        candidates = advice.get("candidates", []) if isinstance(advice, dict) else []
        compact["table_analysis"] = {
            "context_audit": table_analysis.get("context_audit"),
            "advice_profile": (
                advice.get("profile") if isinstance(advice, dict) else None
            ),
            "available_metrics": (
                advice.get("available_metrics") if isinstance(advice, dict) else []
            ),
            "top_candidates": [
                {
                    key: candidate.get(key)
                    for key in (
                        "rank",
                        "tile",
                        "resulting_shanten",
                        "effective_tiles",
                        "best_point_lower_bound",
                        "priority_safety",
                        "weighted_score",
                    )
                }
                for candidate in candidates[:5]
            ],
        }
    return compact


def _human_payload(payload: dict[str, Any]) -> str:
    recognition = payload.get("recognition", payload)
    hand = " ".join(recognition.get("hand", [])) or "-"
    low_confidence = recognition.get("low_confidence", [])
    prefix = (
        f"frame={recognition['frame']} " if "frame" in recognition else ""
    )
    if low_confidence:
        regions = ",".join(
            str(item.get("region_index", "?")) for item in low_confidence
        )
        gate = f"gate=blocked regions={regions}"
    else:
        gate = "gate=passed"
    parts = [f"{prefix}{gate} hand={hand}"]
    if recognition.get("failure_capture"):
        parts.append(f"capture={recognition['failure_capture']}")

    analysis = recognition.get("analysis")
    if not isinstance(analysis, dict):
        return " | ".join(parts)
    status = analysis.get("status", "unknown")
    if status != "ready":
        reason = analysis.get("reason")
        suffix = f"({reason})" if reason else ""
        parts.append(f"analysis={status}{suffix}")
        return " | ".join(parts)

    phase = analysis.get("phase", "unknown")
    fixed_melds = analysis.get("fixed_melds", "?")
    shanten = analysis.get("best_shanten")
    if shanten is None and isinstance(analysis.get("shanten"), dict):
        shanten = analysis["shanten"].get("best")
    parts.append(f"phase={phase} melds={fixed_melds} shanten={shanten}")
    context_audit = analysis.get("context_audit")
    if isinstance(context_audit, dict):
        parts.append(
            f"mode={context_audit.get('combined_recommendation', 'unknown')}"
        )

    if phase == "draw":
        options = analysis.get("discard_options", [])
        if options:
            parts.append(
                "discard "
                + ", ".join(
                    f"{option.get('discard', '?')}"
                    f"(s{_option_shanten(option)},u{option.get('total_effective_tiles', '?')})"
                    for option in options
                    if isinstance(option, dict)
                )
            )
        table_analysis = analysis.get("table_analysis")
        advice = (
            table_analysis.get("discard_advice")
            if isinstance(table_analysis, dict)
            else None
        )
        fused = (
            advice.get("candidates", [])
            if isinstance(advice, dict)
            else []
        )
        if fused:
            parts.append(
                f"fused={fused[0].get('tile', '?')}"
                f" profile={advice.get('profile', '?')}"
            )
    else:
        effective = analysis.get("waits") or analysis.get("ukeire") or []
        if effective:
            label = "waits" if analysis.get("waits") else "ukeire"
            parts.append(
                f"{label} "
                + " ".join(
                    f"{item.get('tile', '?')}:{item.get('remaining', '?')}"
                    for item in effective
                    if isinstance(item, dict)
                )
            )
    return " | ".join(parts)


def _option_shanten(option: dict[str, Any]) -> Any:
    shanten = option.get("shanten")
    return shanten.get("best", "?") if isinstance(shanten, dict) else shanten


def _template_coverage_report(
    recognizer: TemplateTileRecognizer,
) -> dict[str, Any]:
    present = {
        Tile.from_mjai(label).to_mjai()
        for label in recognizer.template_labels.values()
        if label != "empty"
    }
    ordered_present = [
        label for label in CANONICAL_TEMPLATE_TILE_LABELS if label in present
    ]
    missing = [
        label for label in CANONICAL_TEMPLATE_TILE_LABELS if label not in present
    ]
    required_count = len(CANONICAL_TEMPLATE_TILE_LABELS)
    return {
        "template_file_count": len(recognizer.templates),
        "tile_label_count": len(ordered_present),
        "required_tile_label_count": required_count,
        "coverage_percent": round(len(ordered_present) * 100.0 / required_count, 2),
        "present_tile_labels": ordered_present,
        "missing_tile_labels": missing,
        "empty_template_present": any(
            label == "empty" for label in recognizer.template_labels.values()
        ),
    }


def _save_failure_capture(image: Any, directory: Path, *, frame: int) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    base = directory / f"failure_frame_{frame:06d}.png"
    path = base
    duplicate = 1
    while path.exists():
        path = directory / f"{base.stem}_{duplicate}{base.suffix}"
        duplicate += 1
    image.save(path)
    return path


def _close_image(image: Any) -> None:
    close = getattr(image, "close", None)
    if close is not None:
        close()


def _post_json(url: str, payload: dict[str, Any]) -> None:
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            response.read()
    except urllib.error.URLError as exc:
        raise ScreenRecognitionError(f"Failed to post live event: {exc}") from exc


def _parse_fixed_melds(value: str) -> int | None:
    if value.casefold() == "auto":
        return None
    try:
        fixed_melds = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            "fixed melds must be auto or an integer from 0 to 4"
        ) from exc
    if fixed_melds not in range(5):
        raise argparse.ArgumentTypeError(
            "fixed melds must be auto or an integer from 0 to 4"
        )
    return fixed_melds


def _print_json(payload: Any) -> None:
    sys.stdout.buffer.write(
        json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8") + b"\n"
    )
    sys.stdout.buffer.flush()


def _print_text(value: str) -> None:
    sys.stdout.buffer.write(value.encode("utf-8") + b"\n")
    sys.stdout.buffer.flush()


if __name__ == "__main__":
    raise SystemExit(main())
