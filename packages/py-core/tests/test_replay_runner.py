from pathlib import Path

import pytest

from mahjong_agent.replay.runner import (
    ReplayValidationError,
    load_mjai_jsonl,
    replay_events,
)


def write_jsonl(path: Path, lines: list[str]) -> Path:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_replay_runner_loads_jsonl(tmp_path: Path) -> None:
    path = write_jsonl(
        tmp_path / "events.jsonl",
        [
            '{"type":"start_kyoku","bakaze":"E","kyoku":1,"oya":0}',
            '{"type":"tsumo","actor":0,"pai":"1m"}',
        ],
    )

    events = load_mjai_jsonl(path)

    assert [event.type for event in events] == ["start_kyoku", "tsumo"]


def test_replay_runner_applies_events_in_order(tmp_path: Path) -> None:
    path = write_jsonl(
        tmp_path / "events.jsonl",
        [
            '{"type":"start_kyoku","bakaze":"E","kyoku":1,"oya":0}',
            '{"type":"tsumo","actor":0,"pai":"1m"}',
            '{"type":"dahai","actor":0,"pai":"1m"}',
        ],
    )

    table = replay_events(load_mjai_jsonl(path))

    assert table.last_event is not None
    assert table.last_event.type == "dahai"
    assert table.players[0].discards[-1].tile.to_mjai() == "1m"


def test_replay_runner_validates_after_each_event(tmp_path: Path) -> None:
    path = write_jsonl(
        tmp_path / "events.jsonl",
        [
            '{"type":"start_kyoku","bakaze":"E","kyoku":1,"oya":0}',
            '{"type":"dora","dora_marker":"1m"}',
            '{"type":"dora","dora_marker":"1m"}',
            '{"type":"dora","dora_marker":"1m"}',
            '{"type":"dora","dora_marker":"1m"}',
            '{"type":"dora","dora_marker":"1m"}',
        ],
    )

    with pytest.raises(ReplayValidationError) as exc_info:
        replay_events(load_mjai_jsonl(path))

    assert exc_info.value.event_index == 5
    assert exc_info.value.event_type == "dora"
    assert any(
        issue.code == "visible_tile_count_exceeded"
        for issue in exc_info.value.issues
    )
