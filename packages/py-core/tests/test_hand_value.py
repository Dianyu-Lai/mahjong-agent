from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.rules.hand_value import (
    WinningContext,
    evaluate_hand_value,
    hand_value_result_to_dict,
)
from mahjong_agent.state.player_state import Meld


def tiles(values: list[str]) -> list[Tile]:
    return [Tile.from_mjai(value) for value in values]


def context(
    winning_tile: str,
    *,
    tsumo: bool = False,
    dealer: bool = False,
    seat_wind: str = "S",
    round_wind: str = "E",
    riichi: bool = False,
    dora_indicators: tuple[Tile, ...] = (),
    open_tanyao: bool = True,
    kiriage_mangan: bool = False,
    double_wind_pair_fu: int = 4,
) -> WinningContext:
    return WinningContext(
        winning_tile=Tile.from_mjai(winning_tile),
        tsumo=tsumo,
        dealer=dealer,
        seat_wind=seat_wind,
        round_wind=round_wind,
        riichi=riichi,
        dora_indicators=dora_indicators,
        open_tanyao=open_tanyao,
        kiriage_mangan=kiriage_mangan,
        double_wind_pair_fu=double_wind_pair_fu,
    )


def test_closed_riichi_pinfu_ron() -> None:
    hand = tiles(
        [
            "1m", "2m", "3m",
            "4m", "5m", "6m",
            "1p", "2p", "3p",
            "6s", "7s", "8s",
            "5p", "5p",
        ]
    )

    result = evaluate_hand_value(
        hand,
        [],
        context("1p", riichi=True),
    )

    assert result.status == "ok"
    assert [(item.name, item.han) for item in result.yaku] == [
        ("riichi", 1),
        ("pinfu", 1),
    ]
    assert result.fu == 30
    assert result.points is not None
    assert result.points.ron_payment == 2000


def test_pinfu_tsumo_keeps_twenty_fu() -> None:
    hand = tiles(
        [
            "1m", "2m", "3m",
            "4m", "5m", "6m",
            "1p", "2p", "3p",
            "6s", "7s", "8s",
            "5p", "5p",
        ]
    )

    result = evaluate_hand_value(hand, [], context("1p", tsumo=True))

    assert {item.name for item in result.yaku} == {"menzen_tsumo", "pinfu"}
    assert result.fu == 20
    assert result.points is not None
    assert result.points.tsumo_from_dealer == 700
    assert result.points.tsumo_from_each_non_dealer == 400


def test_open_tanyao_with_simple_triplet() -> None:
    meld = Meld(
        type="chi",
        tiles=tiles(["2m", "3m", "4m"]),
        actor=0,
        target=3,
    )
    hand = tiles(
        [
            "4p", "5p", "6p",
            "6s", "7s", "8s",
            "5m", "5m", "5m",
            "2p", "2p",
        ]
    )

    result = evaluate_hand_value(hand, [meld], context("4p"))

    assert [item.name for item in result.yaku] == ["tanyao"]
    assert result.fu == 30
    assert result.points is not None
    assert result.points.ron_payment == 1000


def test_open_tanyao_can_be_disabled_by_ruleset() -> None:
    meld = Meld(
        type="chi",
        tiles=tiles(["2m", "3m", "4m"]),
        actor=0,
        target=3,
    )
    hand = tiles(
        [
            "4p", "5p", "6p",
            "6s", "7s", "8s",
            "5m", "5m", "5m",
            "2p", "2p",
        ]
    )

    result = evaluate_hand_value(
        hand,
        [meld],
        context("4p", open_tanyao=False),
    )

    assert result.status == "no_supported_yaku"
    assert result.points is None


def test_double_wind_triplet_counts_two_yakuhai() -> None:
    hand = tiles(
        [
            "E", "E", "E",
            "1m", "2m", "3m",
            "4p", "5p", "6p",
            "6s", "7s", "8s",
            "2p", "2p",
        ]
    )

    result = evaluate_hand_value(
        hand,
        [],
        context("4p", seat_wind="E", round_wind="E"),
    )

    names = [item.name for item in result.yaku]
    assert names.count("yakuhai_seat_wind") == 1
    assert names.count("yakuhai_round_wind") == 1
    assert result.yaku_han == 2
    assert result.fu == 40


def test_chiitoitsu_riichi_has_fixed_fu() -> None:
    hand = tiles(
        [
            "1m", "1m", "2m", "2m", "3p", "3p", "4p",
            "4p", "5s", "5s", "6s", "6s", "E", "E",
        ]
    )

    result = evaluate_hand_value(hand, [], context("E", riichi=True))

    assert {item.name for item in result.yaku} == {"riichi", "chiitoitsu"}
    assert result.total_han == 3
    assert result.fu == 25
    assert result.points is not None
    assert result.points.ron_payment == 3200


def test_iipeikou_and_pinfu_are_selected_from_decomposition() -> None:
    hand = tiles(
        [
            "1m", "2m", "3m",
            "1m", "2m", "3m",
            "4p", "5p", "6p",
            "7s", "8s", "9s",
            "5s", "5s",
        ]
    )

    result = evaluate_hand_value(hand, [], context("1m"))

    assert {item.name for item in result.yaku} == {"pinfu", "iipeikou"}
    assert result.yaku_han == 2


def test_ryanpeikou_replaces_iipeikou() -> None:
    hand = tiles(
        [
            "1m", "2m", "3m",
            "1m", "2m", "3m",
            "4p", "5p", "6p",
            "4p", "5p", "6p",
            "5s", "5s",
        ]
    )

    result = evaluate_hand_value(hand, [], context("4p"))
    names = {item.name for item in result.yaku}

    assert "ryanpeikou" in names
    assert "iipeikou" not in names


