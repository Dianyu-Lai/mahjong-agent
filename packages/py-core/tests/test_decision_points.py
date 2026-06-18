import json
import sys
from pathlib import Path

from mahjong_agent.engines import EXTERNAL_ENGINE_ENV
from mahjong_agent.engines.mortal_runtime import mortal_runtime_config_from_dict
from mahjong_agent.review.decision_points import (
    build_decision_point_index,
    build_decision_point_index_from_report,
)
from mahjong_agent.review.mortal_runtime_recording import (
    run_mortal_runtime_recording_review,
)


FIXTURE = Path(__file__).parent / "fixtures" / "engines" / "mock_mortal_process.py"


def write_replay(tmp_path: Path) -> Path:
    path = tmp_path / "simple_round.jsonl"
    path.write_text(json.dumps(start_event()) + "\n", encoding="utf-8")
    return path


def start_event() -> dict:
    return {
        "type": "start_kyoku",
        "bakaze": "E",
        "kyoku": 1,
        "honba": 0,
        "kyotaku": 0,
        "oya": 0,
        "scores": [25000, 25000, 25000, 25000],
        "tehais": [
            ["4m", "5m", "1p", "2p", "3p", "5p", "5p", "1s", "2s", "3s", "E", "E", "E"],
            [],
            [],
            [],
        ],
        "dora_marker": "4m",
    }


def runtime_config(mode: str = "mortal_raw_aliases"):
    return mortal_runtime_config_from_dict(
        {
            "kind": "mortal_subprocess",
            "executable": sys.executable,
            "args": [str(FIXTURE), "--mode", mode],
            "timeout_s": 1.0,
            "startup_timeout_s": 1.0,
            "engine_name": "decision-point-test-runtime",
        }
    )


def make_recording(tmp_path: Path, monkeypatch, mode: str = "mortal_raw_aliases") -> dict:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    result = run_mortal_runtime_recording_review(
        runtime_config(mode),
        replay_path=write_replay(tmp_path),
        recording_root=tmp_path / "recordings",
    )
    assert result.ok is True
    return result.to_dict()


def test_decision_point_index_from_recording(tmp_path: Path, monkeypatch) -> None:
    report = make_recording(tmp_path, monkeypatch)
    recording_dir = Path(report["recording"]["path"])

    index = build_decision_point_index(recording_dir)

    point = index["decision_points"][0]
    assert index["schema"] == "decision_point_index_v0"
    assert index["summary"]["point_count"] == 1
    assert index["summary"]["usable_count"] == 1
    assert point["sequence"] == 1
    assert point["event_index"] == 0
    assert point["event_type"] == "start_kyoku"
    assert point["has_engine_result"] is True
    assert point["has_usable_recommendation"] is True
    assert point["engine_status"] == "ok"
    assert point["validation_status"] == "valid"
    assert point["recommended_action"]["action_type"] == "dahai"
    assert point["recommended_action"]["tile"] == "4m"
    assert point["snapshot"]["engine_result"]["ok"] is True


def test_decision_point_index_from_mortal_recording_report(
    tmp_path: Path,
    monkeypatch,
) -> None:
    report = make_recording(tmp_path, monkeypatch, mode="ok")

    index = build_decision_point_index_from_report(report)

    point = index["decision_points"][0]
    assert index["summary"]["usable_count"] == 1
    assert point["recommended_action"]["tile"] == "4m"
    assert point["issue_codes"] == []


def test_decision_point_index_tracks_engine_errors(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    result = run_mortal_runtime_recording_review(
        runtime_config("malformed"),
        replay_path=write_replay(tmp_path),
        recording_root=tmp_path / "recordings",
    )
    assert result.ok is False

    index = build_decision_point_index_from_report(result.to_dict())
    point = index["decision_points"][0]

    assert index["summary"]["error_count"] == 1
    assert point["has_engine_result"] is True
    assert point["has_usable_recommendation"] is False
    assert point["engine_status"] == "engine_error"
    assert "engine.invalid_response" in point["issue_codes"]
