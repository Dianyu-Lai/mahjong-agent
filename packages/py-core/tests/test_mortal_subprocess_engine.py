import sys
from pathlib import Path

from mahjong_agent.api.session_manager import SessionManager
from mahjong_agent.engines import (
    EXTERNAL_ENGINE_ENV,
    MortalSubprocessConfig,
    MortalSubprocessEngine,
    build_decision_engine,
    build_engine_request,
)
from mahjong_agent.engines.base import EngineAdapter, engine_result_to_dict
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.review import generate_recording_review, run_recording_regression
from mahjong_agent.review.qa import run_golden_suite
from mahjong_agent.state.table_state import TableState


FIXTURE = Path(__file__).parent / "fixtures" / "engines" / "mock_mortal_process.py"


def command(mode: str, *extra: str) -> list[str]:
    return [sys.executable, str(FIXTURE), "--mode", mode, *extra]


def table_with_hand() -> TableState:
    table = TableState()
    table.update(
        MjaiEvent.from_dict(
            {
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
        )
    )
    return table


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


def request(request_id: str = "req-1"):
    return build_engine_request(table_with_hand(), actor=0, request_id=request_id)


def test_subprocess_adapter_implements_engine_adapter_contract() -> None:
    engine: EngineAdapter = MortalSubprocessEngine(
        MortalSubprocessConfig(command=command("ok"), timeout_s=1.0)
    )
    try:
        result = engine.analyze(request())
    finally:
        engine.close()

    assert result.ok is True


def test_ok_mock_subprocess_returns_engine_result() -> None:
    engine = MortalSubprocessEngine(MortalSubprocessConfig(command=command("ok"), timeout_s=1.0))
    try:
        result = engine.analyze(request("stable-req"))
    finally:
        engine.close()

    assert result.ok is True
    assert result.request_id == "stable-req"
    assert result.diagnostics.status == "ok"
    assert result.decision is not None
    assert result.decision.recommended_action is not None
    assert result.decision.recommended_action.tile == "4m"


def test_full_engine_result_response_is_parsed() -> None:
    engine = MortalSubprocessEngine(
        MortalSubprocessConfig(command=command("full"), timeout_s=1.0)
    )
    try:
        result = engine.analyze(request("full-req"))
    finally:
        engine.close()

    assert result.ok is True
    assert result.decision is not None
    assert result.decision.engine_name == "mock-mortal-process"
    assert result.decision.engine_version == "fixture"
    assert result.decision.candidates[0].action_type == "dahai"
    assert result.decision.candidates[0].tile == "4m"


def test_missing_executable_maps_to_unavailable() -> None:
    engine = MortalSubprocessEngine(
        MortalSubprocessConfig(command=["definitely_missing_mortal_binary_xyz"], timeout_s=0.2)
    )

    result = engine.analyze(request())

    assert result.ok is False
    assert result.diagnostics.status == "unavailable"
    assert result.diagnostics.errors


def test_malformed_output_maps_to_engine_error() -> None:
    engine = MortalSubprocessEngine(
        MortalSubprocessConfig(command=command("malformed"), timeout_s=1.0)
    )
    try:
        result = engine.analyze(request())
    finally:
        engine.close()

    assert result.ok is False
    assert result.diagnostics.status == "engine_error"
    assert "valid JSON" in result.diagnostics.errors[0]


def test_timeout_maps_to_timeout() -> None:
    engine = MortalSubprocessEngine(
        MortalSubprocessConfig(
            command=command("sleep", "--sleep-seconds", "2.0"),
            timeout_s=0.1,
        )
    )
    try:
        result = engine.analyze(request())
    finally:
        engine.close()

    assert result.ok is False
    assert result.diagnostics.status == "timeout"


def test_process_exit_before_response_maps_to_engine_error() -> None:
    engine = MortalSubprocessEngine(
        MortalSubprocessConfig(command=command("exit"), timeout_s=1.0)
    )
    try:
        result = engine.analyze(request())
    finally:
        engine.close()

    assert result.ok is False
    assert result.diagnostics.status == "engine_error"


def test_adapter_handles_two_sequential_requests() -> None:
    engine = MortalSubprocessEngine(MortalSubprocessConfig(command=command("ok"), timeout_s=1.0))
    try:
        first = engine.analyze(request("req-1"))
        second = engine.analyze(request("req-2"))
    finally:
        engine.close()

    assert first.ok is True
    assert second.ok is True
    assert second.request_id == "req-2"


def test_close_terminates_subprocess() -> None:
    engine = MortalSubprocessEngine(MortalSubprocessConfig(command=command("ok"), timeout_s=1.0))
    engine.start()

    assert engine.is_running() is True
    engine.close()

    assert engine.is_running() is False


def test_engine_factory_constructs_subprocess_engine(monkeypatch) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")

    engine = build_decision_engine(
        {
            "kind": "mortal_subprocess",
            "command": command("ok"),
            "timeout_s": 1.0,
        }
    )

    assert isinstance(engine, MortalSubprocessEngine)
    engine.close()


def test_result_serialization_is_json_compatible() -> None:
    engine = MortalSubprocessEngine(MortalSubprocessConfig(command=command("ok"), timeout_s=1.0))
    try:
        data = engine_result_to_dict(engine.analyze(request()))
    finally:
        engine.close()

    assert data["ok"] is True
    assert data["diagnostics"]["status"] == "ok"


def test_review_and_regression_consume_subprocess_engine_result(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    manager = SessionManager()
    session_id = manager.create_session(
        actor=0,
        engine={
            "kind": "mortal_subprocess",
            "command": command("ok"),
            "timeout_s": 1.0,
        },
        recording={"enabled": True, "directory": str(tmp_path)},
    )
    try:
        manager.apply_raw_event(session_id, start_event())
        recording_dir = Path(manager.recording_info(session_id)["path"])
    finally:
        manager.delete_session(session_id)

    review = generate_recording_review(recording_dir).to_dict()
    regression = run_recording_regression(recording_dir).to_dict()

    assert review["engine_decisions"]["usable_count"] == 1
    assert regression["passed"] is True


def test_golden_qa_still_passes(tmp_path: Path) -> None:
    report = run_golden_suite(work_dir=tmp_path).to_dict()

    assert report["ok"] is True