def test_open_toitoi_and_tanyao() -> None:
    meld = Meld(
        type="pon",
        tiles=tiles(["2m", "2m", "2m"]),
        actor=0,
        target=3,
    )
    hand = tiles(
        [
            "3p", "3p", "3p",
            "4s", "4s", "4s",
            "6s", "6s", "6s",
            "5p", "5p",
        ]
    )

    result = evaluate_hand_value(hand, [meld], context("3p"))

    assert {item.name for item in result.yaku} == {"tanyao", "toitoi"}
    assert result.yaku_han == 3


def test_closed_chinitsu_uses_closed_han_value() -> None:
    hand = tiles(
        [
            "1m", "2m", "3m",
            "2m", "3m", "4m",
            "4m", "5m", "6m",
            "6m", "7m", "8m",
            "9m", "9m",
        ]
    )

    result = evaluate_hand_value(hand, [], context("1m"))
    chinitsu = next(item for item in result.yaku if item.name == "chinitsu")

    assert chinitsu.han == 6


def test_dora_are_added_but_do_not_establish_yaku() -> None:
    hand = tiles(
        [
            "1m", "2m", "3m",
            "1p", "2p", "3p",
            "1s", "2s", "3s",
            "7s", "8s", "9s",
            "5m", "5m",
        ]
    )

    result = evaluate_hand_value(
        hand,
        [],
        context(
            "3p",
            dora_indicators=(Tile.from_mjai("4m"),),
        ),
    )

    assert result.status == "no_supported_yaku"
    assert result.dora.total == 2
    assert result.points is None
    assert result.warnings == (
        "unimplemented_yaku_may_exist",
        "dora_do_not_establish_yaku",
    )


def test_incomplete_hand_is_rejected() -> None:
    result = evaluate_hand_value(
        tiles(["1m", "2m", "3m"]),
        [],
        context("3m"),
    )

    assert result.status == "invalid_context"
    assert result.warnings == ("invalid_effective_tile_count",)
    assert result.points is None


def test_winning_tile_must_be_in_concealed_hand() -> None:
    hand = tiles(
        [
            "1m", "2m", "3m",
            "4m", "5m", "6m",
            "1p", "2p", "3p",
            "6s", "7s", "8s",
            "5p", "5p",
        ]
    )

    result = evaluate_hand_value(hand, [], context("C", riichi=True))

    assert result.status == "invalid_context"
    assert result.warnings == ("winning_tile_not_in_concealed_hand",)


def test_open_hand_cannot_claim_riichi() -> None:
    meld = Meld(
        type="chi",
        tiles=tiles(["2m", "3m", "4m"]),
        actor=0,
        target=3,
    )
    hand = tiles(
        [
            "4p", "5p", "6p",
            "6s", "7s", "8s",
            "5m", "5m", "5m",
            "2p", "2p",
        ]
    )

    result = evaluate_hand_value(
        hand,
        [meld],
        context("4p", riichi=True),
    )

    assert result.status == "invalid_context"
    assert result.warnings == ("riichi_requires_closed_hand",)


def test_more_than_four_physical_copies_is_rejected() -> None:
    hand = tiles(
        [
            "1m", "1m", "1m", "1m", "1m",
            "2m", "3m", "4m",
            "4p", "5p", "6p",
            "7s", "7s", "7s",
        ]
    )

    result = evaluate_hand_value(hand, [], context("1m", riichi=True))

    assert result.status == "invalid_context"
    assert result.warnings == ("more_than_four_copies",)


def test_concealed_kan_hand_is_not_pinfu() -> None:
    meld = Meld(
        type="ankan",
        tiles=tiles(["9m", "9m", "9m", "9m"]),
        actor=0,
    )
    hand = tiles(
        [
            "1p", "2p", "3p",
            "4p", "5p", "6p",
            "6s", "7s", "8s",
            "5s", "5s",
        ]
    )

    result = evaluate_hand_value(
        hand,
        [meld],
        context("1p", tsumo=True),
    )

    assert "pinfu" not in {item.name for item in result.yaku}
    assert {item.name for item in result.yaku} == {"menzen_tsumo"}
    assert result.fu == 60


def test_result_is_json_ready_and_explicitly_lower_bound() -> None:
    hand = tiles(
        [
            "2m", "3m", "4m",
            "2p", "3p", "4p",
            "2s", "3s", "4s",
            "6s", "7s", "8s",
            "5p", "5p",
        ]
    )

    data = hand_value_result_to_dict(
        evaluate_hand_value(hand, [], context("2m", riichi=True))
    )

    assert data["status"] == "ok"
    assert data["coverage"] == "common_yaku_lower_bound_v0"
    assert data["warnings"] == ["unimplemented_yaku_may_increase_value"]
    assert data["points"]["total_gain"] > 0


def test_invalid_wind_context_is_rejected() -> None:
    try:
        context("1m", seat_wind="C")
    except ValueError as exc:
        assert "seat_wind" in str(exc)
    else:
        raise AssertionError("invalid wind context should fail")


def test_invalid_double_wind_pair_rule_is_rejected() -> None:
    try:
        context("1m", double_wind_pair_fu=3)
    except ValueError as exc:
        assert "double_wind_pair_fu" in str(exc)
    else:
        raise AssertionError("invalid double wind pair rule should fail")
