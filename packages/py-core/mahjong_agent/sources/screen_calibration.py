from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.sources.screen_observation_pipeline import (
    ObservationStabilizer,
    build_observation_payload,
    observation_key,
)
from mahjong_agent.sources.screen_observation_recording import (
    ObservationRecorder,
    verify_observation_recording,
)
from mahjong_agent.sources.screen_recognizer import (
    EMPTY_TILE_LABEL,
    IMAGE_SUFFIXES,
    ScreenRecognitionConfig,
    TemplateTileRecognizer,
    low_confidence_tiles,
    recognized_tiles_to_hand,
)
from mahjong_agent.sources.screen_table_observation import load_table_observation


CALIBRATION_MANIFEST_SCHEMA = "screen_calibration_manifest_v1"
CALIBRATION_REPORT_SCHEMA = "screen_calibration_report_v1"
TABLE_CONTEXT_FIELDS = (
    "round_context",
    "scores",
    "dora",
    "public_events",
)
CALIBRATION_ACCEPTANCE_KEYS = {
    "require_all_gates",
    "require_exact_truth",
    "require_all_analysis_ready",
}


@dataclass(frozen=True, slots=True)
class CalibrationCase:
    case_id: str
    image_path: Path
    expected_slots: tuple[str, ...] | None


@dataclass(frozen=True, slots=True)
class CalibrationManifest:
    path: Path
    session_id: str
    source: dict[str, Any]
    config_path: Path
    image_root: Path
    observed_context_path: Path | None
    analyze_hand: bool
    fixed_melds: int | None
    top_discard_options: int
    stable_frames: int
    acceptance: dict[str, bool]
    cases: tuple[CalibrationCase, ...]


