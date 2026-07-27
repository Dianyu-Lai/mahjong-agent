from __future__ import annotations

from dataclasses import dataclass, replace

from mahjong_agent.protocol.tiles import HONORS, Tile, kind_index_to_mjai
from mahjong_agent.rules.hand_value import (
    HandValueResult,
    WinningContext,
    evaluate_hand_value,
    hand_value_result_to_dict,
)
from mahjong_agent.rules.ukeire import find_waits, tile_from_kind
from mahjong_agent.state.player_state import Meld


@dataclass(frozen=True, slots=True)
class WaitValueContext:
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


@dataclass(frozen=True, slots=True)
class WaitValueEstimate:
    tile_kind: int
    remaining: int
    ron: HandValueResult
    tsumo: HandValueResult
    assumptions: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class WaitValueScenario:
    name: str
    riichi: bool
    estimates: tuple[WaitValueEstimate, ...]


def evaluate_wait_value_scenarios(
    concealed_tiles: list[Tile],
    melds: list[Meld],
    context: WaitValueContext,
    visible_counts34: list[int] | None = None,
    *,
    include_riichi_hypothetical: bool = False,
) -> tuple[WaitValueScenario, ...]:
    scenarios = [
        WaitValueScenario(
            name="current",
            riichi=context.riichi,
            estimates=evaluate_wait_values(
                concealed_tiles,
                melds,
                context,
                visible_counts34,
            ),
        )
    ]
    if include_riichi_hypothetical and not context.riichi:
        scenarios.append(
            WaitValueScenario(
                name="riichi_hypothetical",
                riichi=True,
                estimates=evaluate_wait_values(
                    concealed_tiles,
                    melds,
                    replace(context, riichi=True),
                    visible_counts34,
                ),
            )
        )
    return tuple(scenarios)


def evaluate_wait_values(
    concealed_tiles: list[Tile],
    melds: list[Meld],
    context: WaitValueContext,
    visible_counts34: list[int] | None = None,
) -> tuple[WaitValueEstimate, ...]:
    waits = find_waits(
        concealed_tiles,
        visible_counts34,
        fixed_melds=len(melds),
    )
    estimates = []
    for wait in waits:
        winning_tile = tile_from_kind(wait.tile_kind)
        complete_hand = [*concealed_tiles, winning_tile]
        base = WinningContext(
            winning_tile=winning_tile,
            tsumo=False,
            dealer=context.dealer,
            seat_wind=context.seat_wind,
            round_wind=context.round_wind,
            riichi=context.riichi,
            honba=context.honba,
            kyotaku=context.kyotaku,
            dora_indicators=context.dora_indicators,
            open_tanyao=context.open_tanyao,
            kiriage_mangan=context.kiriage_mangan,
            double_wind_pair_fu=context.double_wind_pair_fu,
        )
        assumptions = (
            ("winning_five_assumed_non_red",)
            if wait.tile_kind % 9 == 4 and wait.tile_kind < 27
            else ()
        )
        estimates.append(
            WaitValueEstimate(
                tile_kind=wait.tile_kind,
                remaining=wait.remaining,
                ron=evaluate_hand_value(complete_hand, melds, base),
                tsumo=evaluate_hand_value(
                    complete_hand,
                    melds,
                    replace(base, tsumo=True),
                ),
                assumptions=assumptions,
            )
        )
    return tuple(estimates)


def wait_value_estimate_to_dict(result: WaitValueEstimate) -> dict:
    return {
        "tile": kind_index_to_mjai(result.tile_kind),
        "tile_kind": result.tile_kind,
        "remaining": result.remaining,
        "ron": hand_value_result_to_dict(result.ron),
        "tsumo": hand_value_result_to_dict(result.tsumo),
        "assumptions": list(result.assumptions),
    }


def wait_value_scenario_to_dict(result: WaitValueScenario) -> dict:
    return {
        "name": result.name,
        "riichi": result.riichi,
        "estimates": [
            wait_value_estimate_to_dict(item) for item in result.estimates
        ],
    }
