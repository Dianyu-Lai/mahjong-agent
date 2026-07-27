from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.rules.shanten import ShantenResult, calculate_shanten
from mahjong_agent.rules.ukeire import (
    Ukeire,
    Wait,
    calculate_ukeire,
    find_waits,
    total_ukeire_tiles,
)


@dataclass(frozen=True, slots=True)
class DiscardOption:
    tile: Tile
    shanten: ShantenResult
    waits: list[Wait]
    ukeire: list[Ukeire]
    total_effective_tiles: int


def analyze_discards(
    tiles: Iterable[Tile],
    visible_counts34: Sequence[int] | None = None,
    *,
    fixed_melds: int = 0,
) -> list[DiscardOption]:
    """Analyze each distinct physical discard from a draw-phase hand.

    The hypothetical discard is added to visible counts before waits or ukeire
    are calculated. Red and non-red fives remain separate discard choices even
    though they share a 34-kind index.
    """

    hand = list(tiles)
    visible_counts = _visible_counts(visible_counts34)
    options: list[DiscardOption] = []
    seen: set[Tile] = set()

    for index, tile in enumerate(hand):
        if tile in seen:
            continue
        seen.add(tile)

        remaining_hand = [*hand[:index], *hand[index + 1 :]]
        resulting_shanten = calculate_shanten(
            remaining_hand,
            fixed_melds=fixed_melds,
        )
        post_discard_visible = list(visible_counts)
        post_discard_visible[tile.kind_index()] += 1

        waits: list[Wait] = []
        ukeire: list[Ukeire] = []
        if resulting_shanten.best == 0:
            waits = find_waits(
                remaining_hand,
                post_discard_visible,
                fixed_melds=fixed_melds,
            )
        elif resulting_shanten.best >= 1:
            ukeire = calculate_ukeire(
                remaining_hand,
                post_discard_visible,
                fixed_melds=fixed_melds,
            )

        total_effective_tiles = (
            sum(wait.remaining for wait in waits)
            if waits
            else total_ukeire_tiles(ukeire)
        )
        options.append(
            DiscardOption(
                tile=tile,
                shanten=resulting_shanten,
                waits=waits,
                ukeire=ukeire,
                total_effective_tiles=total_effective_tiles,
            )
        )

    return sorted(
        options,
        key=lambda option: (
            option.shanten.best,
            -option.total_effective_tiles,
            option.tile.kind_index(),
            option.tile.red,
        ),
    )


def _visible_counts(visible_counts34: Sequence[int] | None) -> list[int]:
    if visible_counts34 is None:
        return [0] * 34
    if len(visible_counts34) != 34:
        raise ValueError(f"Expected 34 visible counts, got {len(visible_counts34)}.")
    return list(visible_counts34)
