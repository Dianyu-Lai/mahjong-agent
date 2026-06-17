from __future__ import annotations

import sys
from pathlib import Path

from mahjong_agent.api.session_manager import SessionManager
from mahjong_agent.engines import (
    EXTERNAL_ENGINE_ENV,
    MockDecisionEngine,
    UnavailableDecisionEngine,
    build_engine_request,
    engine_result_to_dict,
)
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.review import (
    normalize_engine_result_snapshot,
    normalize_recording_engine_snapshots,
    run_engine_snapshot_fixture_suite,
)
from mahjong_agent.review.diff import diff_recording_dirs
from mahjong_agent.review.qa import run_golden_suite
from mahjong_agent.review.recording_review import generate_recording_review
from mahjong_agent.review.regression import run_recording_regression
from mahjong_agent.state.table_state import TableState


FIXTURE = Path(__file__).parent / "fixtures" / "engines" / "mock_mortal_process.py"


def command(mode: str) -> list[str]:
    return [sys.executable, str(FIXTURE), "--mode", mode]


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


def table_with_hand() -> TableState:
    table = TableState()
    table.update(MjaiEvent.from_dict(start_event()))
    return table


def request(request_id: str = "snapshot-req"):
    return build_engine_request(table_with_hand(), actor=0, request_id=request_id)


def create_recording(tmp_path: Path, engine: str | dict = "mock") -> Path:
    manager = SessionManager()
    session_id = manager.create_session(
        actor=0,
        engine=engine,
        recording={"enabled": True, "directory": str(tmp_path)},
    )
    try:
        manager.apply_raw_event(session_id, start_event())
        return Path(manager.recording_info(session_id)["path"])
    finally:
        manager.delete_session(session_id)


def test_engine_result_snapshot_is_deterministic_for_key_order() -> None:
    base = {
        "request_id": "req",
        "ok": True,
        "diagnostics": {"status": "ok", "latency_ms": 12.3456789},
        "decision": {
            "engine_name": "mock",
            "request_id": "req",
            "recommended_action": {
                "rank": 1,
                "score": 0.123456789,
                "action_type": "dahai",
                "tile": "4m",
                "tile_kind": 3,
                "raw": {"actor": 0},
            },
            "candidates": [],
            "raw": {"metadata": {"b": 2, "a": 1}},
            "diagnostics": {"status": "ok"},
        },
    }
    changed_order = {
        "decision": dict(reversed(list(base["decision"].items()))),
        "diagnostics": {"latency_ms": 99.0, "status": "ok"},
        "ok": True,
        "request_id": "req",
    }

    assert normalize_engine_result_snapshot(base) == normalize_engine_result_snapshot(
        changed_order
    )


def test_candidate_order_and_score_rounding_are_stable() -> None:
    snapshot = normalize_engine_result_snapshot(
        {
            "ok": True,
            "request_id": "req",
            "diagnostics": {"status": "warning", "warnings": ["z", "a"]},
            "decision": {
                "request_id": "req",
                "engine_name": "fixture",
                "candidates": [
                    {"action": {"type": "dahai", "pai": "5m"}, "score": 0.4},
                    {"action": {"type": "dahai", "pai": "4m"}, "score": 0.987654321},
                    {"action": {"type": "dahai", "pai": "1p"}, "score": 0.1, "rank": 1},
                ],
            },
        }
    )

    candidates = snapshot["decision"]["candidates"]

    assert [candidate["action"].get("tile") for candidate in candidates] == [
        "1p",
        "4m",
        "5m",
    ]
    assert candidates[1]["score"] == 0.987654
    assert snapshot["diagnostics"]["details"]["warnings"] == ["a", "z"]


def test_diagnostics_normalize_paths_pid_and_timing() -> None:
    snapshot = normalize_engine_result_snapshot(
        {
            "ok": False,
            "request_id": "req",
            "decision": None,
            "diagnostics": {
                "status": "engine_error",
                "errors": [
                    "failed at C:\\tmp\\mortal.exe pid=123 latency_ms=44.2"
                ],
                "details": {
                    "path": "C:\\tmp\\mortal.exe",
                    "pid": 123,
                    "latency_ms": 44.2,
                },
            },
        }
    )

    assert snapshot["diagnostics"]["message"] == (
        "failed at C:/tmp/mortal.exe pid=<pid> latency=<duration>"
    )
    assert snapshot["diagnostics"]["details"]["path"] == "C:/tmp/mortal.exe"
    assert snapshot["diagnostics"]["details"]["pid"] == "<pid>"
    assert "latency_ms" not in snapshot["diagnostics"]["details"]


def test_mock_and_unavailable_engine_snapshots() -> None:
    mock_snapshot = normalize_engine_result_snapshot(
        engine_result_to_dict(MockDecisionEngine().analyze(request("mock-req")))
    )
    unavailable_snapshot = normalize_engine_result_snapshot(
        engine_result_to_dict(
            UnavailableDecisionEngine("missing engine").analyze(request("missing-req"))
        )
    )

    assert mock_snapshot["decision"]["engine_name"] == "mock"
    assert mock_snapshot["decision"]["recommended_action"]["action"]["type"] == "dahai"
    assert unavailable_snapshot["ok"] is False
    assert unavailable_snapshot["diagnostics"]["status"] == "unavailable"


def test_recording_engine_snapshot_extracts_steps(tmp_path: Path) -> None:
    recording_dir = create_recording(tmp_path)

    snapshot = normalize_recording_engine_snapshots(recording_dir)

    assert snapshot["schema"] == "engine_decision_snapshot_v0"
    assert snapshot["summary"]["snapshot_count"] == 1
    assert snapshot["summary"]["engine_result_count"] == 1
    assert snapshot["snapshots"][0]["engine_validation"]["status"] == "valid"


def test_recording_engine_snapshot_handles_mortal_raw_fixture(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    recording_dir = create_recording(
        tmp_path,
        {
            "kind": "mortal_subprocess",
            "command": command("mortal_raw_bad_candidate"),
            "timeout_s": 1.0,
        },
    )

    snapshot = normalize_recording_engine_snapshots(recording_dir)
    engine_result = snapshot["snapshots"][0]["engine_result"]

    assert engine_result["diagnostics"]["status"] == "warning"
    assert engine_result["decision"]["engine_name"] == "mortal-subprocess"


def test_default_engine_snapshot_fixtures_pass() -> None:
    report = run_engine_snapshot_fixture_suite()

    assert report["ok"] is True
    assert report["failed_count"] == 0
    assert report["case_count"] >= 8


def test_review_regression_diff_and_golden_qa_are_unchanged(tmp_path: Path) -> None:
    recording_dir = create_recording(tmp_path)

    review = generate_recording_review(recording_dir).to_dict()
    regression = run_recording_regression(recording_dir).to_dict()
    diff = diff_recording_dirs(recording_dir, recording_dir).to_dict()
    golden = run_golden_suite(work_dir=tmp_path / "golden").to_dict()

    assert review["engine_decisions"]["usable_count"] == 1
    assert regression["passed"] is True
    assert diff["ok"] is True
    assert golden["ok"] is True