def load_calibration_manifest(path: str | Path) -> CalibrationManifest:
    manifest_path = Path(path).expanduser().resolve()
    value = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("Screen calibration manifest must be a JSON object.")
    if value.get("schema") != CALIBRATION_MANIFEST_SCHEMA:
        raise ValueError(
            "Screen calibration manifest schema must be "
            f"{CALIBRATION_MANIFEST_SCHEMA}."
        )
    session_id = value.get("session_id")
    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("Screen calibration manifest requires session_id.")
    source = value.get("source")
    if not isinstance(source, dict):
        raise ValueError("Screen calibration manifest requires source metadata.")

    config_path = _resolve_manifest_path(
        manifest_path,
        value.get("config"),
        field="config",
    )
    image_root = _resolve_manifest_path(
        manifest_path,
        value.get("image_root"),
        field="image_root",
    )
    if not image_root.is_dir():
        raise ValueError(f"Calibration image_root is not a directory: {image_root}")

    context_value = value.get("observed_context")
    observed_context_path = (
        _resolve_manifest_path(
            manifest_path,
            context_value,
            field="observed_context",
        )
        if context_value is not None
        else None
    )
    analysis = value.get("analysis", {})
    if not isinstance(analysis, dict):
        raise ValueError("Calibration analysis options must be an object.")
    analyze_hand = analysis.get("enabled", True)
    if not isinstance(analyze_hand, bool):
        raise ValueError("Calibration analysis.enabled must be boolean.")
    fixed_melds_raw = analysis.get("fixed_melds")
    if fixed_melds_raw == "auto" or fixed_melds_raw is None:
        fixed_melds = None
    elif (
        isinstance(fixed_melds_raw, bool)
        or not isinstance(fixed_melds_raw, int)
        or fixed_melds_raw not in range(5)
    ):
        raise ValueError("Calibration fixed_melds must be auto or 0 through 4.")
    else:
        fixed_melds = fixed_melds_raw
    top_discard_options = analysis.get("top_discard_options", 5)
    if (
        isinstance(top_discard_options, bool)
        or not isinstance(top_discard_options, int)
        or top_discard_options < 1
    ):
        raise ValueError(
            "Calibration top_discard_options must be a positive integer."
        )

    stability = value.get("stability", {})
    if not isinstance(stability, dict):
        raise ValueError("Calibration stability options must be an object.")
    stable_frames = stability.get("required_frames", 2)
    if (
        isinstance(stable_frames, bool)
        or not isinstance(stable_frames, int)
        or stable_frames < 1
    ):
        raise ValueError(
            "Calibration stability.required_frames must be a positive integer."
        )
    acceptance_raw = value.get("acceptance", {})
    if not isinstance(acceptance_raw, dict):
        raise ValueError("Calibration acceptance options must be an object.")
    unknown_acceptance = set(acceptance_raw) - CALIBRATION_ACCEPTANCE_KEYS
    if unknown_acceptance:
        raise ValueError(
            "Calibration acceptance contains unknown keys: "
            + ", ".join(sorted(unknown_acceptance))
        )
    if any(
        not isinstance(acceptance_raw.get(key, False), bool)
        for key in CALIBRATION_ACCEPTANCE_KEYS
    ):
        raise ValueError("Calibration acceptance values must be booleans.")
    acceptance = {
        key: bool(acceptance_raw.get(key, False))
        for key in sorted(CALIBRATION_ACCEPTANCE_KEYS)
    }

    raw_cases = value.get("cases")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise ValueError("Screen calibration manifest requires at least one case.")
    cases: list[CalibrationCase] = []
    case_ids: set[str] = set()
    image_paths: set[Path] = set()
    for index, raw_case in enumerate(raw_cases):
        if not isinstance(raw_case, dict):
            raise ValueError(f"Calibration case {index} must be an object.")
        case_id = raw_case.get("id")
        if not isinstance(case_id, str) or not case_id.strip():
            raise ValueError(f"Calibration case {index} requires id.")
        if case_id in case_ids:
            raise ValueError(f"Duplicate calibration case id: {case_id}")
        case_ids.add(case_id)
        image_value = raw_case.get("image")
        if not isinstance(image_value, str) or not image_value:
            raise ValueError(f"Calibration case {case_id} requires image.")
        image_path = (image_root / image_value).resolve()
        if not image_path.is_relative_to(image_root):
            raise ValueError(
                f"Calibration case image escapes image_root: {image_value}"
            )
        if (
            not image_path.is_file()
            or image_path.suffix.lower() not in IMAGE_SUFFIXES
        ):
            raise ValueError(
                f"Calibration case image is missing or unsupported: {image_path}"
            )
        if image_path in image_paths:
            raise ValueError(f"Duplicate calibration case image: {image_path}")
        image_paths.add(image_path)

        expected_raw = raw_case.get("expected_slots")
        expected_slots: tuple[str, ...] | None = None
        if expected_raw is not None:
            if not isinstance(expected_raw, list) or not all(
                isinstance(tile, str) for tile in expected_raw
            ):
                raise ValueError(
                    f"Calibration case {case_id} expected_slots must be strings."
                )
            for tile in expected_raw:
                if tile != EMPTY_TILE_LABEL:
                    Tile.from_mjai(tile)
            expected_slots = tuple(expected_raw)
        cases.append(
            CalibrationCase(
                case_id=case_id,
                image_path=image_path,
                expected_slots=expected_slots,
            )
        )

    return CalibrationManifest(
        path=manifest_path,
        session_id=session_id,
        source=source,
        config_path=config_path,
        image_root=image_root,
        observed_context_path=observed_context_path,
        analyze_hand=analyze_hand,
        fixed_melds=fixed_melds,
        top_discard_options=top_discard_options,
        stable_frames=stable_frames,
        acceptance=acceptance,
        cases=tuple(cases),
    )


