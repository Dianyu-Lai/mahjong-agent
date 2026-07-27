import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mahjong_agent.api.app import create_app
from mahjong_agent.api.session_manager import SessionManager
from mahjong_agent.engines.config import EXTERNAL_ENGINE_ENV
from mahjong_agent.recording.recording_cli import main as recording_cli_main
from mahjong_agent.replay.runner import load_mjai_jsonl


BOT_DIR = Path(__file__).parent / "fixtures" / "mjai_bots"


def bot_command(name: str) -> list[str]:
    return [sys.executable, str(BOT_DIR / name)]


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
            [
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


def api_client() -> TestClient:
    return TestClient(create_app())


def test_session_recording_disabled_by_default() -> None:
    manager = SessionManager()
    session_id = manager.create_session(actor=0, engine="mock")

    data = manager.describe_session(session_id)

    assert data["recording"] is None


def test_recording_enabled_creates_manifest_events_and_steps(tmp_path: Path) -> None:
    manager = SessionManager()
    session_id = manager.create_session(
        actor=0,
        engine="mock",
        recording={"enabled": True, "directory": str(tmp_path)},
    )

    response = manager.apply_raw_event(session_id, start_event())
    info = manager.recording_info(session_id)
    recording_dir = Path(info["path"])

    assert response["recording"]["event_count"] == 1
    assert (recording_dir / "manifest.json").exists()
    assert (recording_dir / "events.jsonl").exists()
    assert (recording_dir / "steps.jsonl").exists()
    assert json.loads((recording_dir / "manifest.json").read_text())["step_count"] == 1


def test_recording_writes_event_line_and_replay_loader_can_read_it(
    tmp_path: Path,
) -> None:
    manager = SessionManager()
    session_id = manager.create_session(
        actor=0,
        engine="mock",
        recording={"enabled": True, "directory": str(tmp_path)},
    )
    manager.apply_raw_event(session_id, start_event())

    events_path = Path(manager.recording_info(session_id)["events_path"])
    lines = events_path.read_text(encoding="utf-8").splitlines()
    events = load_mjai_jsonl(events_path)

    assert len(lines) == 1
    assert json.loads(lines[0])["type"] == "start_kyoku"
    assert len(events) == 1
    assert events[0].type == "start_kyoku"


def test_recording_step_includes_engine_validation(tmp_path: Path) -> None:
    manager = SessionManager()
    session_id = manager.create_session(
        actor=0,
        engine="mock",
        recording={"enabled": True, "directory": str(tmp_path)},
    )
    manager.apply_raw_event(session_id, start_event())

    steps = Path(manager.recording_info(session_id)["steps_path"]).read_text(
        encoding="utf-8"
    ).splitlines()
    step = json.loads(steps[0])

    assert step["sequence"] == 1
    assert step["result"]["agent_analysis"]["engine_validation"]["status"] == "valid"
    assert step["engine_validation"]["status"] == "valid"
    assert step["view"]["summary"].startswith("event=start_kyoku")


def test_recording_with_none_engine_records_null_engine_validation(
    tmp_path: Path,
) -> None:
    manager = SessionManager()
    session_id = manager.create_session(
        actor=0,
        engine="none",
        recording={"enabled": True, "directory": str(tmp_path)},
    )
    manager.apply_raw_event(session_id, start_event())

    step = json.loads(manager.recording_steps_text(session_id).splitlines()[0])

    assert step["result"]["agent_analysis"]["engine_decision"] is None
    assert step["engine_validation"] is None


def test_recording_invalid_external_engine_diagnostics(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    manager = SessionManager()
    session_id = manager.create_session(
        actor=0,
        engine={
            "kind": "mjai-process",
            "command": bot_command("illegal_discard_bot.py"),
            "timeout_seconds": 1.0,
        },
        recording={"enabled": True, "directory": str(tmp_path)},
    )
    manager.apply_raw_event(session_id, start_event())

    step = json.loads(manager.recording_steps_text(session_id).splitlines()[0])

    assert step["engine_validation"]["status"] == "illegal"
    assert step["engine_validation"]["issues"][0]["code"] == "tile_not_in_hand"


def test_replay_next_records_applied_events_and_steps(tmp_path: Path) -> None:
    manager = SessionManager()
    session_id = manager.create_session(
        actor=0,
        engine="mock",
        recording={"enabled": True, "directory": str(tmp_path)},
    )
    manager.load_replay(session_id, "examples/simple_round.jsonl")

    response = manager.apply_next_replay_event(session_id)

    assert response["event_type"] == "start_kyoku"
    assert manager.recording_info(session_id)["event_count"] == 1
    assert len(manager.recording_events_text(session_id).splitlines()) == 1
    assert len(manager.recording_steps_text(session_id).splitlines()) == 1


def test_reset_finalizes_recording_deterministically(tmp_path: Path) -> None:
    manager = SessionManager()
    session_id = manager.create_session(
        actor=0,
        engine="mock",
        recording={"enabled": True, "directory": str(tmp_path)},
    )
    manager.apply_raw_event(session_id, start_event())

    response = manager.reset_session(session_id)

    assert response["recording"]["active"] is False
    assert response["recording"]["ended_at"] is not None
    assert response["snapshot"]["event_count"] == 0


def test_delete_finalizes_recording_safely(tmp_path: Path) -> None:
    manager = SessionManager()
    session_id = manager.create_session(
        actor=0,
        engine="mock",
        recording={"enabled": True, "directory": str(tmp_path)},
    )
    manager.apply_raw_event(session_id, start_event())
    info = manager.recording_info(session_id)

    deleted = manager.delete_session(session_id)
    manifest = json.loads(Path(info["manifest_path"]).read_text(encoding="utf-8"))

    assert deleted is True
    assert manifest["ended_at"] is not None


def test_recording_export_api_returns_events_and_steps_jsonl(tmp_path: Path) -> None:
    api = api_client()
    session_id = api.post(
        "/sessions",
        json={
            "actor": 0,
            "engine": "mock",
            "recording": {"enabled": True, "directory": str(tmp_path)},
        },
    ).json()["session_id"]
    api.post(f"/sessions/{session_id}/events", json={"event": start_event()})

    events = api.get(f"/sessions/{session_id}/recording/events")
    steps = api.get(f"/sessions/{session_id}/recording/steps")

    assert events.status_code == 200
    assert json.loads(events.text.splitlines()[0])["type"] == "start_kyoku"
    assert steps.status_code == 200
    assert json.loads(steps.text.splitlines()[0])["engine_validation"]["status"] == "valid"


def test_recording_decision_points_api_returns_index(tmp_path: Path) -> None:
    api = api_client()
    session_id = api.post(
        "/sessions",
        json={
            "actor": 0,
            "engine": "mock",
            "recording": {"enabled": True, "directory": str(tmp_path)},
        },
    ).json()["session_id"]
    api.post(f"/sessions/{session_id}/events", json={"event": start_event()})

    response = api.get(f"/sessions/{session_id}/recording/decision-points")
    data = response.json()

    assert response.status_code == 200
    assert data["schema"] == "decision_point_index_v2"
    assert data["summary"]["point_count"] == 1
    assert data["summary"]["usable_count"] == 1
    assert data["decision_points"][0]["event_type"] == "start_kyoku"
    assert data["decision_points"][0]["has_usable_recommendation"] is True


def test_recording_cli_inspects_and_exports_artifacts(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    manager = SessionManager()
    session_id = manager.create_session(
        actor=0,
        engine="mock",
        recording={"enabled": True, "directory": str(tmp_path)},
    )
    manager.apply_raw_event(session_id, start_event())
    recording_dir = manager.recording_info(session_id)["path"]

    assert recording_cli_main(["inspect", recording_dir]) == 0
    manifest = json.loads(capsys.readouterr().out)
    assert manifest["event_count"] == 1

    assert recording_cli_main(["export-events", recording_dir]) == 0
    assert json.loads(capsys.readouterr().out.splitlines()[0])["type"] == "start_kyoku"

    assert recording_cli_main(["export-steps", recording_dir]) == 0
    step = json.loads(capsys.readouterr().out.splitlines()[0])
    assert step["engine_validation"]["status"] == "valid"


def test_recording_api_disabled_returns_clear_error() -> None:
    api = api_client()
    session_id = api.post("/sessions", json={"actor": 0, "engine": "mock"}).json()[
        "session_id"
    ]

    response = api.get(f"/sessions/{session_id}/recording")

    assert response.status_code == 404
    assert "Recording is not enabled" in response.json()["detail"]


def test_recording_decision_points_api_disabled_returns_clear_error() -> None:
    api = api_client()
    session_id = api.post("/sessions", json={"actor": 0, "engine": "mock"}).json()[
        "session_id"
    ]

    response = api.get(f"/sessions/{session_id}/recording/decision-points")

    assert response.status_code == 404
    assert "Recording is not enabled" in response.json()["detail"]


def test_websocket_remains_compatible_with_recording(tmp_path: Path) -> None:
    api = api_client()
    session_id = api.post(
        "/sessions",
        json={
            "actor": 0,
            "engine": "mock",
            "recording": {"enabled": True, "directory": str(tmp_path)},
        },
    ).json()["session_id"]

    with api.websocket_connect(f"/sessions/{session_id}/ws") as websocket:
        websocket.receive_json()
        response = api.post(f"/sessions/{session_id}/events", json={"event": start_event()})
        message = websocket.receive_json()

    assert response.status_code == 200
    assert message["type"] == "session_step"
    assert message["data"]["recording"]["event_count"] == 1
