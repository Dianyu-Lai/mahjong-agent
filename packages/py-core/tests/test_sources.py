from pathlib import Path

from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.sources.manual import ManualEventSource
from mahjong_agent.sources.replay_source import ReplayEventSource
from mahjong_agent.sources import source_cli


def test_manual_event_source_yields_events_in_order() -> None:
    first = MjaiEvent.from_dict({"type": "start_kyoku", "kyoku": 1})
    second = MjaiEvent.from_dict({"type": "dora", "dora_marker": "4m"})
    source = ManualEventSource([first, second])

    events = list(source.events())

    assert events == [first, second]


def test_manual_event_source_accepts_raw_dicts() -> None:
    source = ManualEventSource(
        [{"type": "start_kyoku", "kyoku": 1}, {"type": "dora", "dora_marker": "4m"}]
    )

    events = list(source.events())

    assert [event.type for event in events] == ["start_kyoku", "dora"]
    assert events[1].dora_marker is not None


def test_replay_event_source_loads_simple_round() -> None:
    source = ReplayEventSource(Path("examples/simple_round.jsonl"))

    events = list(source.events())

    assert len(events) == 8
    assert events[0].type == "start_kyoku"
    assert events[-1].type == "dora"


def test_source_cli_module_can_be_imported() -> None:
    assert source_cli.main is not None
