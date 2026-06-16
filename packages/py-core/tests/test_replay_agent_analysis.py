from pathlib import Path

from mahjong_agent.agent.realtime_agent import RealtimeAgent
from mahjong_agent.engines.mock_engine import MockDecisionEngine
from mahjong_agent.replay.agent_analyze import analyze_replay_with_agent
from mahjong_agent.replay.analyze import analyze_replay_events
from mahjong_agent.replay.engine_analyze import analyze_replay_with_engine
from mahjong_agent.replay.runner import load_mjai_jsonl, replay_events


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
            '{"type":"dahai","actor":0,"pai":"3m"}',
        ],
    )


def test_analyze_replay_with_agent_returns_records(tmp_path: Path) -> None:
    records = analyze_replay_with_agent(
        load_mjai_jsonl(replay_path(tmp_path)),
        RealtimeAgent(engine=MockDecisionEngine()),
        actor=0,
    )

    assert records


def test_replay_agent_records_include_event_index_and_type(tmp_path: Path) -> None:
    records = analyze_replay_with_agent(
        load_mjai_jsonl(replay_path(tmp_path)),
        RealtimeAgent(engine=MockDecisionEngine()),
        actor=0,
    )

    assert records[0]["event_index"] == 0
    assert records[0]["event_type"] == "start_kyoku"


def test_replay_agent_records_include_agent_analysis_when_possible(
    tmp_path: Path,
) -> None:
    records = analyze_replay_with_agent(
        load_mjai_jsonl(replay_path(tmp_path)),
        RealtimeAgent(engine=MockDecisionEngine()),
        actor=0,
    )

    analysis = records[0]["agent_analysis"]
    assert analysis["actor"] == 0
    assert analysis["rule_analysis"]["shanten"]["best"] == 0
    assert analysis["engine_decision"]["candidates"][0]["source"] == "mock"
    assert analysis["recommended_action"]["action_type"] == "dahai"


def test_replay_agent_analyze_cli_module_can_be_imported() -> None:
    import mahjong_agent.replay.agent_analyze as agent_analyze

    assert callable(agent_analyze.main)


def test_existing_replay_runner_still_works(tmp_path: Path) -> None:
    table = replay_events(load_mjai_jsonl(replay_path(tmp_path)))

    assert table.last_event is not None
    assert table.last_event.type == "dahai"


def test_existing_replay_analyze_still_works(tmp_path: Path) -> None:
    records = analyze_replay_events(load_mjai_jsonl(replay_path(tmp_path)), actor=0)

    assert records[0]["analysis"]["actor"] == 0


def test_existing_replay_engine_analyze_still_works(tmp_path: Path) -> None:
    records = analyze_replay_with_engine(
        load_mjai_jsonl(replay_path(tmp_path)),
        MockDecisionEngine(),
        actor=0,
    )

    assert records[0]["engine_decision"]["actor"] == 0
