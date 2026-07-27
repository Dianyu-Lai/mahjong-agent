from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.rules.shanten import (
    SPECIAL_HAND_SHANTEN_UNAVAILABLE,
    calculate_shanten,
    chiitoitsu_shanten,
    kokushi_shanten,
    normal_shanten,
    tiles_to_counts34,
)


def tiles(tile_texts: list[str]) -> list[Tile]:
    return [Tile.from_mjai(tile_text) for tile_text in tile_texts]


def test_completed_normal_hand_returns_minus_one() -> None:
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
            "5m",
        ]
    )

    assert normal_shanten(tiles_to_counts34(hand)) == -1


def test_normal_tenpai_returns_zero() -> None:
    hand = tiles(
        ["4m", "5m", "1p", "2p", "3p", "5p", "5p", "1s", "2s", "3s", "E", "E", "E"]
    )

    assert normal_shanten(tiles_to_counts34(hand)) == 0


def test_normal_one_shanten_returns_one() -> None:
    hand = tiles(
        ["4m", "5m", "1p", "2p", "3p", "5p", "7p", "1s", "2s", "3s", "E", "E", "E"]
    )

    assert normal_shanten(tiles_to_counts34(hand)) == 1


def test_completed_chiitoitsu_returns_minus_one() -> None:
    hand = tiles(
        ["1m", "1m", "2m", "2m", "3p", "3p", "4p", "4p", "5s", "5s", "6s", "6s", "E", "E"]
    )

    assert chiitoitsu_shanten(tiles_to_counts34(hand)) == -1


def test_chiitoitsu_tenpai_returns_zero() -> None:
    hand = tiles(
        ["1m", "1m", "2m", "2m", "3p", "3p", "4p", "4p", "5s", "5s", "6s", "6s", "E"]
    )

    assert chiitoitsu_shanten(tiles_to_counts34(hand)) == 0


def test_completed_kokushi_returns_minus_one() -> None:
    hand = tiles(["1m", "9m", "1p", "9p", "1s", "9s", "E", "E", "S", "W", "N", "P", "F", "C"])

    assert kokushi_shanten(tiles_to_counts34(hand)) == -1


def test_kokushi_tenpai_returns_zero() -> None:
    hand = tiles(["1m", "9m", "1p", "9p", "1s", "9s", "E", "S", "W", "N", "P", "F", "C"])

    assert kokushi_shanten(tiles_to_counts34(hand)) == 0


def test_red_five_normalizes_correctly_in_shanten() -> None:
    counts = tiles_to_counts34(tiles(["0m", "5m"]))

    assert counts[Tile.from_mjai("5m").kind_index()] == 2


def test_calculate_shanten_returns_minimum_among_hand_types() -> None:
    hand = tiles(["1m", "9m", "1p", "9p", "1s", "9s", "E", "E", "S", "W", "N", "P", "F", "C"])

    result = calculate_shanten(hand)

    assert result.best == -1
    assert result.best_types == ("kokushi",)


def test_best_types_works_when_tied() -> None:
    hand = tiles(["1m", "1m", "2m", "2m", "3m", "3m", "4m", "4m", "5m", "5m", "6m", "6m", "7m"])

    result = calculate_shanten(hand)

    assert result.best == 0
    assert "normal" in result.best_types
    assert "chiitoitsu" in result.best_types


def test_completed_normal_hand_with_sequences_and_pair() -> None:
    hand = tiles(
        ["1m", "2m", "3m", "4m", "5m", "6m", "2p", "3p", "4p", "6s", "7s", "8s", "E", "E"]
    )

    assert calculate_shanten(hand).normal == -1


def test_completed_normal_hand_with_triplets_and_pair() -> None:
    hand = tiles(
        ["1m", "1m", "1m", "2p", "2p", "2p", "9s", "9s", "9s", "E", "E", "E", "5m", "5m"]
    )

    assert calculate_shanten(hand).normal == -1


def test_regression_seven_pairs_complete() -> None:
    hand = tiles(
        ["1m", "1m", "9m", "9m", "2p", "2p", "8p", "8p", "3s", "3s", "7s", "7s", "C", "C"]
    )

    assert calculate_shanten(hand).chiitoitsu == -1


def test_regression_kokushi_complete() -> None:
    hand = tiles(["1m", "9m", "1p", "9p", "1s", "9s", "E", "S", "W", "N", "P", "F", "C", "C"])

    assert calculate_shanten(hand).kokushi == -1


def test_red_five_does_not_break_combined_shanten() -> None:
    hand = tiles(
        ["3m", "4m", "0m", "6m", "7m", "8m", "2p", "3p", "4p", "6s", "7s", "8s", "E"]
    )

    assert calculate_shanten(hand).best == 0


def test_fixed_meld_completed_standard_hand_returns_minus_one() -> None:
    concealed = tiles(
        ["1p", "2p", "3p", "1s", "2s", "3s", "E", "E", "E", "5m", "5m"]
    )

    result = calculate_shanten(concealed, fixed_melds=1)

    assert result.normal == -1
    assert result.best == -1
    assert result.best_types == ("normal",)


def test_fixed_meld_tenpai_and_one_shanten() -> None:
    tenpai = tiles(
        ["1p", "2p", "3p", "1s", "2s", "3s", "E", "E", "4m", "5m"]
    )
    one_shanten = tiles(
        ["1p", "2p", "3p", "1s", "2s", "3s", "E", "E", "4m", "7m"]
    )

    assert calculate_shanten(tenpai, fixed_melds=1).best == 0
    assert calculate_shanten(one_shanten, fixed_melds=1).best == 1


def test_fixed_meld_disables_special_hand_paths() -> None:
    concealed_pairs = tiles(
        ["1m", "1m", "2m", "2m", "3p", "3p", "4p", "4p", "5s", "5s"]
    )

    result = calculate_shanten(concealed_pairs, fixed_melds=1)

    assert result.chiitoitsu == SPECIAL_HAND_SHANTEN_UNAVAILABLE
    assert result.kokushi == SPECIAL_HAND_SHANTEN_UNAVAILABLE
    assert result.best_types == ("normal",)


def test_fixed_meld_count_is_validated() -> None:
    for invalid in (-1, 5, 1.5, True):
        try:
            calculate_shanten([], fixed_melds=invalid)
        except ValueError:
            pass
        else:
            raise AssertionError(f"fixed_melds={invalid!r} should be rejected")
