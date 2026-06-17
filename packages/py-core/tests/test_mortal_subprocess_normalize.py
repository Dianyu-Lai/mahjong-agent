from __future__ import annotations

import sys
from pathlib import Path

from mahjong_agent.api.session_manager import SessionManager
from mahjong_agent.engines import (
    EXTERNAL_ENGINE_ENV,
    MortalSubprocessConfig,
    MortalSubprocessEngine,
    build_engine_request,
)
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.review import generate_recording_review, run_recording_regression
from mahjong_agent.review.qa import run_golden_suite
from mahjong_agent.state.table_state import TableState


FIXTURE = Path(__file__).parent / "fixtures" / "engines" / "mock_mortal_process.py"


def command(mode: str) -> list[str]:
    return [sys.executable, str(FIXTURE), "--mode", mode]


def table_with_hand() -> TableState:
    table = TableState()
    table.update(MjaiEvent.from_dict(start_event()))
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


def request(request_id: str = "raw-req"):
    return build_engine_request(table_with_hand(), actor=0, request_id=request_id)


def analyze_fixture(mode: str, request_id: str = "raw-req"):
    engine = MortalSubprocessEngine(
        MortalSubprocessConfig(command=command(mode), timeout_s=1.0)
    )
    try:
        return engine.analyze(request(request_id))
    finally:
        engine.close()


def test_subprocess_accepts_mortal_raw_ok_response() -> None:
    result = analyze_fixture("mortal_raw_ok", "raw-ok")

    assert result.ok is True
    assert result.request_id == "raw-ok"
    assert result.diagnostics.status == "ok"
    assert result.decision is not None
    assert result.decision.recommended_action is not None
    assert result.decision.recommended_action.tile == "4m"
    assert result.decision.raw is not None
    assert result.decision.raw["engine_candidates"][0]["metadata"] == {
        "model": "fixture-mortal"
    }


def test_subprocess_accepts_raw_alias_response() -> None:
    result = analyze_fixture("mortal_raw_aliases", "raw-aliases")

    assert result.ok is True
    assert result.diagnostics.status == "ok"
    assert result.decision is not None
    assert result.decision.recommended_action is not None
    assert result.decision.recommended_action.tile == "4m"
    assert result.decision.confidence == 1.25


def test_subprocess_accepts_candidates_only_response() -> None:
    result = analyze_fixture("mortal_raw_candidates_only", "raw-candidates")

    assert result.ok is True
    assert result.decision is not None
    assert result.decision.recommended_action is not None
    assert result.decision.recommended_action.tile == "4m"


def test_subprocess_bad_candidate_is_structured_warning() -> None:
    result = analyze_fixture("mortal_raw_bad_candidate", "raw-bad")

    assert result.ok is True
    assert result.diagnostics.status == "warning"
    assert result.decision is not None
    assert any("duplicate candidate" in item for item in result.diagnostics.warnings)


def test_subprocess_nonfinite_score_is_structured_warning() -> None:
    result = analyze_fixture("mortal_raw_nonfinite_score", "raw-nonfinite")

    assert result.ok is True
    assert result.diagnostics.status == "warning"
    assert result.decision is not None
    assert result.decision.recommended_action is not None
    assert result.decision.recommended_action.score is None
    assert any("non-finite" in item for item in result.diagnostics.warnings)


def test_subprocess_empty_raw_response_is_invalid_response() -> None:
    result = analyze_fixture("mortal_raw_empty", "raw-empty")

    assert result.ok is False
    assert result.decision is None
    assert result.diagnostics.status == "invalid_response"
    assert result.diagnostics.errors


def test_review_and_regression_consume_normalized_raw_response(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    manager = SessionManager()
    session_id = manager.create_session(
        actor=0,
        engine={
            "kind": "mortal_subprocess",
            "command": command("mortal_raw_ok"),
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


def test_golden_qa_still_passes_with_normalizer(tmp_path: Path) -> None:
    report = run_golden_suite(work_dir=tmp_path).to_dict()

    assert report["ok"] is True
