from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.state.player_state import Meld, PlayerState
from mahjong_agent.state.table_state import TableState


def table_with_hands() -> TableState:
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
                "tehais": [
                    ["2m", "3m", "4m", "5p"],
                    ["E", "E", "5m"],
                    ["1s", "1s", "1s", "1s"],
                    ["9p"],
                ],
            }
        )
    )
    return table


def test_chi_adds_meld_and_marks_player_not_menzen() -> None:
    table = table_with_hands()

    table.update(
        MjaiEvent.from_dict(
            {"type": "chi", "actor": 0, "target": 3, "pai": "1m", "consumed": ["2m", "3m"]}
        )
    )

    player = table.players[0]
    assert player.menzen is False
    assert player.melds[-1].type == "chi"
    assert player.melds[-1].tiles == [
        Tile.from_mjai("1m"),
        Tile.from_mjai("2m"),
        Tile.from_mjai("3m"),
    ]
    assert Tile.from_mjai("2m") not in player.hand


def test_pon_adds_meld_and_marks_player_not_menzen() -> None:
    table = table_with_hands()

    table.update(
        MjaiEvent.from_dict(
            {"type": "pon", "actor": 1, "target": 2, "pai": "E", "consumed": ["E", "E"]}
        )
    )

    player = table.players[1]
    assert player.menzen is False
    assert player.melds[-1].type == "pon"
    assert player.melds[-1].tiles == [
        Tile.from_mjai("E"),
        Tile.from_mjai("E"),
        Tile.from_mjai("E"),
    ]
    assert player.hand == [Tile.from_mjai("5m")]


def test_ankan_adds_meld_but_keeps_player_menzen() -> None:
    table = table_with_hands()

    table.update(
        MjaiEvent.from_dict(
            {
                "type": "ankan",
                "actor": 2,
                "consumed": ["1s", "1s", "1s", "1s"],
            }
        )
    )

    player = table.players[2]
    assert player.menzen is True
    assert player.hand == []
    assert player.melds[-1].type == "ankan"
    assert len(player.melds[-1].tiles) == 4


def test_kakan_does_not_crash() -> None:
    table = table_with_hands()
    table.players[1].melds.append(
        Meld(
            type="pon",
            tiles=[Tile.from_mjai("E"), Tile.from_mjai("E"), Tile.from_mjai("E")],
            actor=1,
            target=2,
        )
    )
    table.players[1].hand.append(Tile.from_mjai("E"))

    table.update(MjaiEvent.from_dict({"type": "kakan", "actor": 1, "pai": "E"}))

    assert table.players[1].melds[-1].type == "kakan"
    assert len(table.players[1].melds[-1].tiles) == 4


def test_remove_tile_handles_exact_tile_removal() -> None:
    player = PlayerState(seat=0, hand=[Tile.from_mjai("5mr")])

    removed = player.remove_tile(Tile.from_mjai("5mr"))

    assert removed == Tile.from_mjai("5mr")
    assert player.hand == []


def test_remove_tile_handles_red_five_equivalence() -> None:
    player = PlayerState(seat=0, hand=[Tile.from_mjai("5mr")])

    removed = player.remove_tile(Tile.from_mjai("5m"))

    assert removed == Tile.from_mjai("5mr")
    assert player.hand == []
