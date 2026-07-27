from __future__ import annotations

from dataclasses import dataclass

from mahjong_agent.protocol.tiles import HONORS, Tile
from mahjong_agent.rules.scoring import (
    DoraCount,
    PointResult,
    calculate_points,
    count_dora,
    point_result_to_dict,
)
from mahjong_agent.rules.shanten import calculate_shanten, tiles_to_counts34
from mahjong_agent.state.player_state import Meld


@dataclass(frozen=True, slots=True)
class WinningContext:
    winning_tile: Tile
    tsumo: bool
    dealer: bool
    seat_wind: str
    round_wind: str
    riichi: bool = False
    honba: int = 0
    kyotaku: int = 0
    dora_indicators: tuple[Tile, ...] = ()
    open_tanyao: bool = True
    kiriage_mangan: bool = False
    double_wind_pair_fu: int = 4

    def __post_init__(self) -> None:
        if self.seat_wind not in HONORS[:4]:
            raise ValueError(f"seat_wind must be E/S/W/N, got {self.seat_wind}.")
        if self.round_wind not in HONORS[:4]:
            raise ValueError(f"round_wind must be E/S/W/N, got {self.round_wind}.")
        if self.double_wind_pair_fu not in {2, 4}:
            raise ValueError("double_wind_pair_fu must be 2 or 4.")


@dataclass(frozen=True, slots=True)
class Yaku:
    name: str
    han: int


@dataclass(frozen=True, slots=True)
class HandValueResult:
    status: str
    coverage: str
    yaku: tuple[Yaku, ...]
    yaku_han: int
    dora: DoraCount
    total_han: int
    fu: int | None
    points: PointResult | None
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _Group:
    kind: str
    tile_kinds: tuple[int, ...]
    open: bool = False
    kan: bool = False


@dataclass(frozen=True, slots=True)
class _Decomposition:
    pair_kind: int
    groups: tuple[_Group, ...]


@dataclass(frozen=True, slots=True)
class _CandidateValue:
    yaku: tuple[Yaku, ...]
    fu: int
    points: PointResult


def evaluate_hand_value(
    concealed_tiles: list[Tile],
    melds: list[Meld],
    context: WinningContext,
) -> HandValueResult:
    """Evaluate a conservative common-yaku lower bound for a complete hand."""

    all_tiles = [*concealed_tiles]
    for meld in melds:
        all_tiles.extend(meld.tiles)
    dora = count_dora(all_tiles, context.dora_indicators)
    if len(concealed_tiles) + 3 * len(melds) != 14:
        return _empty_result(
            "invalid_context",
            dora,
            "invalid_effective_tile_count",
        )
    if any(count > 4 for count in tiles_to_counts34(all_tiles, strict=False)):
        return _empty_result(
            "invalid_context",
            dora,
            "more_than_four_copies",
        )
    if not any(
        tile.same_kind(context.winning_tile) for tile in concealed_tiles
    ):
        return _empty_result(
            "invalid_context",
            dora,
            "winning_tile_not_in_concealed_hand",
        )
    fixed_melds = len(melds)
    if calculate_shanten(concealed_tiles, fixed_melds=fixed_melds).best != -1:
        return _empty_result(
            "not_complete",
            dora,
            "hand_is_not_complete",
        )

    menzen = all(meld.type == "ankan" for meld in melds)
    if context.riichi and not menzen:
        return _empty_result(
            "invalid_context",
            dora,
            "riichi_requires_closed_hand",
        )
    candidates: list[_CandidateValue] = []

    if not melds and _is_chiitoitsu(concealed_tiles):
        yaku = _context_yaku(context, menzen=True)
        yaku.append(Yaku("chiitoitsu", 2))
        yaku.extend(
            _tile_composition_yaku(
                all_tiles,
                menzen=True,
                allow_open_tanyao=context.open_tanyao,
            )
        )
        candidate = _candidate_value(
            yaku,
            fu=25,
            dora=dora,
            context=context,
        )
        if candidate is not None:
            candidates.append(candidate)

    decompositions = _standard_decompositions(concealed_tiles, melds)
    for decomposition in decompositions:
        placements = _winning_placements(
            decomposition,
            context.winning_tile.kind_index(),
        )
        for placement in placements:
            yaku = _standard_yaku(
                decomposition,
                melds,
                all_tiles,
                context,
                menzen,
                placement,
            )
            fu = _calculate_fu(
                decomposition,
                melds,
                context,
                menzen,
                placement,
                yaku,
            )
            candidate = _candidate_value(
                yaku,
                fu=fu,
                dora=dora,
                context=context,
            )
            if candidate is not None:
                candidates.append(candidate)

    if not candidates:
        return HandValueResult(
            status="no_supported_yaku",
            coverage="common_yaku_lower_bound_v0",
            yaku=(),
            yaku_han=0,
            dora=dora,
            total_han=dora.total,
            fu=None,
            points=None,
            warnings=(
                "unimplemented_yaku_may_exist",
                "dora_do_not_establish_yaku",
            ),
        )

    best = max(
        candidates,
        key=lambda candidate: (
            candidate.points.total_gain,
            sum(yaku.han for yaku in candidate.yaku),
            candidate.fu,
        ),
    )
    yaku_han = sum(item.han for item in best.yaku)
    return HandValueResult(
        status="ok",
        coverage="common_yaku_lower_bound_v0",
        yaku=best.yaku,
        yaku_han=yaku_han,
        dora=dora,
        total_han=yaku_han + dora.total,
        fu=best.fu,
        points=best.points,
        warnings=("unimplemented_yaku_may_increase_value",),
    )


