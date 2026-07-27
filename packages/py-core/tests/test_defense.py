from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.rules.defense import analyze_discard_safety
from mahjong_agent.state.player_state import Meld
from mahjong_agent.state.table_state import TableState


def tile(value: str) -> Tile:
    return Tile.from_mjai(value)


def table_with_discards() -> TableState:
    table = TableState()
    table.update(
        MjaiEvent.from_dict(
            {
                "type": "start_kyoku",
                "bakaze": "E",
                "kyoku": 1,
                "oya": 0,
                "tehais": [[], [], [], []],
            }
        )
    )
    return table


def test_genbutsu_is_confirmed_safe_against_that_opponent() -> None:
    table = table_with_discards()
    table.update(MjaiEvent.from_dict({"type": "dahai", "actor": 1, "pai": "5m"}))
    table.players[1].riichi_declared = True

    result = analyze_discard_safety(table, 0, [tile("0m")])[0]
    opponent = next(item for item in result.opponents if item.opponent == 1)

    assert opponent.threat == "riichi"
    assert opponent.safety == "confirmed_safe"
    assert opponent.evidence == ("genbutsu",)


def test_simple_suji_is_weak_evidence_not_confirmed_safety() -> None:
    table = table_with_discards()
    table.update(MjaiEvent.from_dict({"type": "dahai", "actor": 1, "pai": "4m"}))
    table.players[1].riichi_accepted = True

    result = analyze_discard_safety(table, 0, [tile("1m")])[0]
    opponent = next(item for item in result.opponents if item.opponent == 1)

    assert opponent.safety == "weak_evidence"
    assert opponent.evidence == ("suji",)


def test_double_suji_is_strong_evidence() -> None:
    table = table_with_discards()
    table.update(MjaiEvent.from_dict({"type": "dahai", "actor": 2, "pai": "1p"}))
    table.update(MjaiEvent.from_dict({"type": "dahai", "actor": 2, "pai": "7p"}))

    result = analyze_discard_safety(table, 0, [tile("4p")])[0]
    opponent = next(item for item in result.opponents if item.opponent == 2)

    assert opponent.safety == "strong_evidence"
    assert opponent.evidence == ("double_suji",)


def test_fourth_copy_is_confirmed_safe_against_everyone() -> None:
    table = table_with_discards()
    table.visible_tiles[tile("C").kind_index()] = 3

    result = analyze_discard_safety(table, 0, [tile("C")])[0]

    assert all(item.safety == "confirmed_safe" for item in result.opponents)
    assert all(item.evidence == ("fourth_copy",) for item in result.opponents)


def test_open_and_riichi_players_are_priority_opponents() -> None:
    table = table_with_discards()
    table.players[1].melds.append(
        Meld(type="pon", tiles=[tile("E")] * 3, actor=1, target=0)
    )
    table.players[1].menzen = False
    table.players[3].riichi_declared = True

    result = analyze_discard_safety(table, 0, [tile("9s")])[0]

    assert result.priority_opponents == (1, 3)
    assert result.priority_safety == "no_evidence"


def test_concealed_kan_does_not_mark_player_as_open_threat() -> None:
    table = table_with_discards()
    table.players[1].melds.append(
        Meld(type="ankan", tiles=[tile("E")] * 4, actor=1)
    )

    result = analyze_discard_safety(table, 0, [tile("9s")])[0]
    opponent = next(item for item in result.opponents if item.opponent == 1)

    assert opponent.threat == "none"


def test_red_and_normal_five_share_defensive_evidence() -> None:
    table = table_with_discards()
    table.update(MjaiEvent.from_dict({"type": "dahai", "actor": 1, "pai": "5s"}))

    normal, red = analyze_discard_safety(table, 0, [tile("5s"), tile("0s")])

    assert normal.opponents == red.opponents
