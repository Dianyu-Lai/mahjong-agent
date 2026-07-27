from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from mahjong_agent.protocol.tiles import HONORS, Tile


@dataclass(frozen=True, slots=True)
class PointResult:
    han: int
    fu: int
    yakuman_count: int
    limit_name: str | None
    base_points: int
    dealer: bool
    tsumo: bool
    kiriage_mangan: bool
    ron_payment: int | None
    tsumo_from_dealer: int | None
    tsumo_from_each_non_dealer: int | None
    hand_points: int
    kyotaku_points: int
    total_gain: int


@dataclass(frozen=True, slots=True)
class DoraCount:
    indicator_dora: int
    red_dora: int
    total: int


def calculate_points(
    *,
    han: int = 0,
    fu: int = 0,
    dealer: bool,
    tsumo: bool,
    honba: int = 0,
    kyotaku: int = 0,
    yakuman_count: int = 0,
    kazoe_yakuman: bool = True,
    kiriage_mangan: bool = False,
) -> PointResult:
    """Calculate standard four-player riichi payments from resolved han/fu.

    Yaku and fu decomposition deliberately belong outside this function. The
    caller must provide already resolved values or an explicit yakuman count.
    """

    if honba < 0 or kyotaku < 0:
        raise ValueError("honba and kyotaku must be non-negative.")
    if yakuman_count < 0:
        raise ValueError("yakuman_count must be non-negative.")
    if yakuman_count == 0:
        if han < 1:
            raise ValueError("han must be at least 1 without a yakuman.")
        if fu != 25 and (fu < 20 or fu % 10 != 0):
            raise ValueError("fu must be 25 or a multiple of 10 at least 20.")

    base_points, limit_name = _base_points(
        han=han,
        fu=fu,
        yakuman_count=yakuman_count,
        kazoe_yakuman=kazoe_yakuman,
        kiriage_mangan=kiriage_mangan,
    )
    kyotaku_points = kyotaku * 1000

    if not tsumo:
        multiplier = 6 if dealer else 4
        ron_payment = _ceil_100(base_points * multiplier) + honba * 300
        return PointResult(
            han=han,
            fu=fu,
            yakuman_count=yakuman_count,
            limit_name=limit_name,
            base_points=base_points,
            dealer=dealer,
            tsumo=False,
            kiriage_mangan=kiriage_mangan,
            ron_payment=ron_payment,
            tsumo_from_dealer=None,
            tsumo_from_each_non_dealer=None,
            hand_points=ron_payment,
            kyotaku_points=kyotaku_points,
            total_gain=ron_payment + kyotaku_points,
        )

    if dealer:
        each_payment = _ceil_100(base_points * 2) + honba * 100
        hand_points = each_payment * 3
        dealer_payment = None
        non_dealer_payment = each_payment
    else:
        dealer_payment = _ceil_100(base_points * 2) + honba * 100
        non_dealer_payment = _ceil_100(base_points) + honba * 100
        hand_points = dealer_payment + non_dealer_payment * 2

    return PointResult(
        han=han,
        fu=fu,
        yakuman_count=yakuman_count,
        limit_name=limit_name,
        base_points=base_points,
        dealer=dealer,
        tsumo=True,
        kiriage_mangan=kiriage_mangan,
        ron_payment=None,
        tsumo_from_dealer=dealer_payment,
        tsumo_from_each_non_dealer=non_dealer_payment,
        hand_points=hand_points,
        kyotaku_points=kyotaku_points,
        total_gain=hand_points + kyotaku_points,
    )


def count_dora(
    tiles: Iterable[Tile],
    indicators: Iterable[Tile],
) -> DoraCount:
    owned_tiles = list(tiles)
    indicator_dora = 0
    for indicator in indicators:
        dora_kind = dora_from_indicator(indicator).kind_index()
        indicator_dora += sum(
            tile.kind_index() == dora_kind for tile in owned_tiles
        )
    red_dora = sum(tile.red for tile in owned_tiles)
    return DoraCount(
        indicator_dora=indicator_dora,
        red_dora=red_dora,
        total=indicator_dora + red_dora,
    )


def dora_from_indicator(indicator: Tile) -> Tile:
    if not indicator.is_honor():
        assert indicator.rank is not None
        next_rank = 1 if indicator.rank == 9 else indicator.rank + 1
        return Tile(suit=indicator.suit, rank=next_rank)

    if indicator.suit in HONORS[:4]:
        index = HONORS[:4].index(indicator.suit)
        return Tile(suit=HONORS[:4][(index + 1) % 4])

    index = HONORS[4:].index(indicator.suit)
    return Tile(suit=HONORS[4:][(index + 1) % 3])


def point_result_to_dict(result: PointResult) -> dict:
    return {
        "han": result.han,
        "fu": result.fu,
        "yakuman_count": result.yakuman_count,
        "limit_name": result.limit_name,
        "base_points": result.base_points,
        "dealer": result.dealer,
        "tsumo": result.tsumo,
        "kiriage_mangan": result.kiriage_mangan,
        "ron_payment": result.ron_payment,
        "tsumo_from_dealer": result.tsumo_from_dealer,
        "tsumo_from_each_non_dealer": result.tsumo_from_each_non_dealer,
        "hand_points": result.hand_points,
        "kyotaku_points": result.kyotaku_points,
        "total_gain": result.total_gain,
    }


def _base_points(
    *,
    han: int,
    fu: int,
    yakuman_count: int,
    kazoe_yakuman: bool,
    kiriage_mangan: bool,
) -> tuple[int, str | None]:
    if yakuman_count:
        name = "yakuman" if yakuman_count == 1 else f"{yakuman_count}x_yakuman"
        return 8000 * yakuman_count, name
    if han >= 13 and kazoe_yakuman:
        return 8000, "kazoe_yakuman"
    if han >= 11:
        return 6000, "sanbaiman"
    if han >= 8:
        return 4000, "baiman"
    if han >= 6:
        return 3000, "haneman"

    uncapped = fu * (2 ** (han + 2))
    is_kiriage = kiriage_mangan and (
        (han == 4 and fu == 30)
        or (han == 3 and fu == 60)
    )
    if han >= 5 or uncapped >= 2000 or is_kiriage:
        return 2000, "mangan"
    return uncapped, None


def _ceil_100(value: int) -> int:
    return ((value + 99) // 100) * 100
