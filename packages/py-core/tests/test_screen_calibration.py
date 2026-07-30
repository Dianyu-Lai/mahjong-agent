from __future__ import annotations

import json

import pytest

from mahjong_agent.sources.screen_calibration import (
    CALIBRATION_REPORT_SCHEMA,
    run_calibration_session,
    sha256_json,
    verify_calibration_report,
)


def _write_calibration_fixture(tmp_path):
    image_module = pytest.importorskip("PIL.Image")
    templates = tmp_path / "templates"
    templates.mkdir()
    image_module.new("RGB", (2, 2), color=(255, 0, 0)).save(
        templates / "1m.png"
    )
    image_module.new("RGB", (2, 2), color=(0, 0, 0)).save(
        templates / "empty.png"
    )

    images = tmp_path / "images"
    images.mkdir()
    first = image_module.new("RGB", (4, 2), color=(0, 0, 0))
    first.paste((255, 0, 0), (0, 0, 2, 2))
    first.save(images / "first.png")
    first.save(images / "first-repeat.png")
    second = image_module.new("RGB", (4, 2), color=(255, 0, 0))
    second.save(images / "second.png")

    config = tmp_path / "screen.json"
    config.write_text(
        json.dumps(
            {
                "template_dir": "templates",
                "min_confidence": 0.9,
                "min_margin": 0.02,
                "hand_regions": [
                    {"x": 0, "y": 0, "width": 2, "height": 2},
                    {"x": 2, "y": 0, "width": 2, "height": 2},
                ],
            }
        ),
        encoding="utf-8",
    )
    manifest = tmp_path / "calibration.json"
    manifest.write_text(
        json.dumps(
            {
                "schema": "screen_calibration_manifest_v1",
                "session_id": "synthetic-two-slot",
                "source": {
                    "capture_kind": "deterministic_test_fixture",
                    "label_provenance": "generated_pixels",
                },
                "config": "screen.json",
                "image_root": "images",
                "observed_context": None,
                "analysis": {
                    "enabled": False,
                    "fixed_melds": "auto",
                    "top_discard_options": 3,
                },
                "stability": {"required_frames": 2},
                "cases": [
                    {
                        "id": "first",
                        "image": "first.png",
                        "expected_slots": ["1m", "empty"],
                    },
                    {
                        "id": "first-repeat",
                        "image": "first-repeat.png",
                        "expected_slots": ["1m", "empty"],
                    },
                    {
                        "id": "second",
                        "image": "second.png",
                        "expected_slots": ["1m", "1m"],
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    return manifest, images


def test_calibration_session_binds_truth_stability_and_replay(tmp_path) -> None:
    manifest, _ = _write_calibration_fixture(tmp_path)
    report_path = tmp_path / "report.json"
    recording_path = tmp_path / "observations.jsonl"

    result = run_calibration_session(
        manifest,
        report_path=report_path,
        recording_path=recording_path,
    )

    report = result["report"]
    assert report["schema"] == CALIBRATION_REPORT_SCHEMA
    assert report["summary"]["recognition_gate"] == {
        "passed": 3,
        "blocked": 0,
        "pass_rate": 1.0,
    }
    assert report["summary"]["truth"] == {
        "labeled_cases": 3,
        "exact_matches": 3,
        "exact_match_rate": 1.0,
        "correct_slots": 6,
        "labeled_slots": 6,
        "slot_accuracy": 1.0,
    }
    assert report["summary"]["stability"] == {
        "required_frames": 2,
        "would_emit": 1,
        "recorded_frames": 3,
    }
    assert report["recording"]["verification"]["observation_count"] == 3
    assert result["verification"]["recognition_cases_replayed"] == 3
    assert result["verification"]["verified"] is True
    assert verify_calibration_report(report_path) == result["verification"]


def test_calibration_report_detects_changed_image_evidence(tmp_path) -> None:
    image_module = pytest.importorskip("PIL.Image")
    manifest, images = _write_calibration_fixture(tmp_path)
    report_path = tmp_path / "report.json"
    run_calibration_session(
        manifest,
        report_path=report_path,
        recording_path=tmp_path / "observations.jsonl",
    )
    image_module.new("RGB", (4, 2), color=(0, 0, 0)).save(
        images / "second.png"
    )

    with pytest.raises(ValueError, match="calibration image hash mismatch"):
        verify_calibration_report(report_path)


def test_calibration_report_recomputes_metrics_after_valid_self_hash(tmp_path) -> None:
    manifest, _ = _write_calibration_fixture(tmp_path)
    report_path = tmp_path / "report.json"
    run_calibration_session(
        manifest,
        report_path=report_path,
        recording_path=tmp_path / "observations.jsonl",
    )
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["summary"]["truth"]["slot_accuracy"] = 0.5
    unsigned = {
        key: value for key, value in report.items() if key != "report_sha256"
    }
    report["report_sha256"] = sha256_json(unsigned)
    report_path.write_text(json.dumps(report), encoding="utf-8")

    with pytest.raises(ValueError, match="summary metrics mismatch"):
        verify_calibration_report(report_path)


def test_calibration_report_quantifies_each_context_field(tmp_path) -> None:
    manifest, _ = _write_calibration_fixture(tmp_path)
    context = tmp_path / "context.json"
    context.write_text(
        json.dumps(
            {
                "schema": "passive_table_observation_v1",
                "coverage": {
                    "round_context": True,
                    "scores": True,
                    "dora": True,
                    "public_events": False,
                },
                "round": {
                    "bakaze": "E",
                    "kyoku": 1,
                    "honba": 0,
                    "kyotaku": 0,
                    "oya": 0,
                },
                "scores": [25000, 25000, 25000, 25000],
                "dora_indicators": ["1m"],
            }
        ),
        encoding="utf-8",
    )
    value = json.loads(manifest.read_text(encoding="utf-8"))
    value["observed_context"] = "context.json"
    manifest.write_text(json.dumps(value), encoding="utf-8")

    result = run_calibration_session(
        manifest,
        report_path=tmp_path / "report.json",
        recording_path=tmp_path / "observations.jsonl",
    )

    assert result["report"]["summary"]["table_context_coverage"] == {
        "round_context": {"covered_cases": 3, "coverage_rate": 1.0},
        "scores": {"covered_cases": 3, "coverage_rate": 1.0},
        "dora": {"covered_cases": 3, "coverage_rate": 1.0},
        "public_events": {"covered_cases": 0, "coverage_rate": 0.0},
    }


def test_calibration_session_refuses_existing_outputs(tmp_path) -> None:
    manifest, _ = _write_calibration_fixture(tmp_path)
    report_path = tmp_path / "report.json"
    recording_path = tmp_path / "observations.jsonl"
    report_path.write_text("existing", encoding="utf-8")

    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        run_calibration_session(
            manifest,
            report_path=report_path,
            recording_path=recording_path,
        )
    assert not recording_path.exists()


def test_calibration_cli_runs_and_verifies_report(tmp_path, capsys) -> None:
    from mahjong_agent.sources.screen_recognizer_cli import main

    manifest, _ = _write_calibration_fixture(tmp_path)
    report_path = tmp_path / "report.json"
    recording_path = tmp_path / "observations.jsonl"

    exit_code = main(
        [
            "--calibration-manifest",
            str(manifest),
            "--calibration-report",
            str(report_path),
            "--calibration-recording",
            str(recording_path),
        ]
    )
    output = json.loads(capsys.readouterr().out)

    assert exit_code == 0
    assert output["verified"] is True
    assert output["summary"]["truth"]["slot_accuracy"] == 1.0

    exit_code = main(["--verify-calibration-report", str(report_path)])
    replay = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert replay["recognition_cases_replayed"] == 3
    assert replay["verified"] is True


def test_calibration_cli_returns_failure_when_required_truth_mismatches(
    tmp_path, capsys
) -> None:
    from mahjong_agent.sources.screen_recognizer_cli import main

    manifest, _ = _write_calibration_fixture(tmp_path)
    value = json.loads(manifest.read_text(encoding="utf-8"))
    value["acceptance"] = {
        "require_all_gates": True,
        "require_exact_truth": True,
        "require_all_analysis_ready": False,
    }
    value["cases"][0]["expected_slots"] = ["1m", "1m"]
    manifest.write_text(json.dumps(value), encoding="utf-8")

    exit_code = main(
        [
            "--calibration-manifest",
            str(manifest),
            "--calibration-report",
            str(tmp_path / "report.json"),
            "--calibration-recording",
            str(tmp_path / "observations.jsonl"),
        ]
    )
    output = json.loads(capsys.readouterr().out)

    assert exit_code == 1
    assert output["verified"] is True
    assert output["acceptance"] == {
        "requirements": {
            "require_all_analysis_ready": False,
            "require_all_gates": True,
            "require_exact_truth": True,
        },
        "passed": False,
        "failures": ["truth_mismatch"],
    }
