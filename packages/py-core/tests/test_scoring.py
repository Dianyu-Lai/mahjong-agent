import pytest

from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.rules.scoring import (
    calculate_points,
    count_dora,
    dora_from_indicator,
    point_result_to_dict,
)


def tile(value: str) -> Tile:
    return Tile.from_mjai(value)


@pytest.mark.parametrize(
    ("dealer", "expected"),
    [(False, 1000), (True, 1500)],
)
def test_one_han_thirty_fu_ron(dealer: bool, expected: int) -> None:
    result = calculate_points(han=1, fu=30, dealer=dealer, tsumo=False)

    assert result.ron_payment == expected
    assert result.hand_points == expected
    assert result.limit_name is None


def test_non_dealer_three_han_forty_fu_ron() -> None:
    result = calculate_points(han=3, fu=40, dealer=False, tsumo=False)

    assert result.ron_payment == 5200


def test_mangan_threshold_and_ron_payments() -> None:
    child = calculate_points(han=3, fu=70, dealer=False, tsumo=False)
    dealer = calculate_points(han=3, fu=70, dealer=True, tsumo=False)

    assert child.limit_name == "mangan"
    assert child.ron_payment == 8000
    assert dealer.ron_payment == 12000


@pytest.mark.parametrize(
    ("han", "fu"),
    [(4, 30), (3, 60)],
)
def test_kiriage_mangan_is_explicitly_configurable(han: int, fu: int) -> None:
    regular = calculate_points(
        han=han,
        fu=fu,
        dealer=False,
        tsumo=False,
    )
    kiriage = calculate_points(
        han=han,
        fu=fu,
        dealer=False,
        tsumo=False,
        kiriage_mangan=True,
    )

    assert regular.ron_payment == 7700
    assert regular.limit_name is None
    assert kiriage.ron_payment == 8000
    assert kiriage.limit_name == "mangan"
    assert kiriage.kiriage_mangan is True


def test_non_dealer_mangan_tsumo_payments() -> None:
    result = calculate_points(han=5, fu=30, dealer=False, tsumo=True)

    assert result.tsumo_from_dealer == 4000
    assert result.tsumo_from_each_non_dealer == 2000
    assert result.hand_points == 8000


def test_dealer_mangan_tsumo_payments() -> None:
    result = calculate_points(han=5, fu=30, dealer=True, tsumo=True)

    assert result.tsumo_from_dealer is None
    assert result.tsumo_from_each_non_dealer == 4000
    assert result.hand_points == 12000


def test_honba_and_kyotaku_are_accounted_separately() -> None:
    result = calculate_points(
        han=1,
        fu=30,
        dealer=False,
        tsumo=False,
        honba=2,
        kyotaku=3,
    )

    assert result.ron_payment == 1600
    assert result.kyotaku_points == 3000
    assert result.total_gain == 4600


def test_chiitoitsu_fu_value_is_accepted() -> None:
    result = calculate_points(han=2, fu=25, dealer=False, tsumo=False)

    assert result.ron_payment == 1600


@pytest.mark.parametrize(
    ("han", "limit_name", "ron"),
    [
        (6, "haneman", 12000),
        (8, "baiman", 16000),
        (11, "sanbaiman", 24000),
        (13, "kazoe_yakuman", 32000),
    ],
)
def test_limit_hands(han: int, limit_name: str, ron: int) -> None:
    result = calculate_points(han=han, fu=30, dealer=False, tsumo=False)

    assert result.limit_name == limit_name
    assert result.ron_payment == ron


def test_explicit_double_yakuman() -> None:
    result = calculate_points(
        dealer=True,
        tsumo=False,
        yakuman_count=2,
    )

    assert result.limit_name == "2x_yakuman"
    assert result.ron_payment == 96000


@pytest.mark.parametrize(
    ("indicator", "dora"),
    [
        ("9m", "1m"),
        ("4p", "5p"),
        ("N", "E"),
        ("C", "P"),
    ],
)
def test_dora_indicator_cycles(indicator: str, dora: str) -> None:
    assert dora_from_indicator(tile(indicator)) == tile(dora)


def test_count_dora_includes_repeated_indicators_and_red_fives() -> None:
    result = count_dora(
        [tile("5m"), tile("0m"), tile("1p")],
        [tile("4m"), tile("4m")],
    )

    assert result.indicator_dora == 4
    assert result.red_dora == 1
    assert result.total == 5


def test_point_result_is_json_ready() -> None:
    data = point_result_to_dict(
        calculate_points(han=2, fu=30, dealer=False, tsumo=True)
    )

    assert data["tsumo_from_dealer"] == 1000
    assert data["tsumo_from_each_non_dealer"] == 500


@pytest.mark.parametrize(
    "kwargs",
    [
        {"han": 0, "fu": 30},
        {"han": 1, "fu": 22},
        {"han": 1, "fu": 30, "honba": -1},
        {"han": 1, "fu": 30, "kyotaku": -1},
        {"yakuman_count": -1},
    ],
)
def test_invalid_inputs_are_rejected(kwargs: dict) -> None:
    with pytest.raises(ValueError):
        calculate_points(dealer=False, tsumo=False, **kwargs)
