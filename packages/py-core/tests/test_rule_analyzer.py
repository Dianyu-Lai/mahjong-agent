from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.rules.analyzer import RuleAnalyzer, rule_analysis_to_dict
from mahjong_agent.state.table_state import TableState


def tiles(tile_texts: list[str]) -> list[Tile]:
    return [Tile.from_mjai(tile_text) for tile_text in tile_texts]


def table_with_hand(hand: list[Tile]) -> TableState:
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
    table.players[0].hand = hand
    return table


def test_analyze_player_from_table_state() -> None:
    table = table_with_hand(
        tiles(["1m", "2m", "3m", "1p", "2p", "3p", "1s", "2s", "3s", "E", "E", "E", "5m"])
    )

    result = RuleAnalyzer().analyze_player(table, 0)

    assert result.actor == 0
    assert result.shanten.best == 0


def test_tenpai_hand_returns_waits() -> None:
    table = table_with_hand(
        tiles(["4m", "5m", "1p", "2p", "3p", "5p", "5p", "1s", "2s", "3s", "E", "E", "E"])
    )

    result = RuleAnalyzer().analyze_player(table, 0)

    assert [wait.tile_kind for wait in result.waits] == [2, 5]
    assert result.ukeire == []


def test_non_tenpai_hand_returns_ukeire() -> None:
    table = table_with_hand(
        tiles(["4m", "5m", "1p", "2p", "3p", "5p", "7p", "1s", "2s", "3s", "E", "E", "E"])
    )

    result = RuleAnalyzer().analyze_player(table, 0)

    assert result.shanten.best == 1
    assert result.waits == []
    assert result.ukeire
    assert result.total_ukeire > 0


def test_completed_hand_returns_empty_waits_and_ukeire() -> None:
    table = table_with_hand(
        tiles(
            [
                "1m",
                "2m",
                "3m",
                "1p",
                "2p",
                "3p",
                "1s",
                "2s",
                "3s",
                "E",
                "E",
                "E",
                "5m",
                "5m",
            ]
        )
    )

    result = RuleAnalyzer().analyze_player(table, 0)

    assert result.shanten.best == -1
    assert result.waits == []
    assert result.ukeire == []


def test_analyzer_uses_table_visible_tile_counts() -> None:
    table = table_with_hand(
        tiles(["4m", "5m", "1p", "2p", "3p", "5p", "5p", "1s", "2s", "3s", "E", "E", "E"])
    )
    table.visible_tiles[2] = 3

    result = RuleAnalyzer().analyze_player(table, 0)
    by_kind = {wait.tile_kind: wait.remaining for wait in result.waits}

    assert by_kind[2] == 1
    assert by_kind[5] == 4


def test_rule_analysis_to_dict_is_serializable_shape() -> None:
    table = table_with_hand(
        tiles(["4m", "5m", "1p", "2p", "3p", "5p", "5p", "1s", "2s", "3s", "E", "E", "E"])
    )

    data = rule_analysis_to_dict(RuleAnalyzer().analyze_player(table, 0))

    assert data["actor"] == 0
    assert data["shanten"]["best"] == 0
    assert data["shanten"]["best_types"] == ["normal"]
    assert data["waits"] == [
        {"tile": "3m", "tile_kind": 2, "remaining": 4},
        {"tile": "6m", "tile_kind": 5, "remaining": 4},
    ]
    assert data["ukeire"] == []
    assert data["total_ukeire"] == 0