def hand_value_result_to_dict(result: HandValueResult) -> dict:
    return {
        "status": result.status,
        "coverage": result.coverage,
        "yaku": [
            {"name": item.name, "han": item.han}
            for item in result.yaku
        ],
        "yaku_han": result.yaku_han,
        "dora": {
            "indicator_dora": result.dora.indicator_dora,
            "red_dora": result.dora.red_dora,
            "total": result.dora.total,
        },
        "total_han": result.total_han,
        "fu": result.fu,
        "points": (
            point_result_to_dict(result.points)
            if result.points is not None
            else None
        ),
        "warnings": list(result.warnings),
    }


def _candidate_value(
    yaku: list[Yaku],
    *,
    fu: int,
    dora: DoraCount,
    context: WinningContext,
) -> _CandidateValue | None:
    yaku_han = sum(item.han for item in yaku)
    if yaku_han == 0:
        return None
    points = calculate_points(
        han=yaku_han + dora.total,
        fu=fu,
        dealer=context.dealer,
        tsumo=context.tsumo,
        honba=context.honba,
        kyotaku=context.kyotaku,
        kiriage_mangan=context.kiriage_mangan,
    )
    return _CandidateValue(
        yaku=tuple(yaku),
        fu=fu,
        points=points,
    )


def _empty_result(
    status: str,
    dora: DoraCount,
    warning: str,
) -> HandValueResult:
    return HandValueResult(
        status=status,
        coverage="common_yaku_lower_bound_v0",
        yaku=(),
        yaku_han=0,
        dora=dora,
        total_han=dora.total,
        fu=None,
        points=None,
        warnings=(warning,),
    )


def _context_yaku(context: WinningContext, *, menzen: bool) -> list[Yaku]:
    yaku = []
    if context.riichi and menzen:
        yaku.append(Yaku("riichi", 1))
    if context.tsumo and menzen:
        yaku.append(Yaku("menzen_tsumo", 1))
    return yaku


def _tile_composition_yaku(
    tiles: list[Tile],
    *,
    menzen: bool,
    allow_open_tanyao: bool,
) -> list[Yaku]:
    yaku = []
    if all(not tile.is_yaochu() for tile in tiles) and (
        menzen or allow_open_tanyao
    ):
        yaku.append(Yaku("tanyao", 1))

    suits = {tile.suit for tile in tiles if not tile.is_honor()}
    has_honor = any(tile.is_honor() for tile in tiles)
    if len(suits) == 1:
        if has_honor:
            yaku.append(Yaku("honitsu", 3 if menzen else 2))
        else:
            yaku.append(Yaku("chinitsu", 6 if menzen else 5))
    if all(tile.is_yaochu() for tile in tiles):
        yaku.append(Yaku("honroutou", 2))
    return yaku


