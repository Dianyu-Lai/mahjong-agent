import json
from pathlib import Path

from mahjong_agent.agent.realtime_agent import RealtimeAgent
from mahjong_agent.engines.mock_engine import MockDecisionEngine
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.replay.agent_analyze import analyze_replay_with_agent
from mahjong_agent.replay.runner import load_mjai_jsonl
from mahjong_agent.services.session_service import (
    MahjongSession,
    SessionStepResult,
    run_session_events,
    session_step_result_to_dict,
)
from mahjong_agent.state.table_state import INITIAL_WALL_REMAINING, TableState


def start_event() -> MjaiEvent:
    return MjaiEvent.from_dict(
        {
            "type": "start_kyoku",
            "bakaze": "E",
            "kyoku": 1,
            "oya": 0,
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
        }
    )


def write_jsonl(path: Path, lines: list[str]) -> Path:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def replay_path(tmp_path: Path) -> Path:
    return write_jsonl(
        tmp_path / "events.jsonl",
        [
            (
                '{"type":"start_kyoku","bakaze":"E","kyoku":1,"oya":0,'
                '"tehais":[["4m","5m","1p","2p","3p","5p","5p",'
                '"1s","2s","3s","E","E","E"],[],[],[]]}'
            ),
            '{"type":"tsumo","actor":0,"pai":"3m"}',
        ],
    )


def test_session_initializes_with_fresh_table_state() -> None:
    session = MahjongSession()

    assert isinstance(session.table, TableState)
    assert session.table.wall_remaining == INITIAL_WALL_REMAINING
    assert session.event_index == 0
    assert session.event_history == []


def test_apply_event_updates_event_index() -> None:
    session = MahjongSession()

    result = session.apply_event(start_event())

    assert result.event_index == 0
    assert session.event_index == 1


def test_apply_event_appends_to_event_history() -> None:
    session = MahjongSession()
    event = start_event()

    session.apply_event(event)

    assert session.event_history == [event]


def test_apply_event_returns_session_step_result() -> None:
    result = MahjongSession().apply_event(start_event())

    assert isinstance(result, SessionStepResult)
    assert result.event_type == "start_kyoku"


def test_apply_raw_event_parses_raw_dicts() -> None:
    result = MahjongSession().apply_raw_event(
        {
            "type": "start_kyoku",
            "bakaze": "E",
            "kyoku": 1,
            "oya": 0,
            "tehais": [[], [], [], []],
        }
    )

    assert result.event_type == "start_kyoku"


def test_session_runs_agent_analysis_when_possible() -> None:
    result = MahjongSession().apply_event(start_event())

    assert result.agent_analysis is not None
    assert result.agent_analysis.rule_analysis.shanten.best == 0


def test_session_works_with_mock_decision_engine() -> None:
    session = MahjongSession(agent=RealtimeAgent(engine=MockDecisionEngine()))

    result = session.apply_event(start_event())

    assert result.agent_analysis is not None
    assert result.agent_analysis.engine_decision is not None
    assert result.agent_analysis.recommended_action is not None


def test_session_works_with_no_engine() -> None:
    session = MahjongSession(agent=RealtimeAgent(engine=None))

    result = session.apply_event(start_event())

    assert result.agent_analysis is not None
    assert result.agent_analysis.engine_decision is None
    assert result.agent_analysis.recommended_action is None


def test_validation_issues_are_included_in_results() -> None:
    session = MahjongSession()
    session.apply_event(start_event())
    result = None
    for _ in range(5):
        result = session.apply_raw_event({"type": "dora", "dora_marker": "1m"})

    assert result is not None
    assert any(
        issue.code == "visible_tile_count_exceeded"
        for issue in result.validation_issues
    )


def test_analysis_errors_do_not_crash_the_session() -> None:
    session = MahjongSession(actor=9)

    result = session.apply_event(start_event())

    assert result.agent_analysis is None
    assert result.analysis_error == "invalid_actor: 9"
    assert session.event_index == 1


def test_reset_clears_state_and_history() -> None:
    session = MahjongSession()
    session.apply_event(start_event())

    session.reset()

    assert session.event_index == 0
    assert session.event_history == []
    assert session.table.last_event is None


def test_snapshot_returns_json_serializable_data() -> None:
    session = MahjongSession(agent=RealtimeAgent(engine=MockDecisionEngine()))
    session.apply_event(start_event())

    snapshot = session.snapshot()

    assert snapshot["event_count"] == 1
    assert snapshot["table"]["players"][0]["hand"]
    json.dumps(snapshot)


def test_session_step_result_serialization_is_json_compatible() -> None:
    result = MahjongSession(agent=RealtimeAgent(engine=MockDecisionEngine())).apply_event(
        start_event()
    )

    data = session_step_result_to_dict(result)

    assert data["event_index"] == 0
    assert data["agent_analysis"]["recommended_action"]["action_type"] == "dahai"
    json.dumps(data)


def test_run_session_events_returns_one_result_per_event(tmp_path: Path) -> None:
    events = load_mjai_jsonl(replay_path(tmp_path))

    results = run_session_events(events, agent=RealtimeAgent(engine=MockDecisionEngine()))

    assert len(results) == len(events)
    assert all(isinstance(result, SessionStepResult) for result in results)


def test_existing_replay_agent_analysis_still_works(tmp_path: Path) -> None:
    records = analyze_replay_with_agent(
        load_mjai_jsonl(replay_path(tmp_path)),
        RealtimeAgent(engine=MockDecisionEngine()),
        actor=0,
    )

    assert records[0]["agent_analysis"]["actor"] == 0
