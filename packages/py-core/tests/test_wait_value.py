from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.rules.wait_value import (
    WaitValueContext,
    WaitValueScenario,
    evaluate_wait_values,
    wait_value_scenario_to_dict,
)


def tiles(values: list[str]) -> list[Tile]:
    return [Tile.from_mjai(value) for value in values]


def test_pinfu_waits_have_ron_and_tsumo_values() -> None:
    hand = tiles(
        [
            "1m", "2m", "3m",
            "4m", "5m", "6m",
            "2p", "3p",
            "6s", "7s", "8s",
            "5p", "5p",
        ]
    )
    context = WaitValueContext(
        dealer=False,
        seat_wind="S",
        round_wind="E",
        riichi=True,
    )

    estimates = evaluate_wait_values(hand, [], context)

    assert [item.tile_kind for item in estimates] == [9, 12]
    assert all(item.ron.status == "ok" for item in estimates)
    assert all(item.tsumo.status == "ok" for item in estimates)
    assert estimates[0].ron.points is not None
    assert estimates[0].ron.points.ron_payment == 2000
    assert estimates[0].tsumo.points is not None
    assert estimates[0].tsumo.points.total_gain == 2700


def test_visible_counts_reduce_remaining_waits() -> None:
    hand = tiles(
        [
            "1m", "2m", "3m",
            "4m", "5m", "6m",
            "2p", "3p",
            "6s", "7s", "8s",
            "5p", "5p",
        ]
    )
    visible = [0] * 34
    visible[9] = 3

    estimates = evaluate_wait_values(
        hand,
        [],
        WaitValueContext(dealer=False, seat_wind="S", round_wind="E"),
        visible,
    )

    assert estimates[0].tile_kind == 9
    assert estimates[0].remaining == 1


def test_five_wait_records_non_red_assumption() -> None:
    hand = tiles(
        [
            "1m", "2m", "3m",
            "4m", "6m",
            "1p", "2p", "3p",
            "6s", "7s", "8s",
            "E", "E",
        ]
    )

    estimates = evaluate_wait_values(
        hand,
        [],
        WaitValueContext(
            dealer=False,
            seat_wind="S",
            round_wind="E",
            riichi=True,
        ),
    )
    five = next(item for item in estimates if item.tile_kind == 4)

    assert five.assumptions == ("winning_five_assumed_non_red",)


def test_scenario_serialization_preserves_lower_bound_status() -> None:
    hand = tiles(
        [
            "1m", "2m", "3m",
            "4m", "5m", "6m",
            "2p", "3p",
            "6s", "7s", "8s",
            "5p", "5p",
        ]
    )
    estimates = evaluate_wait_values(
        hand,
        [],
        WaitValueContext(
            dealer=False,
            seat_wind="S",
            round_wind="E",
        ),
    )

    data = wait_value_scenario_to_dict(
        WaitValueScenario(name="current", riichi=False, estimates=estimates)
    )

    assert data["name"] == "current"
    assert data["estimates"][0]["ron"]["coverage"] == (
        "common_yaku_lower_bound_v0"
    )
    assert data["estimates"][0]["remaining"] == 4
