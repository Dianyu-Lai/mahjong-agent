import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mahjong_agent.api.app import create_app
from mahjong_agent.api.session_manager import SessionManager
from mahjong_agent.engines.config import (
    EXTERNAL_ENGINE_ENV,
    EngineConfigError,
    build_decision_engine,
    normalize_engine_config,
)
from mahjong_agent.engines.mjai_process import MjaiBotDecisionEngine
from mahjong_agent.engines.mock_engine import MockDecisionEngine
from mahjong_agent.engines.mortal_client import MortalClient
from mahjong_agent.services.session_service import MahjongSession


BOT_DIR = Path(__file__).parent / "fixtures" / "mjai_bots"


def bot_command(name: str) -> list[str]:
    return [sys.executable, str(BOT_DIR / name)]


def api_client() -> TestClient:
    return TestClient(create_app())


def start_kyoku_payload() -> dict:
    return {
        "event": {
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
    }


def test_engine_config_factory_creates_mock_engine() -> None:
    engine = build_decision_engine({"kind": "mock"})

    assert isinstance(engine, MockDecisionEngine)


def test_engine_config_factory_returns_none_engine() -> None:
    assert build_decision_engine({"kind": "none"}) is None


def test_trained_policy_config_requires_checkpoint_and_exposes_runtime() -> None:
    config = normalize_engine_config(
        {
            "kind": "trained-policy",
            "checkpoint": "artifacts/training/t1/model.pth",
            "device": "cuda",
            "top_k": 6,
        }
    )

    assert config.summary() == {
        "kind": "trained-policy",
        "configured": True,
        "checkpoint": "artifacts/training/t1/model.pth",
        "device": "cuda",
        "top_k": 6,
    }
    with pytest.raises(EngineConfigError, match="requires checkpoint"):
        build_decision_engine({"kind": "trained-policy"})


def test_engine_config_factory_creates_mjai_process_engine() -> None:
    engine = build_decision_engine(
        {"kind": "mjai-process", "command": bot_command("discard_bot.py")},
        allow_external=True,
    )

    assert isinstance(engine, MjaiBotDecisionEngine)


def test_engine_config_factory_creates_persistent_mjai_process_engine() -> None:
    engine = build_decision_engine(
        {
            "kind": "mjai-process",
            "command": bot_command("persistent_discard_bot.py"),
            "lifecycle": "persistent",
        },
        allow_external=True,
    )

    assert isinstance(engine, MjaiBotDecisionEngine)
    assert engine.status_summary()["lifecycle"] == "persistent"


def test_mortal_config_creates_mortal_client_when_enabled() -> None:
    engine = build_decision_engine(
        {"kind": "mortal", "command": bot_command("discard_bot.py")},
        allow_external=True,
    )

    assert isinstance(engine, MortalClient)


def test_process_engine_missing_command_is_clear_config_error() -> None:
    with pytest.raises(EngineConfigError, match="requires a non-empty command"):
        build_decision_engine({"kind": "mjai-process"}, allow_external=True)


def test_invalid_engine_kind_is_clear_config_error() -> None:
    with pytest.raises(EngineConfigError, match="Unsupported engine kind"):
        build_decision_engine({"kind": "not-real"})


def test_invalid_engine_lifecycle_is_clear_config_error() -> None:
    with pytest.raises(EngineConfigError, match="Unsupported engine lifecycle"):
        build_decision_engine(
            {
                "kind": "mjai-process",
                "command": bot_command("discard_bot.py"),
                "lifecycle": "forever",
            },
            allow_external=True,
        )


def test_normalize_engine_config_accepts_command_string() -> None:
    config = normalize_engine_config(
        {"kind": "mjai-process", "command": "python fake_bot.py"}
    )

    assert config.command == ("python", "fake_bot.py")


def test_existing_api_session_create_request_remains_compatible() -> None:
    response = api_client().post("/sessions", json={"actor": 0, "engine": "mock"})

    data = response.json()
    assert response.status_code == 200
    assert data["session_id"]
    assert data["engine"] == "mock"
    assert data["engine_info"] == {"kind": "mock"}


def test_api_create_session_with_mock_config_object_works() -> None:
    response = api_client().post(
        "/sessions",
        json={"actor": 0, "engine": {"kind": "mock"}},
    )

    assert response.status_code == 200
    assert response.json()["engine_info"] == {"kind": "mock"}


def test_api_create_session_with_none_config_object_works() -> None:
    response = api_client().post(
        "/sessions",
        json={"actor": 0, "engine": {"kind": "none"}},
    )

    data = response.json()
    assert response.status_code == 200
    assert data["engine"] == "none"
    assert data["engine_info"] == {"kind": "none"}


def test_api_rejects_external_engine_without_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(EXTERNAL_ENGINE_ENV, raising=False)

    response = api_client().post(
        "/sessions",
        json={
            "actor": 0,
            "engine": {
                "kind": "mjai-process",
                "command": bot_command("discard_bot.py"),
            },
        },
    )

    assert response.status_code == 400
    assert EXTERNAL_ENGINE_ENV in response.json()["detail"]


def test_api_rejects_persistent_external_engine_without_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(EXTERNAL_ENGINE_ENV, raising=False)

    response = api_client().post(
        "/sessions",
        json={
            "actor": 0,
            "engine": {
                "kind": "mjai-process",
                "command": bot_command("persistent_discard_bot.py"),
                "lifecycle": "persistent",
            },
        },
    )

    assert response.status_code == 400
    assert EXTERNAL_ENGINE_ENV in response.json()["detail"]


def test_api_accepts_external_engine_when_env_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")

    response = api_client().post(
        "/sessions",
        json={
            "actor": 0,
            "engine": {
                "kind": "mjai-process",
                "command": bot_command("discard_bot.py"),
                "timeout_seconds": 1.0,
            },
        },
    )

    data = response.json()
    assert response.status_code == 200
    assert data["engine"] == "mjai-process"
    assert data["engine_info"]["kind"] == "mjai-process"
    assert data["engine_info"]["configured"] is True
    assert data["engine_info"]["lifecycle"] == "one-shot"


def test_api_external_engine_session_calls_fake_bot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    api = api_client()
    session_id = api.post(
        "/sessions",
        json={
            "actor": 0,
            "engine": {
                "kind": "mjai-process",
                "command": bot_command("discard_bot.py"),
                "timeout_seconds": 1.0,
            },
        },
    ).json()["session_id"]

    response = api.post(f"/sessions/{session_id}/events", json=start_kyoku_payload())

    data = response.json()
    assert response.status_code == 200
    assert data["agent_analysis"]["engine_decision"]["candidates"][0]["tile"] == "5m"
    assert data["agent_analysis"]["engine_validation"]["status"] == "valid"


def test_api_external_engine_invalid_decision_keeps_rule_analysis(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    api = api_client()
    session_id = api.post(
        "/sessions",
        json={
            "actor": 0,
            "engine": {
                "kind": "mjai-process",
                "command": bot_command("illegal_discard_bot.py"),
                "timeout_seconds": 1.0,
            },
        },
    ).json()["session_id"]

    response = api.post(f"/sessions/{session_id}/events", json=start_kyoku_payload())

    data = response.json()
    assert response.status_code == 200
    assert data["analysis_error"] is None
    assert data["agent_analysis"]["rule_analysis"]["actor"] == 0
    assert data["agent_analysis"]["recommended_action"] is None
    assert data["agent_analysis"]["engine_validation"]["status"] == "illegal"
    assert (
        data["agent_analysis"]["engine_validation"]["issues"][0]["code"]
        == "tile_not_in_hand"
    )
    assert data["view"]["agent_analysis"]["engine_validation"]["status"] == "illegal"


def test_api_accepts_persistent_external_engine_when_env_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    api = api_client()
    session_id = api.post(
        "/sessions",
        json={
            "actor": 0,
            "engine": {
                "kind": "mjai-process",
                "command": bot_command("persistent_counting_bot.py"),
                "timeout_seconds": 1.0,
                "lifecycle": "persistent",
            },
        },
    ).json()["session_id"]

    first = api.post(f"/sessions/{session_id}/events", json=start_kyoku_payload()).json()
    second = api.post(
        f"/sessions/{session_id}/events",
        json={"event": {"type": "tsumo", "actor": 0, "pai": "6m"}},
    ).json()
    snapshot = api.get(f"/sessions/{session_id}").json()

    assert first["agent_analysis"]["engine_decision"]["raw"]["reaction"]["count"] == 1
    assert second["agent_analysis"]["engine_decision"]["raw"]["reaction"]["count"] == 2
    assert snapshot["engine_info"]["lifecycle"] == "persistent"
    assert snapshot["engine_info"]["status"] == "running"


def test_persistent_invalid_bot_does_not_crash_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    api = api_client()
    session_id = api.post(
        "/sessions",
        json={
            "actor": 0,
            "engine": {
                "kind": "mjai-process",
                "command": bot_command("persistent_illegal_discard_bot.py"),
                "timeout_seconds": 1.0,
                "lifecycle": "persistent",
            },
        },
    ).json()["session_id"]

    response = api.post(f"/sessions/{session_id}/events", json=start_kyoku_payload())
    snapshot = api.get(f"/sessions/{session_id}").json()

    data = response.json()
    assert response.status_code == 200
    assert data["agent_analysis"]["rule_analysis"]["actor"] == 0
    assert data["agent_analysis"]["recommended_action"] is None
    assert data["agent_analysis"]["engine_validation"]["status"] == "illegal"
    assert snapshot["engine_info"]["status"] == "running"


def test_session_manager_delete_closes_persistent_engine(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    manager = SessionManager()
    session_id = manager.create_session(
        actor=0,
        engine={
            "kind": "mjai-process",
            "command": bot_command("persistent_counting_bot.py"),
            "timeout_seconds": 1.0,
            "lifecycle": "persistent",
        },
    )
    session = manager.get_session(session_id)
    session.apply_raw_event(start_kyoku_payload()["event"])

    deleted = manager.delete_session(session_id)

    assert deleted is True
    assert session.engine_status()["status"] == "closed"


def test_websocket_remains_compatible_with_configured_engine(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    api = api_client()
    session_id = api.post(
        "/sessions",
        json={
            "actor": 0,
            "engine": {
                "kind": "mjai-process",
                "command": bot_command("discard_bot.py"),
                "timeout_seconds": 1.0,
            },
        },
    ).json()["session_id"]

    with api.websocket_connect(f"/sessions/{session_id}/ws") as websocket:
        snapshot = websocket.receive_json()
        response = api.post(f"/sessions/{session_id}/events", json=start_kyoku_payload())
        pushed = websocket.receive_json()

    assert snapshot["type"] == "session_snapshot"
    assert response.status_code == 200
    assert pushed["type"] == "session_step"
    assert pushed["data"]["agent_analysis"]["engine_decision"]["candidates"][0]["tile"] == "5m"
    assert pushed["data"]["agent_analysis"]["engine_validation"]["status"] == "valid"


def test_websocket_push_includes_invalid_engine_validation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    api = api_client()
    session_id = api.post(
        "/sessions",
        json={
            "actor": 0,
            "engine": {
                "kind": "mjai-process",
                "command": bot_command("unsupported_action_bot.py"),
                "timeout_seconds": 1.0,
            },
        },
    ).json()["session_id"]

    with api.websocket_connect(f"/sessions/{session_id}/ws") as websocket:
        websocket.receive_json()
        response = api.post(f"/sessions/{session_id}/events", json=start_kyoku_payload())
        pushed = websocket.receive_json()

    assert response.status_code == 200
    assert pushed["type"] == "session_step"
    assert pushed["data"]["agent_analysis"]["recommended_action"] is None
    assert (
        pushed["data"]["agent_analysis"]["engine_validation"]["status"]
        == "unsupported"
    )


def test_websocket_remains_compatible_with_persistent_engine(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    api = api_client()
    session_id = api.post(
        "/sessions",
        json={
            "actor": 0,
            "engine": {
                "kind": "mjai-process",
                "command": bot_command("persistent_counting_bot.py"),
                "timeout_seconds": 1.0,
                "lifecycle": "persistent",
            },
        },
    ).json()["session_id"]

    with api.websocket_connect(f"/sessions/{session_id}/ws") as websocket:
        snapshot = websocket.receive_json()
        response = api.post(f"/sessions/{session_id}/events", json=start_kyoku_payload())
        pushed = websocket.receive_json()

    assert snapshot["type"] == "session_snapshot"
    assert snapshot["data"]["engine_info"]["lifecycle"] == "persistent"
    assert response.status_code == 200
    assert pushed["type"] == "session_step"
    assert pushed["data"]["agent_analysis"]["engine_decision"]["raw"]["reaction"]["count"] == 1


def test_mock_engine_behavior_remains_unchanged() -> None:
    session = MahjongSession()
    session.apply_raw_event(start_kyoku_payload()["event"])
    engine = build_decision_engine({"kind": "mock"})

    assert engine is not None
    decision = engine.predict(session.table, actor=0)
    assert decision.candidates[0].source == "mock"


def test_mortal_client_default_remains_safe_and_does_not_launch() -> None:
    session = MahjongSession()
    session.apply_raw_event(start_kyoku_payload()["event"])

    with pytest.raises(NotImplementedError, match="external command"):
        MortalClient().predict(session.table, actor=0)
