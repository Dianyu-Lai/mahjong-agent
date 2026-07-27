from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Iterable, Sequence

from mahjong_agent.protocol.tiles import HONORS, Tile
from mahjong_agent.rules.shanten import calculate_shanten, tiles_to_counts34


@dataclass(frozen=True, slots=True)
class Wait:
    tile_kind: int
    remaining: int


@dataclass(frozen=True, slots=True)
class Ukeire:
    tile_kind: int
    remaining: int
    resulting_shanten: int


def find_waits(
    tiles: Iterable[Tile],
    visible_counts34: Sequence[int] | None = None,
    *,
    fixed_melds: int = 0,
) -> list[Wait]:
    hand = list(tiles)
    own_counts = tiles_to_counts34(hand)
    visible_counts = _visible_counts(visible_counts34)
    waits = []

    for tile_kind in range(34):
        remaining = _remaining_count(tile_kind, own_counts, visible_counts)
        if remaining <= 0:
            continue
        candidate_hand = [*hand, tile_from_kind(tile_kind)]
        if calculate_shanten(candidate_hand, fixed_melds=fixed_melds).best == -1:
            waits.append(Wait(tile_kind=tile_kind, remaining=remaining))

    return sorted(waits, key=lambda wait: wait.tile_kind)


def calculate_ukeire(
    tiles: Iterable[Tile],
    visible_counts34: Sequence[int] | None = None,
    *,
    fixed_melds: int = 0,
) -> list[Ukeire]:
    hand = list(tiles)
    current_shanten = calculate_shanten(hand, fixed_melds=fixed_melds).best
    own_counts = tiles_to_counts34(hand)
    visible_counts = _visible_counts(visible_counts34)
    ukeire = []

    for tile_kind in range(34):
        remaining = _remaining_count(tile_kind, own_counts, visible_counts)
        if remaining <= 0:
            continue
        candidate_hand = [*hand, tile_from_kind(tile_kind)]
        resulting_shanten = calculate_shanten(
            candidate_hand,
            fixed_melds=fixed_melds,
        ).best
        if resulting_shanten < current_shanten:
            ukeire.append(
                Ukeire(
                    tile_kind=tile_kind,
                    remaining=remaining,
                    resulting_shanten=resulting_shanten,
                )
            )

    return sorted(ukeire, key=lambda item: (item.resulting_shanten, item.tile_kind))


def total_ukeire_tiles(ukeire: Sequence[Ukeire]) -> int:
    return sum(item.remaining for item in ukeire)


def tile_from_kind(tile_kind: int) -> Tile:
    if 0 <= tile_kind <= 8:
        return Tile(suit="m", rank=tile_kind + 1)
    if 9 <= tile_kind <= 17:
        return Tile(suit="p", rank=tile_kind - 8)
    if 18 <= tile_kind <= 26:
        return Tile(suit="s", rank=tile_kind - 17)
    if 27 <= tile_kind <= 33:
        return Tile(suit=HONORS[tile_kind - 27])
    raise ValueError(f"tile_kind must be 0-33, got {tile_kind}.")


def _visible_counts(visible_counts34: Sequence[int] | None) -> list[int]:
    if visible_counts34 is None:
        return [0] * 34
    if len(visible_counts34) != 34:
        raise ValueError(f"Expected 34 visible counts, got {len(visible_counts34)}.")
    return list(visible_counts34)


def _remaining_count(
    tile_kind: int, own_counts: Sequence[int], visible_counts: Sequence[int]
) -> int:
    return max(0, 4 - own_counts[tile_kind] - visible_counts[tile_kind])
