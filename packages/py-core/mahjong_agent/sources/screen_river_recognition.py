from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from mahjong_agent.sources.screen_recognizer import (
    Rect,
    ScreenRecognitionConfig,
    TemplateTileRecognizer,
)
from mahjong_agent.sources.screen_table_layout import (
    TABLE_REGION_EVIDENCE_SCHEMA,
    load_river_truth_manifest,
)


RIVER_RECOGNITION_REPORT_SCHEMA = "screen_river_recognition_report_v1"


def evaluate_river_slot_recognition(
    truth_manifest_path: str | Path,
    evidence_report_path: str | Path,
    recognizer_config_path: str | Path,
) -> dict[str, Any]:
    truth = load_river_truth_manifest(truth_manifest_path)
    evidence_path = Path(evidence_report_path).expanduser().resolve()
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    if not isinstance(evidence, dict):
        raise ValueError("River evidence report must be a JSON object.")
    if evidence.get("schema") != TABLE_REGION_EVIDENCE_SCHEMA:
        raise ValueError(
            f"River evidence schema must be {TABLE_REGION_EVIDENCE_SCHEMA}."
        )
    _verify_bound_evidence(evidence, truth=truth)

    config_path = Path(recognizer_config_path).expanduser().resolve()
    config = ScreenRecognitionConfig.from_path(config_path)
    loaded = TemplateTileRecognizer.from_directory(config.template_dir)
    portable_keys = [
        key for key, slot in loaded.template_slots.items() if slot is None
    ]
    recognizer = TemplateTileRecognizer(
        {key: loaded.templates[key] for key in portable_keys},
        {key: loaded.template_labels[key] for key in portable_keys},
        {key: None for key in portable_keys},
    )
    available_labels = set(recognizer.template_labels.values())

    region_records = {
        (int(region["seat"]), int(region["row"])): region
        for region in evidence.get("regions", [])
        if isinstance(region, dict)
        and region.get("kind") == "river"
        and isinstance(region.get("slots"), list)
    }
    records: list[dict[str, Any]] = []
    for truth_region in truth.regions:
        key = (truth_region.seat, truth_region.row)
        evidence_region = region_records.get(key)
        if evidence_region is None:
            raise ValueError(
                f"River evidence is missing seat={key[0]}, row={key[1]}."
            )
        evidence_slots = evidence_region["slots"]
        if len(evidence_slots) != len(truth_region.expected_slots):
            raise ValueError(
                f"River evidence slot count mismatch for seat={key[0]}, "
                f"row={key[1]}."
            )
        for expected, slot in zip(truth_region.expected_slots, evidence_slots):
            if not isinstance(slot, dict):
                raise ValueError("River evidence slots must be objects.")
            slot_path = (evidence_path.parent / str(slot.get("path", ""))).resolve()
            _verify_file_hash(slot_path, slot.get("sha256"), label="slot")
            record: dict[str, Any] = {
                "seat": key[0],
                "row": key[1],
                "slot": int(slot.get("index", -1)),
                "expected": expected,
                "path": str(slot_path),
                "sha256": slot["sha256"],
                "template_label_available": expected in available_labels,
            }
            if expected == "occluded":
                record["status"] = "excluded_occluded"
                records.append(record)
                continue
            result = recognizer.recognize_regions(
                slot_path,
                [
                    Rect(
                        x=0,
                        y=0,
                        width=int(slot["width"]),
                        height=int(slot["height"]),
                    )
                ],
            )[0]
            candidates = [candidate.to_dict() for candidate in result.candidates]
            margin = (
                result.best.confidence - result.candidates[1].confidence
                if len(result.candidates) >= 2
                else 1.0
            )
            gate_passed = (
                result.best.confidence >= config.min_confidence
                and margin >= config.min_margin
            )
            record.update(
                {
                    "status": "evaluated",
                    "actual": result.best.tile,
                    "correct": result.best.tile == expected,
                    "top3_correct": expected
                    in {candidate.tile for candidate in result.candidates},
                    "gate_passed": gate_passed,
                    "margin": margin,
                    "candidates": candidates,
                }
            )
            records.append(record)

    evaluated = [record for record in records if record["status"] == "evaluated"]
    available = [
        record for record in evaluated if record["template_label_available"]
    ]
    occupied = [record for record in evaluated if record["expected"] != "empty"]
    available_occupied = [
        record for record in occupied if record["template_label_available"]
    ]
    empty = [record for record in evaluated if record["expected"] == "empty"]
    summary = {
        "total_slots": len(records),
        "evaluated_slots": len(evaluated),
        "excluded_occluded_slots": len(records) - len(evaluated),
        "template_available_slots": len(available),
        "template_missing_slots": len(evaluated) - len(available),
        "correct_slots": sum(bool(record["correct"]) for record in evaluated),
        "top3_correct_slots": sum(
            bool(record["top3_correct"]) for record in evaluated
        ),
        "gate_passed_slots": sum(
            bool(record["gate_passed"]) for record in evaluated
        ),
        "occupied_slots": len(occupied),
        "occupied_correct_slots": sum(
            bool(record["correct"]) for record in occupied
        ),
        "occupied_top1_accuracy": _ratio(
            sum(bool(record["correct"]) for record in occupied),
            len(occupied),
        ),
        "template_available_occupied_slots": len(available_occupied),
        "available_occupied_correct_slots": sum(
            bool(record["correct"]) for record in available_occupied
        ),
        "available_occupied_top1_accuracy": _ratio(
            sum(bool(record["correct"]) for record in available_occupied),
            len(available_occupied),
        ),
        "empty_slots": len(empty),
        "empty_correct_slots": sum(bool(record["correct"]) for record in empty),
        "empty_accuracy": _ratio(
            sum(bool(record["correct"]) for record in empty),
            len(empty),
        ),
        "top1_accuracy": _ratio(
            sum(bool(record["correct"]) for record in evaluated),
            len(evaluated),
        ),
        "top3_accuracy": _ratio(
            sum(bool(record["top3_correct"]) for record in evaluated),
            len(evaluated),
        ),
        "available_top1_accuracy": _ratio(
            sum(bool(record["correct"]) for record in available),
            len(available),
        ),
    }
    report: dict[str, Any] = {
        "schema": RIVER_RECOGNITION_REPORT_SCHEMA,
        "truth_manifest": {
            "path": str(truth.path),
            "sha256": _sha256_file(truth.path),
        },
        "evidence_report": {
            "path": str(evidence_path),
            "sha256": _sha256_file(evidence_path),
        },
        "recognizer": {
            "config_path": str(config_path),
            "config_sha256": _sha256_file(config_path),
            "template_dir": str(config.template_dir),
            "portable_template_count": len(portable_keys),
            "available_labels": sorted(available_labels),
            "min_confidence": config.min_confidence,
            "min_margin": config.min_margin,
        },
        "summary": summary,
        "slots": records,
    }
    report["report_sha256"] = hashlib.sha256(
        json.dumps(
            report,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    return report


def _verify_bound_evidence(evidence: dict[str, Any], *, truth: Any) -> None:
    source = evidence.get("source_image")
    layout = evidence.get("layout_config")
    if not isinstance(source, dict) or not isinstance(layout, dict):
        raise ValueError("River evidence report is missing source/layout bindings.")
    if source.get("sha256") != _sha256_file(truth.image_path):
        raise ValueError("River evidence source image hash mismatch.")
    if layout.get("sha256") != _sha256_file(truth.layout_path):
        raise ValueError("River evidence layout hash mismatch.")


def _verify_file_hash(path: Path, expected: Any, *, label: str) -> None:
    if not path.is_file() or not isinstance(expected, str):
        raise ValueError(f"River recognition {label} evidence is incomplete.")
    if _sha256_file(path) != expected:
        raise ValueError(f"River recognition {label} hash mismatch.")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _ratio(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 6) if denominator else None
