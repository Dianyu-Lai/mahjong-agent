import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mahjong_agent.api.app import create_app
from mahjong_agent.api.session_manager import SessionManager
from mahjong_agent.engines.config import EXTERNAL_ENGINE_ENV
from mahjong_agent.review import (
    ReviewError,
    generate_recording_review,
    load_recording_artifacts,
    run_recording_regression,
)
from mahjong_agent.review.review_cli import main as review_cli_main


BOT_DIR = Path(__file__).parent / "fixtures" / "mjai_bots"


def bot_command(name: str) -> list[str]:
    return [sys.executable, str(BOT_DIR / name)]


def start_event(tehais: list[str] | None = None) -> dict:
    return {
        "type": "start_kyoku",
        "bakaze": "E",
        "kyoku": 1,
        "honba": 0,
        "kyotaku": 0,
        "oya": 0,
        "scores": [25000, 25000, 25000, 25000],
        "tehais": [
            tehais
            or [
                "4m",
                "5m",
                "1p",
                "2p",
                "3p",
                "5p",
                "5p",
                "1s",
                "2s",
                "3s",
                "E",
                "E",
                "E",
            ],
            [],
            [],
            [],
        ],
        "dora_marker": "4m",
    }


def tenpai_event() -> dict:
    return start_event(
        [
            "1m",
            "2m",
            "3m",
            "8m",
            "9m",
            "2p",
            "3p",
            "4p",
            "5s",
            "6s",
            "7s",
            "E",
            "E",
        ]
    )


def create_recording(
    tmp_path: Path,
    *,
    engine: str | dict = "mock",
    event: dict | None = None,
) -> Path:
    manager = SessionManager()
    session_id = manager.create_session(
        actor=0,
        engine=engine,
        recording={"enabled": True, "directory": str(tmp_path)},
    )
    manager.apply_raw_event(session_id, event or start_event())
    return Path(manager.recording_info(session_id)["path"])


def test_load_valid_recording_artifacts(tmp_path: Path) -> None:
    recording_dir = create_recording(tmp_path)

    artifacts = load_recording_artifacts(recording_dir)

    assert artifacts.manifest["event_count"] == 1
    assert artifacts.events[0]["type"] == "start_kyoku"
    assert artifacts.steps[0]["sequence"] == 1


def test_missing_manifest_returns_clear_review_error(tmp_path: Path) -> None:
    recording_dir = create_recording(tmp_path)
    (recording_dir / "manifest.json").unlink()

    with pytest.raises(ReviewError, match="manifest.json"):
        load_recording_artifacts(recording_dir)


def test_malformed_steps_jsonl_returns_clear_review_error(tmp_path: Path) -> None:
    recording_dir = create_recording(tmp_path)
    (recording_dir / "steps.jsonl").write_text("{not-json\n", encoding="utf-8")

    with pytest.raises(ReviewError, match="Malformed steps.jsonl line 1"):
        load_recording_artifacts(recording_dir)


def test_review_report_includes_counts_and_shanten_summary(tmp_path: Path) -> None:
    recording_dir = create_recording(tmp_path)

    report = generate_recording_review(recording_dir).to_dict()

    assert report["event_count"] == 1
    assert report["step_count"] == 1
    assert isinstance(report["shanten"]["last"], int)


def test_review_report_includes_latest_waits_when_available(tmp_path: Path) -> None:
    recording_dir = create_recording(tmp_path, event=tenpai_event())

    report = generate_recording_review(recording_dir).to_dict()

    assert report["shanten"]["last"] == 0
    assert report["waits"]["first_tenpai_step"] == 1
    assert report["waits"]["latest"]


def test_review_report_includes_engine_validation_counts(tmp_path: Path) -> None:
    recording_dir = create_recording(tmp_path)

    report = generate_recording_review(recording_dir).to_dict()

    assert report["engine_decisions"]["usable_count"] == 1
    assert report["engine_decisions"]["latest_recommendation"]["action_type"] == "dahai"


def test_invalid_engine_recording_produces_issue_summary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    recording_dir = create_recording(
        tmp_path,
        engine={
            "kind": "mjai-process",
            "command": bot_command("illegal_discard_bot.py"),
            "timeout_seconds": 1.0,
        },
    )

    report = generate_recording_review(recording_dir).to_dict()

    assert report["engine_decisions"]["invalid_count"] == 1
    assert any(issue["code"] == "engine_validation_illegal" for issue in report["issues"])


def test_manifest_count_mismatch_is_reported(tmp_path: Path) -> None:
    recording_dir = create_recording(tmp_path)
    manifest_path = recording_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["event_count"] = 99
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    report = generate_recording_review(recording_dir).to_dict()

    assert any(
        issue["code"] == "manifest_event_count_mismatch"
        for issue in report["issues"]
    )


def test_events_jsonl_replay_regression_passes_for_valid_recording(
    tmp_path: Path,
) -> None:
    recording_dir = create_recording(tmp_path)

    result = run_recording_regression(recording_dir).to_dict()

    assert result["passed"] is True
    assert result["replayed_event_count"] == 1
    assert result["replayed_step_count"] == 1


def test_regression_failure_is_structured_for_malformed_events(
    tmp_path: Path,
) -> None:
    recording_dir = create_recording(tmp_path)
    (recording_dir / "events.jsonl").write_text("{not-json\n", encoding="utf-8")

    result = run_recording_regression(recording_dir).to_dict()

    assert result["passed"] is False
    assert result["issues"][0]["code"] == "recording_load_failed"
    assert "Malformed events.jsonl line 1" in result["error"]


def test_review_cli_outputs_json_and_pretty_json(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    recording_dir = create_recording(tmp_path)

    assert review_cli_main(["summarize", str(recording_dir)]) == 0
    compact = capsys.readouterr().out
    assert json.loads(compact)["event_count"] == 1

    assert review_cli_main(["summarize", str(recording_dir), "--pretty"]) == 0
    pretty = capsys.readouterr().out
    assert "\n  " in pretty
    assert json.loads(pretty)["step_count"] == 1


def test_recording_review_api_endpoint_returns_summary(tmp_path: Path) -> None:
    api = TestClient(create_app())
    session_id = api.post(
        "/sessions",
        json={
            "actor": 0,
            "engine": "mock",
            "recording": {"enabled": True, "directory": str(tmp_path)},
        },
    ).json()["session_id"]
    api.post(f"/sessions/{session_id}/events", json={"event": start_event()})

    response = api.get(f"/sessions/{session_id}/recording/review")

    assert response.status_code == 200
    assert response.json()["event_count"] == 1


def test_recording_regression_api_endpoint_returns_result(tmp_path: Path) -> None:
    api = TestClient(create_app())
    session_id = api.post(
        "/sessions",
        json={
            "actor": 0,
            "engine": "mock",
            "recording": {"enabled": True, "directory": str(tmp_path)},
        },
    ).json()["session_id"]
    api.post(f"/sessions/{session_id}/events", json={"event": start_event()})

    response = api.get(f"/sessions/{session_id}/recording/regression")

    assert response.status_code == 200
    assert response.json()["passed"] is True