def run_calibration_session(
    manifest_path: str | Path,
    *,
    report_path: str | Path,
    recording_path: str | Path,
    overwrite: bool = False,
) -> dict[str, Any]:
    manifest = load_calibration_manifest(manifest_path)
    resolved_report = Path(report_path).expanduser().resolve()
    resolved_recording = Path(recording_path).expanduser().resolve()
    _require_available_output(resolved_report, overwrite=overwrite)
    _require_available_output(resolved_recording, overwrite=overwrite)

    config = ScreenRecognitionConfig.from_path(manifest.config_path)
    for case in manifest.cases:
        if (
            case.expected_slots is not None
            and len(case.expected_slots) != len(config.hand_regions)
        ):
            raise ValueError(
                f"Calibration case {case.case_id} has "
                f"{len(case.expected_slots)} expected slots but the recognizer "
                f"config has {len(config.hand_regions)} hand regions."
            )
    observed_context = (
        load_table_observation(manifest.observed_context_path)
        if manifest.observed_context_path is not None
        else None
    )
    context_coverage = _context_coverage(observed_context)
    recognizer = TemplateTileRecognizer.from_directory(config.template_dir)
    stabilizer = ObservationStabilizer(manifest.stable_frames)
    previous_key = None
    cases: list[dict[str, Any]] = []

    with ObservationRecorder(
        resolved_recording,
        config=config,
        observed_context=observed_context,
        analyze_hand=manifest.analyze_hand,
        fixed_melds=manifest.fixed_melds,
        top_discard_options=manifest.top_discard_options,
        overwrite=overwrite,
    ) as recorder:
        for frame, case in enumerate(manifest.cases):
            recognized = recognizer.recognize_regions(
                case.image_path,
                config.hand_regions,
            )
            key = observation_key(recognized, config=config)
            emitted = stabilizer.observe(key)
            changed = key != previous_key
            payload = build_observation_payload(
                recognized=recognized,
                config=config,
                as_start_kyoku=False,
                dora_marker=None,
                analyze_hand=manifest.analyze_hand,
                fixed_melds=manifest.fixed_melds,
                top_discard_options=manifest.top_discard_options,
                frame=frame,
                changed=changed,
                stability={
                    "required_frames": manifest.stable_frames,
                    "observed_frames": stabilizer.candidate_frames,
                    "gate_failure_immediate": bool(key[1]),
                    "would_emit": emitted,
                },
                observed_context=observed_context,
            )
            recorder.record(payload)
            previous_key = key

            failed = low_confidence_tiles(
                recognized,
                min_confidence=config.min_confidence,
                min_margin=config.min_margin,
            )
            passed = not failed
            actual_slots = tuple(
                item.best.tile
                for item in sorted(recognized, key=lambda item: item.region_index)
            )
            analysis = payload.get("analysis")
            cases.append(
                {
                    "id": case.case_id,
                    "image": {
                        "path": str(case.image_path),
                        "relative_path": str(
                            case.image_path.relative_to(manifest.image_root)
                        ),
                        "sha256": sha256_file(case.image_path),
                    },
                    "actual_slots": list(actual_slots),
                    "hand": recognized_tiles_to_hand(recognized),
                    "recognition_gate": {
                        "passed": passed,
                        "failed_region_indices": [
                            item.region_index for item in failed
                        ],
                    },
                    "stability": {
                        "changed": changed,
                        "observed_frames": stabilizer.candidate_frames,
                        "would_emit": emitted,
                    },
                    "analysis": _analysis_summary(analysis),
                    "truth": _truth_result(
                        case.expected_slots,
                        actual_slots,
                    ),
                }
            )

    recording_verification = verify_observation_recording(resolved_recording)
    template_inventory = build_template_inventory(config.template_dir)
    summary = _summarize_cases(
        cases,
        required_frames=manifest.stable_frames,
        context_coverage=context_coverage,
    )
    report: dict[str, Any] = {
        "schema": CALIBRATION_REPORT_SCHEMA,
        "session_id": manifest.session_id,
        "source": manifest.source,
        "manifest": {
            "path": str(manifest.path),
            "sha256": sha256_file(manifest.path),
        },
        "recognizer": {
            "config_path": str(manifest.config_path),
            "config_sha256": sha256_file(manifest.config_path),
            "min_confidence": config.min_confidence,
            "min_margin": config.min_margin,
            "hand_region_count": len(config.hand_regions),
            "templates": template_inventory,
        },
        "observed_context": {
            "present": manifest.observed_context_path is not None,
            "path": (
                str(manifest.observed_context_path)
                if manifest.observed_context_path is not None
                else None
            ),
            "sha256": (
                sha256_file(manifest.observed_context_path)
                if manifest.observed_context_path is not None
                else None
            ),
            "coverage": context_coverage,
        },
        "analysis_options": {
            "enabled": manifest.analyze_hand,
            "fixed_melds": manifest.fixed_melds,
            "top_discard_options": manifest.top_discard_options,
        },
        "summary": summary,
        "acceptance": _evaluate_acceptance(
            summary,
            requirements=manifest.acceptance,
        ),
        "recording": {
            "path": str(resolved_recording),
            "verification": recording_verification,
        },
        "cases": cases,
    }
    report["report_sha256"] = sha256_json(report)
    _write_json(resolved_report, report, overwrite=overwrite)
    verification = verify_calibration_report(resolved_report)
    return {
        "report": report,
        "verification": verification,
    }


