from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.rules.analyzer import RuleAnalyzer, rule_analysis_to_dict
from mahjong_agent.rules.discards import analyze_discards
from mahjong_agent.state.player_state import Meld
from mahjong_agent.state.table_state import TableState


def tiles(values: list[str]) -> list[Tile]:
    return [Tile.from_mjai(value) for value in values]


def draw_phase_hand() -> list[Tile]:
    return tiles(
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


def table_with_hand(hand: list[Tile]) -> TableState:
    table = TableState()
    table.players[0].hand = list(hand)
    return table


def test_discard_analysis_finds_drawn_junk_tile_as_best_shape() -> None:
    options = analyze_discards(draw_phase_hand())

    best = options[0]
    assert best.tile.to_mjai() == "9s"
    assert best.shanten.best == 0
    assert [wait.tile_kind for wait in best.waits] == [2, 5]
    assert best.ukeire == []
    assert best.total_effective_tiles == 8


def test_hypothetical_discard_stays_unavailable_to_future_waits() -> None:
    complete = tiles(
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

    option = next(
        option for option in analyze_discards(complete) if option.tile.to_mjai() == "5m"
    )

    assert [(wait.tile_kind, wait.remaining) for wait in option.waits] == [(4, 2)]


def test_red_and_non_red_five_are_distinct_discard_options() -> None:
    hand = tiles(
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
            "0m",
        ]
    )

    labels = [option.tile.to_mjai() for option in analyze_discards(hand)]

    assert labels.count("5m") == 1
    assert labels.count("0m") == 1
    assert labels.index("5m") < labels.index("0m")


def test_fixed_meld_draw_phase_uses_effective_tile_count() -> None:
    concealed = tiles(
        ["1p", "2p", "3p", "1s", "2s", "3s", "E", "E", "4m", "5m", "9s"]
    )
    table = table_with_hand(concealed)
    table.players[0].melds.append(
        Meld(
            type="chi",
            tiles=tiles(["7p", "8p", "9p"]),
            actor=0,
            target=3,
        )
    )

    result = RuleAnalyzer().analyze_player(table, 0)

    assert result.waits == []
    assert result.ukeire == []
    assert result.discard_options[0].tile.to_mjai() == "9s"
    assert [wait.tile_kind for wait in result.discard_options[0].waits] == [2, 5]


def test_rule_analyzer_separates_draw_and_discard_phases() -> None:
    draw_result = RuleAnalyzer().analyze_player(table_with_hand(draw_phase_hand()), 0)
    discard_result = RuleAnalyzer().analyze_player(
        table_with_hand(draw_phase_hand()[:-1]),
        0,
    )

    assert draw_result.waits == []
    assert draw_result.ukeire == []
    assert draw_result.discard_options
    assert [wait.tile_kind for wait in discard_result.waits] == [2, 5]
    assert discard_result.discard_options == []


def test_discard_options_are_serializable() -> None:
    result = RuleAnalyzer().analyze_player(table_with_hand(draw_phase_hand()), 0)

    data = rule_analysis_to_dict(result)

    assert data["waits"] == []
    assert data["discard_options"][0] == {
        "tile": "9s",
        "tile_kind": 26,
        "resulting_shanten": 0,
        "best_types": ["normal"],
        "waits": [
            {"tile": "3m", "tile_kind": 2, "remaining": 4},
            {"tile": "6m", "tile_kind": 5, "remaining": 4},
        ],
        "ukeire": [],
        "total_effective_tiles": 8,
    }
