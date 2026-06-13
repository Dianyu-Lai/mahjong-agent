from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.state.table_state import INITIAL_WALL_REMAINING, TableState


def start_event() -> MjaiEvent:
    return MjaiEvent.from_dict(
        {
            "type": "start_kyoku",
            "bakaze": "E",
            "kyoku": 1,
            "honba": 0,
            "kyotaku": 0,
            "oya": 0,
            "scores": [25000, 25000, 25000, 25000],
            "tehais": [
                [
                    "1m",
                    "2m",
                    "3m",
                    "4m",
                    "5m",
                    "6m",
                    "7m",
                    "8m",
                    "9m",
                    "1p",
                    "2p",
                    "3p",
                    "4p",
                ],
                ["1s"],
                ["E"],
                ["C"],
            ],
            "dora_marker": "5p",
        }
    )


def initialized_table() -> TableState:
    table = TableState()
    table.update(start_event())
    return table


def test_start_kyoku_initializes_four_players() -> None:
    table = initialized_table()

    assert len(table.players) == 4
    assert [player.seat for player in table.players] == [0, 1, 2, 3]
    assert [player.score for player in table.players] == [
        25000,
        25000,
        25000,
        25000,
    ]
    assert table.oya == 0
    assert table.bakaze == "E"
    assert table.dora_indicators == [Tile.from_mjai("5p")]


def test_start_kyoku_loads_starting_hands() -> None:
    table = initialized_table()

    assert len(table.players[0].hand) == 13
    assert table.players[0].hand[0] == Tile.from_mjai("1m")
    assert table.players[1].hand == [Tile.from_mjai("1s")]


def test_tsumo_adds_tile_to_correct_player_hand() -> None:
    table = initialized_table()

    table.update(MjaiEvent.from_dict({"type": "tsumo", "actor": 0, "pai": "5mr"}))

    assert table.players[0].hand[-1] == Tile.from_mjai("5mr")
    assert table.players[0].drawn_tile == Tile.from_mjai("5mr")
    assert table.current_actor == 0
    assert table.wall_remaining == INITIAL_WALL_REMAINING - 1


def test_dahai_removes_tile_and_adds_discard() -> None:
    table = initialized_table()
    table.update(MjaiEvent.from_dict({"type": "tsumo", "actor": 0, "pai": "5mr"}))
    table.update(MjaiEvent.from_dict({"type": "dahai", "actor": 0, "pai": "5mr"}))

    assert Tile.from_mjai("5mr") not in table.players[0].hand
    assert table.players[0].discards[-1].tile == Tile.from_mjai("5mr")
    assert table.players[0].discards[-1].tsumogiri is True
    assert table.visible_tiles[Tile.from_mjai("5m").kind_index()] == 1
    assert table.turn == 1


def test_reach_updates_riichi_declaration_state() -> None:
    table = initialized_table()

    table.update(MjaiEvent.from_dict({"type": "reach", "actor": 2}))

    assert table.players[2].riichi_declared is True
    assert table.players[2].riichi_accepted is False


def test_reach_accepted_updates_state_score_and_kyotaku() -> None:
    table = initialized_table()
    table.update(MjaiEvent.from_dict({"type": "reach", "actor": 2}))

    table.update(MjaiEvent.from_dict({"type": "reach_accepted", "actor": 2}))

    assert table.players[2].riichi_accepted is True
    assert table.players[2].score == 24000
    assert table.kyotaku == 1


def test_dora_adds_dora_indicator() -> None:
    table = initialized_table()

    table.update(MjaiEvent.from_dict({"type": "dora", "dora_marker": "9s"}))

    assert table.dora_indicators == [Tile.from_mjai("5p"), Tile.from_mjai("9s")]