def verify_calibration_report(path: str | Path) -> dict[str, Any]:
    report_path = Path(path).expanduser().resolve()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if not isinstance(report, dict):
        raise ValueError("Screen calibration report must be a JSON object.")
    if report.get("schema") != CALIBRATION_REPORT_SCHEMA:
        raise ValueError(
            f"Screen calibration report schema must be {CALIBRATION_REPORT_SCHEMA}."
        )
    expected_hash = report.get("report_sha256")
    unsigned = {
        key: value for key, value in report.items() if key != "report_sha256"
    }
    if expected_hash != sha256_json(unsigned):
        raise ValueError("Screen calibration report hash mismatch.")

    manifest_evidence = _require_mapping(report, "manifest")
    manifest_path = _verify_evidence_file(
        manifest_evidence,
        label="manifest",
    )
    manifest = load_calibration_manifest(manifest_path)
    if report.get("session_id") != manifest.session_id:
        raise ValueError("Screen calibration session_id does not match manifest.")
    if report.get("source") != manifest.source:
        raise ValueError("Screen calibration source does not match manifest.")
    recognizer_evidence = _require_mapping(report, "recognizer")
    config_path = _verify_evidence_file(
        {
            "path": recognizer_evidence.get("config_path"),
            "sha256": recognizer_evidence.get("config_sha256"),
        },
        label="recognizer config",
    )
    if config_path != manifest.config_path:
        raise ValueError("Screen calibration config path does not match manifest.")
    config = ScreenRecognitionConfig.from_path(config_path)
    current_templates = build_template_inventory(config.template_dir)
    if recognizer_evidence.get("templates") != current_templates:
        raise ValueError("Screen calibration template inventory mismatch.")

    context = _require_mapping(report, "observed_context")
    if context.get("present"):
        context_path = _verify_evidence_file(
            context,
            label="observed context",
        )
        if context_path != manifest.observed_context_path:
            raise ValueError(
                "Screen calibration context path does not match manifest."
            )
    elif context.get("path") is not None or context.get("sha256") is not None:
        raise ValueError(
            "Screen calibration report has context evidence without context."
        )
    elif manifest.observed_context_path is not None:
        raise ValueError("Screen calibration manifest context is missing from report.")
    expected_analysis_options = {
        "enabled": manifest.analyze_hand,
        "fixed_melds": manifest.fixed_melds,
        "top_discard_options": manifest.top_discard_options,
    }
    if report.get("analysis_options") != expected_analysis_options:
        raise ValueError(
            "Screen calibration analysis options do not match manifest."
        )
    observed_context = (
        load_table_observation(manifest.observed_context_path)
        if manifest.observed_context_path is not None
        else None
    )
    context_coverage = _context_coverage(observed_context)
    if context.get("coverage") != context_coverage:
        raise ValueError(
            "Screen calibration context coverage does not match manifest."
        )

    cases = report.get("cases")
    if (
        not isinstance(cases, list)
        or not cases
        or len(cases) != len(manifest.cases)
    ):
        raise ValueError("Screen calibration report requires cases.")
    recognizer = TemplateTileRecognizer.from_directory(config.template_dir)
    recording = _require_mapping(report, "recording")
    recording_path = Path(str(recording.get("path"))).expanduser().resolve()
    recorded_values = [
        json.loads(line)
        for line in recording_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    observation_records = recorded_values[1:]
    if len(observation_records) != len(manifest.cases):
        raise ValueError(
            "Screen calibration recording count does not match manifest."
        )

    stabilizer = ObservationStabilizer(manifest.stable_frames)
    previous_key = None
    replayed = 0
    for frame, (case, manifest_case, record) in enumerate(
        zip(cases, manifest.cases, observation_records)
    ):
        if not isinstance(case, dict):
            raise ValueError("Screen calibration case report must be an object.")
        if case.get("id") != manifest_case.case_id:
            raise ValueError(
                "Screen calibration report case order does not match manifest."
            )
        image = _require_mapping(case, "image")
        image_path = _verify_evidence_file(image, label="calibration image")
        if image_path != manifest_case.image_path:
            raise ValueError(
                f"Calibration image path mismatch for case {manifest_case.case_id}."
            )
        recognized = recognizer.recognize_regions(
            image_path,
            config.hand_regions,
        )
        key = observation_key(recognized, config=config)
        emitted = stabilizer.observe(key)
        changed = key != previous_key
        payload = build_observation_payload(
            recognized=recognized,
            config=config,
            as_start_kyoku=False,
            dora_marker=None,
            analyze_hand=manifest.analyze_hand,
            fixed_melds=manifest.fixed_melds,
            top_discard_options=manifest.top_discard_options,
            frame=frame,
            changed=changed,
            stability={
                "required_frames": manifest.stable_frames,
                "observed_frames": stabilizer.candidate_frames,
                "gate_failure_immediate": bool(key[1]),
                "would_emit": emitted,
            },
            observed_context=observed_context,
        )
        previous_key = key
        if not isinstance(record, dict) or record.get("payload") != payload:
            raise ValueError(
                "Calibration observation recording does not match replayed "
                f"case {manifest_case.case_id}."
            )
        actual_slots = [
            item.best.tile
            for item in sorted(recognized, key=lambda item: item.region_index)
        ]
        if case.get("actual_slots") != actual_slots:
            raise ValueError(
                f"Calibration recognition replay mismatch for case {case.get('id')}."
            )
        failed = low_confidence_tiles(
            recognized,
            min_confidence=config.min_confidence,
            min_margin=config.min_margin,
        )
        expected_gate = {
            "passed": not failed,
            "failed_region_indices": [item.region_index for item in failed],
        }
        if case.get("recognition_gate") != expected_gate:
            raise ValueError(
                f"Calibration gate replay mismatch for case {case.get('id')}."
            )
        expected_truth = _truth_result(
            manifest_case.expected_slots,
            tuple(actual_slots),
        )
        expected_case = {
            "id": manifest_case.case_id,
            "image": {
                "path": str(manifest_case.image_path),
                "relative_path": str(
                    manifest_case.image_path.relative_to(manifest.image_root)
                ),
                "sha256": sha256_file(manifest_case.image_path),
            },
            "actual_slots": actual_slots,
            "hand": recognized_tiles_to_hand(recognized),
            "recognition_gate": expected_gate,
            "stability": {
                "changed": changed,
                "observed_frames": stabilizer.candidate_frames,
                "would_emit": emitted,
            },
            "analysis": _analysis_summary(payload.get("analysis")),
            "truth": expected_truth,
        }
        if case != expected_case:
            raise ValueError(
                f"Calibration case metrics mismatch for {manifest_case.case_id}."
            )
        replayed += 1

    expected_summary = _summarize_cases(
        cases,
        required_frames=manifest.stable_frames,
        context_coverage=context_coverage,
    )
    if report.get("summary") != expected_summary:
        raise ValueError("Screen calibration summary metrics mismatch.")
    expected_acceptance = _evaluate_acceptance(
        expected_summary,
        requirements=manifest.acceptance,
    )
    if report.get("acceptance") != expected_acceptance:
        raise ValueError("Screen calibration acceptance result mismatch.")
    replay_verification = verify_observation_recording(recording_path)
    if recording.get("verification") != replay_verification:
        raise ValueError("Screen calibration recording verification mismatch.")
    return {
        "schema": CALIBRATION_REPORT_SCHEMA,
        "path": str(report_path),
        "report_sha256": expected_hash,
        "recognition_cases_replayed": replayed,
        "observation_recording": replay_verification,
        "verified": True,
    }


def build_template_inventory(template_dir: str | Path) -> dict[str, Any]:
    resolved = Path(template_dir).expanduser().resolve()
    files = [
        {
            "path": path.name,
            "sha256": sha256_file(path),
        }
        for path in sorted(resolved.iterdir())
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    ]
    return {
        "path": str(resolved),
        "file_count": len(files),
        "inventory_sha256": sha256_json(files),
        "files": files,
    }


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_json(value: Any) -> str:
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


def _analysis_summary(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    summary = {
        key: value[key]
        for key in (
            "status",
            "reason",
            "phase",
            "tile_count",
            "fixed_melds",
            "fixed_melds_source",
            "visibility",
            "best_shanten",
        )
        if key in value
    }
    audit = value.get("context_audit")
    if isinstance(audit, dict):
        summary["context_audit"] = audit
    return summary


def _truth_result(
    expected_slots: tuple[str, ...] | None,
    actual_slots: tuple[str, ...],
) -> dict[str, Any]:
    if expected_slots is None:
        return {"available": False}
    mismatches = [
        {
            "region_index": index,
            "expected": expected,
            "actual": actual,
        }
        for index, (expected, actual) in enumerate(
            zip(expected_slots, actual_slots)
        )
        if expected != actual
    ]
    return {
        "available": True,
        "expected_slots": list(expected_slots),
        "exact_match": not mismatches,
        "correct_slots": len(expected_slots) - len(mismatches),
        "slot_count": len(expected_slots),
        "mismatches": mismatches,
    }


def _summarize_cases(
    cases: list[dict[str, Any]],
    *,
    required_frames: int,
    context_coverage: dict[str, bool],
) -> dict[str, Any]:
    gate_passed = sum(
        bool(case["recognition_gate"]["passed"]) for case in cases
    )
    labeled = [
        case["truth"] for case in cases if case["truth"].get("available")
    ]
    exact_matches = sum(bool(truth["exact_match"]) for truth in labeled)
    correct_slots = sum(int(truth["correct_slots"]) for truth in labeled)
    labeled_slots = sum(int(truth["slot_count"]) for truth in labeled)
    emitted_count = sum(
        bool(case["stability"]["would_emit"]) for case in cases
    )
    analysis_status: dict[str, int] = {}
    context_confidence: dict[str, int] = {}
    capability_status: dict[str, dict[str, int]] = {}
    for case in cases:
        analysis = case.get("analysis")
        if not isinstance(analysis, dict):
            continue
        status = str(analysis.get("status", "unknown"))
        analysis_status[status] = analysis_status.get(status, 0) + 1
        audit = analysis.get("context_audit")
        if not isinstance(audit, dict):
            continue
        confidence = audit.get("combined_recommendation")
        if isinstance(confidence, str):
            context_confidence[confidence] = (
                context_confidence.get(confidence, 0) + 1
            )
        capabilities = audit.get("capabilities")
        if not isinstance(capabilities, dict):
            continue
        for capability, details in capabilities.items():
            if not isinstance(details, dict):
                continue
            counts = capability_status.setdefault(str(capability), {})
            status_value = str(details.get("status", "unknown"))
            counts[status_value] = counts.get(status_value, 0) + 1
    return {
        "case_count": len(cases),
        "recognition_gate": {
            "passed": gate_passed,
            "blocked": len(cases) - gate_passed,
            "pass_rate": _ratio(gate_passed, len(cases)),
        },
        "truth": {
            "labeled_cases": len(labeled),
            "exact_matches": exact_matches,
            "exact_match_rate": _ratio(exact_matches, len(labeled)),
            "correct_slots": correct_slots,
            "labeled_slots": labeled_slots,
            "slot_accuracy": _ratio(correct_slots, labeled_slots),
        },
        "stability": {
            "required_frames": required_frames,
            "would_emit": emitted_count,
            "recorded_frames": len(cases),
        },
        "table_context_coverage": {
            field: {
                "covered_cases": len(cases) if covered else 0,
                "coverage_rate": 1.0 if covered else 0.0,
            }
            for field, covered in context_coverage.items()
        },
        "analysis_status": dict(sorted(analysis_status.items())),
        "context_confidence": dict(sorted(context_confidence.items())),
        "capability_status": {
            capability: dict(sorted(counts.items()))
            for capability, counts in sorted(capability_status.items())
        },
    }


def _context_coverage(value: dict[str, Any] | None) -> dict[str, bool]:
    raw = value.get("coverage", {}) if isinstance(value, dict) else {}
    return {
        field: bool(raw.get(field, False))
        for field in TABLE_CONTEXT_FIELDS
    }


def _evaluate_acceptance(
    summary: dict[str, Any],
    *,
    requirements: dict[str, bool],
) -> dict[str, Any]:
    failures: list[str] = []
    case_count = int(summary["case_count"])
    gate = summary["recognition_gate"]
    truth = summary["truth"]
    analysis_status = summary["analysis_status"]
    if requirements["require_all_gates"] and int(gate["blocked"]):
        failures.append("recognition_gate_blocked")
    if requirements["require_exact_truth"]:
        if int(truth["labeled_cases"]) != case_count:
            failures.append("missing_truth_labels")
        if int(truth["exact_matches"]) != case_count:
            failures.append("truth_mismatch")
    if (
        requirements["require_all_analysis_ready"]
        and int(analysis_status.get("ready", 0)) != case_count
    ):
        failures.append("analysis_not_ready")
    return {
        "requirements": requirements,
        "passed": not failures,
        "failures": failures,
    }


def _resolve_manifest_path(
    manifest_path: Path,
    value: Any,
    *,
    field: str,
) -> Path:
    if not isinstance(value, str) or not value:
        raise ValueError(f"Screen calibration manifest requires {field}.")
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = manifest_path.parent / path
    return path.resolve()


def _require_available_output(path: Path, *, overwrite: bool) -> None:
    if path.exists() and not overwrite:
        raise FileExistsError(f"Refusing to overwrite calibration output: {path}")


def _write_json(path: Path, value: Any, *, overwrite: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _verify_evidence_file(value: dict[str, Any], *, label: str) -> Path:
    raw_path = value.get("path")
    expected_hash = value.get("sha256")
    if not isinstance(raw_path, str) or not isinstance(expected_hash, str):
        raise ValueError(f"Screen calibration {label} evidence is incomplete.")
    path = Path(raw_path).expanduser().resolve()
    if sha256_file(path) != expected_hash:
        raise ValueError(f"Screen calibration {label} hash mismatch.")
    return path


def _require_mapping(value: dict[str, Any], key: str) -> dict[str, Any]:
    result = value.get(key)
    if not isinstance(result, dict):
        raise ValueError(f"Screen calibration report requires {key}.")
    return result


def _ratio(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 6) if denominator else None


def _canonical_json(value: Any) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