def _standard_yaku(
    decomposition: _Decomposition,
    melds: list[Meld],
    all_tiles: list[Tile],
    context: WinningContext,
    menzen: bool,
    placement: tuple[str, int | None],
) -> list[Yaku]:
    yaku = _context_yaku(context, menzen=menzen)
    yaku.extend(
        _tile_composition_yaku(
            all_tiles,
            menzen=menzen,
            allow_open_tanyao=context.open_tanyao,
        )
    )

    groups = [*decomposition.groups, *(_meld_group(meld) for meld in melds)]
    if all(group.kind == "triplet" for group in groups):
        yaku.append(Yaku("toitoi", 2))

    value_triplets = [
        group.tile_kinds[0]
        for group in groups
        if group.kind == "triplet" and group.tile_kinds[0] >= 27
    ]
    for honor_kind in value_triplets:
        honor = HONORS[honor_kind - 27]
        if honor in HONORS[4:]:
            yaku.append(Yaku(f"yakuhai_{honor}", 1))
        if honor == context.seat_wind:
            yaku.append(Yaku("yakuhai_seat_wind", 1))
        if honor == context.round_wind:
            yaku.append(Yaku("yakuhai_round_wind", 1))

    if _is_pinfu(decomposition, melds, context, menzen, placement):
        yaku.append(Yaku("pinfu", 1))

    if menzen:
        sequence_counts: dict[tuple[int, ...], int] = {}
        for group in groups:
            if group.kind == "sequence":
                sequence_counts[group.tile_kinds] = (
                    sequence_counts.get(group.tile_kinds, 0) + 1
                )
        pairs = sum(count // 2 for count in sequence_counts.values())
        if pairs >= 2:
            yaku.append(Yaku("ryanpeikou", 3))
        elif pairs == 1:
            yaku.append(Yaku("iipeikou", 1))
    return yaku


def _calculate_fu(
    decomposition: _Decomposition,
    melds: list[Meld],
    context: WinningContext,
    menzen: bool,
    placement: tuple[str, int | None],
    yaku: list[Yaku],
) -> int:
    yaku_names = {item.name for item in yaku}
    if "pinfu" in yaku_names and context.tsumo:
        return 20

    fu = 20
    if menzen and not context.tsumo:
        fu += 10
    if context.tsumo:
        fu += 2

    pair_honor = (
        HONORS[decomposition.pair_kind - 27]
        if decomposition.pair_kind >= 27
        else None
    )
    if pair_honor in HONORS[4:]:
        fu += 2
    if (
        pair_honor == context.seat_wind
        and pair_honor == context.round_wind
    ):
        fu += context.double_wind_pair_fu
    elif pair_honor in {context.seat_wind, context.round_wind}:
        fu += 2

    placement_kind, placement_index = placement
    for index, group in enumerate(decomposition.groups):
        if group.kind != "triplet":
            continue
        opened_by_ron = (
            not context.tsumo
            and placement_kind == "group"
            and placement_index == index
        )
        fu += _group_fu(
            group,
            open_group=opened_by_ron,
        )
    for meld in melds:
        group = _meld_group(meld)
        fu += _group_fu(group, open_group=group.open)

    if placement_kind in {"pair", "kanchan", "penchan"}:
        fu += 2
    if fu == 20 and not context.tsumo:
        return 30
    return ((fu + 9) // 10) * 10


def _group_fu(group: _Group, *, open_group: bool) -> int:
    terminal_or_honor = _is_terminal_or_honor_kind(group.tile_kinds[0])
    if group.kan:
        return 16 if open_group and terminal_or_honor else (
            8 if open_group else (32 if terminal_or_honor else 16)
        )
    return 4 if open_group and terminal_or_honor else (
        2 if open_group else (8 if terminal_or_honor else 4)
    )


def _is_pinfu(
    decomposition: _Decomposition,
    melds: list[Meld],
    context: WinningContext,
    menzen: bool,
    placement: tuple[str, int | None],
) -> bool:
    if not menzen:
        return False
    if melds:
        return False
    if any(group.kind != "sequence" for group in decomposition.groups):
        return False
    if _pair_is_value(decomposition.pair_kind, context):
        return False
    return placement[0] == "ryanmen"


def _pair_is_value(pair_kind: int, context: WinningContext) -> bool:
    if pair_kind < 27:
        return False
    honor = HONORS[pair_kind - 27]
    return (
        honor in HONORS[4:]
        or honor == context.seat_wind
        or honor == context.round_wind
    )


def _is_chiitoitsu(tiles: list[Tile]) -> bool:
    counts = tiles_to_counts34(tiles)
    return sum(count == 2 for count in counts) == 7


def _standard_decompositions(
    concealed_tiles: list[Tile],
    melds: list[Meld],
) -> list[_Decomposition]:
    required_groups = 4 - len(melds)
    if required_groups < 0:
        return []
    counts = tiles_to_counts34(concealed_tiles)
    results: set[_Decomposition] = set()
    for pair_kind, count in enumerate(counts):
        if count < 2:
            continue
        remaining = list(counts)
        remaining[pair_kind] -= 2
        for groups in _extract_groups(remaining, required_groups):
            results.add(
                _Decomposition(
                    pair_kind=pair_kind,
                    groups=tuple(groups),
                )
            )
    return sorted(
        results,
        key=lambda item: (
            item.pair_kind,
            tuple((group.kind, group.tile_kinds) for group in item.groups),
        ),
    )


def _extract_groups(
    counts: list[int],
    groups_remaining: int,
) -> list[list[_Group]]:
    if groups_remaining == 0:
        return [[]] if not any(counts) else []
    try:
        first = next(index for index, count in enumerate(counts) if count)
    except StopIteration:
        return []

    results = []
    if counts[first] >= 3:
        counts[first] -= 3
        for tail in _extract_groups(counts, groups_remaining - 1):
            results.append(
                [_Group("triplet", (first, first, first)), *tail]
            )
        counts[first] += 3

    rank = first % 9
    if first < 27 and rank <= 6 and counts[first + 1] and counts[first + 2]:
        counts[first] -= 1
        counts[first + 1] -= 1
        counts[first + 2] -= 1
        for tail in _extract_groups(counts, groups_remaining - 1):
            results.append(
                [_Group("sequence", (first, first + 1, first + 2)), *tail]
            )
        counts[first] += 1
        counts[first + 1] += 1
        counts[first + 2] += 1
    return results


def _winning_placements(
    decomposition: _Decomposition,
    winning_kind: int,
) -> list[tuple[str, int | None]]:
    placements: list[tuple[str, int | None]] = []
    if decomposition.pair_kind == winning_kind:
        placements.append(("pair", None))
    for index, group in enumerate(decomposition.groups):
        if winning_kind not in group.tile_kinds:
            continue
        if group.kind == "triplet":
            placements.append(("group", index))
            continue
        first = group.tile_kinds[0]
        rank = winning_kind % 9 + 1
        first_rank = first % 9 + 1
        if rank == first_rank + 1:
            wait = "kanchan"
        elif first_rank == 1 and rank == 3:
            wait = "penchan"
        elif first_rank == 7 and rank == 7:
            wait = "penchan"
        else:
            wait = "ryanmen"
        placements.append((wait, index))
    return placements or [("unknown", None)]


def _meld_group(meld: Meld) -> _Group:
    kinds = tuple(sorted(tile.kind_index() for tile in meld.tiles))
    if meld.type == "chi":
        return _Group("sequence", kinds, open=True)
    return _Group(
        "triplet",
        kinds,
        open=meld.type != "ankan",
        kan=meld.type in {"ankan", "daiminkan", "kakan"},
    )


def _is_terminal_or_honor_kind(kind: int) -> bool:
    return kind >= 27 or kind % 9 in {0, 8}
