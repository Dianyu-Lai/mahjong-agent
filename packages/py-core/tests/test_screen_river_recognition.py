import hashlib
import json
from pathlib import Path

import pytest

from mahjong_agent.sources.screen_river_recognition import (
    evaluate_river_slot_recognition,
)


Image = pytest.importorskip("PIL.Image")


def test_river_recognition_evaluates_bound_slot_evidence(tmp_path: Path) -> None:
    templates = tmp_path / "templates"
    templates.mkdir()
    Image.new("L", (2, 12), 0).save(templates / "1m.png")
    Image.new("L", (2, 12), 255).save(templates / "empty.png")

    source = tmp_path / "table.png"
    Image.new("RGB", (40, 30), "black").save(source)
    layout = tmp_path / "layout.json"
    layout.write_text(
        json.dumps(
            {
                "schema": "screen_table_layout_v1",
                "image_width": 40,
                "image_height": 30,
                "regions": [
                    {
                        "name": "bottom-river-row0",
                        "kind": "river",
                        "seat": 0,
                        "row": 0,
                        "x": 0,
                        "y": 0,
                        "width": 12,
                        "height": 12,
                        "rotation": 0,
                        "slot_grid": {
                            "x": 0,
                            "y": 0,
                            "width": 12,
                            "height": 12,
                            "count": 6,
                        },
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    truth = tmp_path / "truth.json"
    expected = ["1m", "empty", "1m", "empty", "1m", "empty"]
    truth.write_text(
        json.dumps(
            {
                "schema": "screen_river_truth_manifest_v1",
                "session_id": "synthetic-recognition",
                "source": {"label_provenance": "synthetic"},
                "image": source.name,
                "layout": layout.name,
                "regions": [
                    {"seat": 0, "row": 0, "expected_slots": expected}
                ],
            }
        ),
        encoding="utf-8",
    )
    config = tmp_path / "recognizer.json"
    config.write_text(
        json.dumps(
            {
                "template_dir": templates.name,
                "min_confidence": 0.9,
                "min_margin": 0.02,
                "hand_regions": [],
            }
        ),
        encoding="utf-8",
    )
    evidence_dir = tmp_path / "evidence"
    evidence_dir.mkdir()
    slots = []
    for index, label in enumerate(expected):
        slot = evidence_dir / f"slot{index}.png"
        Image.new("L", (2, 12), 255 if label == "empty" else 0).save(slot)
        slots.append(
            {
                "index": index,
                "x": index * 2,
                "y": 0,
                "width": 2,
                "height": 12,
                "path": slot.name,
                "sha256": _sha256(slot),
            }
        )
    evidence = evidence_dir / "evidence.report.json"
    evidence.write_text(
        json.dumps(
            {
                "schema": "screen_table_region_evidence_v1",
                "source_image": {"sha256": _sha256(source)},
                "layout_config": {"sha256": _sha256(layout)},
                "regions": [
                    {
                        "kind": "river",
                        "seat": 0,
                        "row": 0,
                        "slots": slots,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    report = evaluate_river_slot_recognition(truth, evidence, config)

    assert report["summary"]["correct_slots"] == 6
    assert report["summary"]["occupied_top1_accuracy"] == 1.0
    assert report["summary"]["empty_accuracy"] == 1.0
    assert report["summary"]["gate_passed_slots"] == 6

    (evidence_dir / "slot0.png").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="slot hash mismatch"):
        evaluate_river_slot_recognition(truth, evidence, config)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
