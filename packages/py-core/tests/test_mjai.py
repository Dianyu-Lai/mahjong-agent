from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.protocol.tiles import Tile


def test_parse_start_kyoku_event() -> None:
    event = MjaiEvent.from_dict(
        {
            "type": "start_kyoku",
            "bakaze": "E",
            "kyoku": 1,
            "honba": 0,
            "kyotaku": 0,
            "oya": 0,
            "scores": [25000, 25000, 25000, 25000],
            "tehais": [["1m"], ["2m"], ["3m"], ["4m"]],
            "dora_marker": "5p",
        }
    )

    assert event.type == "start_kyoku"
    assert event.bakaze == "E"
    assert event.oya == 0
    assert event.scores == [25000, 25000, 25000, 25000]
    assert event.tehais[0] == [Tile.from_mjai("1m")]
    assert event.dora_marker == Tile.from_mjai("5p")


def test_parse_tsumo_event() -> None:
    event = MjaiEvent.from_dict({"type": "tsumo", "actor": 2, "pai": "5mr"})

    assert event.type == "tsumo"
    assert event.actor == 2
    assert event.pai == Tile.from_mjai("5mr")


def test_parse_dahai_event() -> None:
    event = MjaiEvent.from_dict(
        {"type": "dahai", "actor": 1, "pai": "E", "tsumogiri": True}
    )

    assert event.type == "dahai"
    assert event.actor == 1
    assert event.pai == Tile.from_mjai("E")
    assert event.tsumogiri is True


def test_unknown_extra_fields_do_not_crash() -> None:
    event = MjaiEvent.from_dict(
        {
            "type": "tsumo",
            "actor": 0,
            "pai": "1s",
            "unexpected": {"kept": "only in raw"},
        }
    )

    assert event.pai == Tile.from_mjai("1s")
    assert event.raw["unexpected"] == {"kept": "only in raw"}
