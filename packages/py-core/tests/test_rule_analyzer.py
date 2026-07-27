import pytest

from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.rules.analyzer import RuleAnalyzer, rule_analysis_to_dict
from mahjong_agent.rules.shanten import SPECIAL_HAND_SHANTEN_UNAVAILABLE
from mahjong_agent.state.player_state import Meld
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
                "honba": 0,
                "kyotaku": 0,
                "oya": 0,
                "scores": [25000, 25000, 25000, 25000],
                "dora_marker": "N",
                "tehais": [
                    [tile.to_mjai() for tile in hand],
                    [],
                    [],
                    [],
                ],
            }
        )
    )
    return table


def test_incomplete_table_context_withholds_scoring_and_defense() -> None:
    table = TableState()
    table.players[0].hand = tiles(
        [
            "1m", "1m", "2m", "3m", "4m", "5m", "6m",
            "7p", "8p", "9p", "E", "E", "C", "C",
        ]
    )

    data = rule_analysis_to_dict(RuleAnalyzer().analyze_player(table, 0))

    assert data["context_audit"]["combined_recommendation"] == "shape_only"
    assert data["context_audit"]["capabilities"]["scoring"]["status"] == "unavailable"
    assert data["context_audit"]["capabilities"]["defense"]["status"] == "unavailable"
    assert data["discard_safety"] == []
    assert data["discard_advice"]["available_metrics"] == [
        "shanten",
        "effective_tiles",
    ]
    assert data["discard_advice"]["weights"]["wait_value"] == 0.0
    assert data["discard_advice"]["weights"]["safety"] == 0.0
    assert all(
        item["best_point_lower_bound"] is None
        for item in data["discard_advice"]["candidates"]
    )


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
    assert [item.name for item in result.wait_value_scenarios] == [
        "current",
        "riichi_hypothetical",
    ]


def test_riichi_hypothetical_requires_minimum_score_and_wall() -> None:
    hand = tiles(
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
        ]
    )
    low_score = table_with_hand(hand)
    low_score.players[0].score = 900
    late_round = table_with_hand(hand)
    late_round.wall_remaining = 3

    low_score_result = RuleAnalyzer().analyze_player(low_score, 0)
    late_round_result = RuleAnalyzer().analyze_player(late_round, 0)

    assert [item.name for item in low_score_result.wait_value_scenarios] == [
        "current"
    ]
    assert [item.name for item in late_round_result.wait_value_scenarios] == [
        "current"
    ]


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
    assert data["discard_safety"] == []
    assert data["wait_value_scenarios"][0]["name"] == "current"
    assert data["wait_value_scenarios"][1]["riichi"] is True


def test_draw_phase_serializes_per_opponent_discard_safety() -> None:
    table = table_with_hand(
        tiles(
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
                "9s",
            ]
        )
    )
    table.update(MjaiEvent.from_dict({"type": "dahai", "actor": 1, "pai": "9s"}))
    table.players[1].riichi_declared = True

    data = rule_analysis_to_dict(RuleAnalyzer().analyze_player(table, 0))
    safety = next(item for item in data["discard_safety"] if item["tile"] == "9s")
    opponent = next(item for item in safety["opponents"] if item["opponent"] == 1)
    advice = data["discard_advice"]
    advised_9s = next(
        item for item in advice["candidates"] if item["tile"] == "9s"
    )

    assert safety["priority_opponents"] == [1]
    assert safety["priority_safety"] == "confirmed_safe"
    assert opponent["evidence"] == ["genbutsu"]
    assert advice["profile"] == "threat"
    assert advice["weights"]["safety"] == 3.0
    assert advised_9s["value_scenario"] == "riichi_hypothetical"
    assert advised_9s["best_point_lower_bound"] is not None
    assert advised_9s["metrics"]["safety"]["raw"] == 3


def test_analyzer_counts_open_meld_as_completed_set() -> None:
    table = table_with_hand(
        tiles(["1p", "2p", "3p", "1s", "2s", "3s", "E", "E", "4m", "5m"])
    )
    table.players[0].melds.append(
        Meld(
            type="chi",
            tiles=tiles(["7p", "8p", "9p"]),
            actor=0,
            target=3,
        )
    )

    result = RuleAnalyzer().analyze_player(table, 0)

    assert result.shanten.best == 0
    assert result.shanten.chiitoitsu == SPECIAL_HAND_SHANTEN_UNAVAILABLE
    assert [wait.tile_kind for wait in result.waits] == [2, 5]


def test_analyzer_counts_concealed_kan_as_fixed_set() -> None:
    table = table_with_hand(
        tiles(["1p", "2p", "3p", "1s", "2s", "3s", "E", "E", "E", "5m", "5m"])
    )
    table.players[0].melds.append(
        Meld(
            type="ankan",
            tiles=tiles(["9p", "9p", "9p", "9p"]),
            actor=0,
        )
    )

    result = RuleAnalyzer().analyze_player(table, 0)

    assert result.shanten.best == -1
    assert result.shanten.best_types == ("normal",)


@pytest.mark.parametrize(
    ("meld_type", "meld_tiles"),
    [
        ("chi", ["7p", "8p", "9p"]),
        ("pon", ["C", "C", "C"]),
        ("daiminkan", ["9p", "9p", "9p", "9p"]),
        ("ankan", ["9p", "9p", "9p", "9p"]),
        ("kakan", ["C", "C", "C", "C"]),
    ],
)
def test_analyzer_treats_every_meld_type_as_one_fixed_set(
    meld_type: str,
    meld_tiles: list[str],
) -> None:
    table = table_with_hand(
        tiles(["1p", "2p", "3p", "1s", "2s", "3s", "E", "E", "E", "5m", "5m"])
    )
    table.players[0].melds.append(
        Meld(
            type=meld_type,
            tiles=tiles(meld_tiles),
            actor=0,
        )
    )

    assert RuleAnalyzer().analyze_player(table, 0).shanten.best == -1


def test_mjai_pon_transition_flows_into_fixed_meld_analysis() -> None:
    table = TableState()
    table.update(
        MjaiEvent.from_dict(
            {
                "type": "start_kyoku",
                "oya": 0,
                "tehais": [
                    [
                        "1p",
                        "2p",
                        "3p",
                        "1s",
                        "2s",
                        "3s",
                        "C",
                        "C",
                        "4m",
                        "5m",
                        "E",
                        "E",
                        "9s",
                    ],
                    [],
                    [],
                    ["E"],
                ],
            }
        )
    )
    table.update(MjaiEvent.from_dict({"type": "dahai", "actor": 3, "pai": "E"}))
    table.update(
        MjaiEvent.from_dict(
            {
                "type": "pon",
                "actor": 0,
                "target": 3,
                "pai": "E",
                "consumed": ["E", "E"],
            }
        )
    )
    table.update(MjaiEvent.from_dict({"type": "dahai", "actor": 0, "pai": "9s"}))

    result = RuleAnalyzer().analyze_player(table, 0)

    assert len(table.players[0].melds) == 1
    assert result.shanten.best == 0
    assert result.shanten.chiitoitsu == SPECIAL_HAND_SHANTEN_UNAVAILABLE
    assert [wait.tile_kind for wait in result.waits] == [2, 5]
