from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from collections.abc import Iterable, Sequence

from mahjong_agent.protocol.tiles import Tile


HAND_TYPE_NORMAL = "normal"
HAND_TYPE_CHIITOITSU = "chiitoitsu"
HAND_TYPE_KOKUSHI = "kokushi"
SPECIAL_HAND_SHANTEN_UNAVAILABLE = 99

YAOCHU_INDICES = (0, 8, 9, 17, 18, 26, 27, 28, 29, 30, 31, 32, 33)


@dataclass(frozen=True, slots=True)
class ShantenResult:
    normal: int
    chiitoitsu: int
    kokushi: int
    best: int
    best_types: tuple[str, ...]


def tiles_to_counts34(tiles: Iterable[Tile], *, strict: bool = True) -> list[int]:
    counts = [0] * 34
    for tile in tiles:
        index = tile.kind_index()
        counts[index] += 1
        if strict and counts[index] > 4:
            raise ValueError(f"Tile kind {index} appears more than four times.")
    return counts


def chiitoitsu_shanten(counts34: Sequence[int]) -> int:
    _validate_counts34_shape(counts34)
    pairs = sum(1 for count in counts34 if count >= 2)
    distinct = sum(1 for count in counts34 if count > 0)
    return 6 - pairs + max(0, 7 - distinct)


def kokushi_shanten(counts34: Sequence[int]) -> int:
    _validate_counts34_shape(counts34)
    unique_yaochu = sum(1 for index in YAOCHU_INDICES if counts34[index] > 0)
    has_pair = any(counts34[index] >= 2 for index in YAOCHU_INDICES)
    return 13 - unique_yaochu - int(has_pair)


def normal_shanten(
    counts34: Sequence[int],
    *,
    fixed_melds: int = 0,
) -> int:
    _validate_counts34_shape(counts34)
    _validate_fixed_melds(fixed_melds)
    counts_tuple = tuple(counts34)
    best = _normal_shanten_with_pair_choice(
        counts_tuple,
        pair=0,
        fixed_melds=fixed_melds,
    )

    for index, count in enumerate(counts_tuple):
        if count >= 2:
            mutable_counts = list(counts_tuple)
            mutable_counts[index] -= 2
            best = min(
                best,
                _normal_shanten_with_pair_choice(
                    tuple(mutable_counts),
                    pair=1,
                    fixed_melds=fixed_melds,
                ),
            )

    return best


def calculate_shanten(
    tiles: Iterable[Tile],
    *,
    fixed_melds: int = 0,
) -> ShantenResult:
    _validate_fixed_melds(fixed_melds)
    counts = tiles_to_counts34(tiles)
    normal = normal_shanten(counts, fixed_melds=fixed_melds)
    if fixed_melds:
        chiitoitsu = SPECIAL_HAND_SHANTEN_UNAVAILABLE
        kokushi = SPECIAL_HAND_SHANTEN_UNAVAILABLE
    else:
        chiitoitsu = chiitoitsu_shanten(counts)
        kokushi = kokushi_shanten(counts)
    values = {
        HAND_TYPE_NORMAL: normal,
        HAND_TYPE_CHIITOITSU: chiitoitsu,
        HAND_TYPE_KOKUSHI: kokushi,
    }
    best = min(values.values())
    best_types = tuple(name for name, value in values.items() if value == best)
    return ShantenResult(
        normal=normal,
        chiitoitsu=chiitoitsu,
        kokushi=kokushi,
        best=best,
        best_types=best_types,
    )


def _validate_counts34_shape(counts34: Sequence[int]) -> None:
    if len(counts34) != 34:
        raise ValueError(f"Expected 34 tile counts, got {len(counts34)}.")


def _validate_fixed_melds(fixed_melds: int) -> None:
    if isinstance(fixed_melds, bool) or not isinstance(fixed_melds, int):
        raise ValueError("fixed_melds must be an integer between 0 and 4.")
    if not 0 <= fixed_melds <= 4:
        raise ValueError("fixed_melds must be between 0 and 4.")


def _normal_shanten_with_pair_choice(
    counts34: tuple[int, ...],
    pair: int,
    fixed_melds: int,
) -> int:
    concealed_meld_slots = 4 - fixed_melds
    best = 8 - 2 * fixed_melds - pair
    for melds, taatsu in _extract_melds_and_taatsu(counts34):
        if melds > concealed_meld_slots:
            continue
        capped_taatsu = min(taatsu, concealed_meld_slots - melds)
        total_melds = fixed_melds + melds
        best = min(best, 8 - 2 * total_melds - capped_taatsu - pair)
    return best


@lru_cache(maxsize=None)
def _extract_melds_and_taatsu(counts34: tuple[int, ...]) -> tuple[tuple[int, int], ...]:
    first = next((index for index, count in enumerate(counts34) if count > 0), None)
    if first is None:
        return ((0, 0),)

    results: set[tuple[int, int]] = set()

    def add_subresults(updated_counts: list[int], meld_delta: int, taatsu_delta: int) -> None:
        for melds, taatsu in _extract_melds_and_taatsu(tuple(updated_counts)):
            results.add((melds + meld_delta, taatsu + taatsu_delta))

    counts = list(counts34)

    counts[first] -= 1
    add_subresults(counts, 0, 0)
    counts[first] += 1

    if counts[first] >= 3:
        counts[first] -= 3
        add_subresults(counts, 1, 0)
        counts[first] += 3

    if _can_start_sequence(first) and counts[first + 1] > 0 and counts[first + 2] > 0:
        counts[first] -= 1
        counts[first + 1] -= 1
        counts[first + 2] -= 1
        add_subresults(counts, 1, 0)
        counts[first] += 1
        counts[first + 1] += 1
        counts[first + 2] += 1

    if counts[first] >= 2:
        counts[first] -= 2
        add_subresults(counts, 0, 1)
        counts[first] += 2

    if _can_start_adjacent_taatsu(first) and counts[first + 1] > 0:
        counts[first] -= 1
        counts[first + 1] -= 1
        add_subresults(counts, 0, 1)
        counts[first] += 1
        counts[first + 1] += 1

    if _can_start_skip_taatsu(first) and counts[first + 2] > 0:
        counts[first] -= 1
        counts[first + 2] -= 1
        add_subresults(counts, 0, 1)
        counts[first] += 1
        counts[first + 2] += 1

    return tuple(results)


def _suit_rank(index: int) -> tuple[int, int] | None:
    if 0 <= index <= 26:
        return divmod(index, 9)
    return None


def _can_start_sequence(index: int) -> bool:
    suit_rank = _suit_rank(index)
    return suit_rank is not None and suit_rank[1] <= 6


def _can_start_adjacent_taatsu(index: int) -> bool:
    suit_rank = _suit_rank(index)
    return suit_rank is not None and suit_rank[1] <= 7


def _can_start_skip_taatsu(index: int) -> bool:
    suit_rank = _suit_rank(index)
    return suit_rank is not None and suit_rank[1] <= 6
