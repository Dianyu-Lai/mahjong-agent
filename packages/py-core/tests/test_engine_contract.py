import json
from pathlib import Path

from mahjong_agent.api.session_manager import SessionManager
from mahjong_agent.engines import (
    MockDecisionEngine,
    UnavailableDecisionEngine,
    build_decision_engine,
    build_engine_request,
    engine_request_to_dict,
    engine_result_to_dict,
)
from mahjong_agent.engines.base import EngineRequest
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.review import generate_recording_review, run_recording_regression
from mahjong_agent.review.qa import run_golden_suite
from mahjong_agent.state.table_state import TableState


def tiles(tile_texts: list[str]) -> list[Tile]:
    return [Tile.from_mjai(tile_text) for tile_text in tile_texts]


def table_with_hand(hand: list[str]) -> TableState:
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
                "tehais": [hand, [], [], []],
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


def recording_with_engine(tmp_path: Path, engine: str | dict) -> Path:
    manager = SessionManager()
    session_id = manager.create_session(
        actor=0,
        engine=engine,
        recording={"enabled": True, "directory": str(tmp_path)},
    )
    manager.apply_raw_event(session_id, start_event())
    return Path(manager.recording_info(session_id)["path"])


def test_mock_engine_returns_ok_engine_result() -> None:
    request = build_engine_request(table_with_hand(["8p", "8p", "1m", "E"]), actor=0)

    result = MockDecisionEngine().analyze(request)

    assert result.ok is True
    assert result.diagnostics.status == "ok"
    assert result.decision is not None
    assert result.decision.engine_name == "mock"


def test_mock_engine_output_is_deterministic_for_same_request() -> None:
    request = build_engine_request(table_with_hand(["E", "1m", "8p", "1m"]), actor=0)
    engine = MockDecisionEngine()

    first = engine_result_to_dict(engine.analyze(request))
    second = engine_result_to_dict(engine.analyze(request))

    assert first == second


def test_mock_engine_candidates_are_ranked_deterministically() -> None:
    request = build_engine_request(table_with_hand(["E", "1m", "8p", "1m"]), actor=0)

    result = MockDecisionEngine().analyze(request)

    assert result.decision is not None
    assert [candidate.rank for candidate in result.decision.candidates] == [1, 2, 3]
    assert [candidate.tile for candidate in result.decision.candidates] == ["1m", "8p", "E"]


def test_unavailable_engine_returns_unavailable_diagnostics() -> None:
    request = build_engine_request(table_with_hand(["1m", "2m", "3m"]), actor=0)

    result = UnavailableDecisionEngine("fake missing engine").analyze(request)

    assert result.ok is False
    assert result.decision is None
    assert result.diagnostics.status == "unavailable"
    assert result.diagnostics.errors == ["fake missing engine"]


def test_engine_config_builds_unavailable_engine() -> None:
    engine = build_decision_engine({"kind": "unavailable"})

    assert isinstance(engine, UnavailableDecisionEngine)


def test_engine_serialization_is_json_compatible() -> None:
    request = build_engine_request(
        table_with_hand(["1m", "2m", "3m"]),
        actor=0,
        session_id="session-a",
        event_index=2,
        step_index=3,
    )
    result = MockDecisionEngine().analyze(request)

    json.dumps(engine_request_to_dict(request))
    json.dumps(engine_result_to_dict(result))


def test_empty_legal_actions_are_handled_clearly() -> None:
    request = EngineRequest(
        request_id="empty",
        actor=0,
        table_state={},
        legal_actions=[],
        context={},
    )

    result = MockDecisionEngine().analyze(request)

    assert result.ok is False
    assert result.diagnostics.status == "unsupported"
    assert result.diagnostics.errors


def test_review_and_regression_consume_successful_engine_result(tmp_path: Path) -> None:
    recording_dir = recording_with_engine(tmp_path, "mock")

    review = generate_recording_review(recording_dir).to_dict()
    regression = run_recording_regression(recording_dir).to_dict()

    assert review["engine_decisions"]["usable_count"] == 1
    assert regression["passed"] is True


def test_review_and_regression_consume_unavailable_engine_without_crashing(
    tmp_path: Path,
) -> None:
    recording_dir = recording_with_engine(tmp_path, "unavailable")

    review = generate_recording_review(recording_dir).to_dict()
    regression = run_recording_regression(recording_dir).to_dict()

    assert review["engine_decisions"]["unavailable_count"] == 1
    assert any(issue["code"] == "engine_validation_unavailable" for issue in review["issues"])
    assert regression["passed"] is True


def test_golden_qa_still_passes_with_engine_contract(tmp_path: Path) -> None:
    report = run_golden_suite(work_dir=tmp_path).to_dict()

    assert report["ok"] is True
