from mahjong_agent.services.source_runner import run_source, run_source_to_dicts
from mahjong_agent.sources.replay_source import ReplayEventSource


def test_run_source_returns_one_result_per_event() -> None:
    source = ReplayEventSource("examples/simple_round.jsonl")

    results = run_source(source, actor=0)

    assert len(results) == 8
    assert results[0].event_type == "start_kyoku"


def test_run_source_to_dicts_includes_view() -> None:
    source = ReplayEventSource("examples/simple_round.jsonl")

    records = run_source_to_dicts(source, actor=0)

    assert len(records) == 8
    assert records[0]["view"]["summary"].startswith("event=start_kyoku")
    assert records[0]["view"]["table"]["players"][0]["hand_count"] == 13
