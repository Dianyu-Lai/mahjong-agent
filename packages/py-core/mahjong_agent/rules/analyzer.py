from __future__ import annotations

from dataclasses import dataclass

from mahjong_agent.protocol.tiles import kind_index_to_mjai
from mahjong_agent.rules.defense import (
    DiscardSafety,
    analyze_discard_safety,
    discard_safety_to_dict,
)
from mahjong_agent.rules.discards import DiscardOption, analyze_discards
from mahjong_agent.rules.shanten import ShantenResult, calculate_shanten
from mahjong_agent.rules.ukeire import (
    Ukeire,
    Wait,
    calculate_ukeire,
    find_waits,
    total_ukeire_tiles,
)
from mahjong_agent.rules.wait_value import (
    WaitValueContext,
    WaitValueScenario,
    evaluate_wait_values,
    wait_value_scenario_to_dict,
)
from mahjong_agent.state.table_state import TableState


@dataclass(frozen=True, slots=True)
class RuleAnalysisResult:
    actor: int
    shanten: ShantenResult
    waits: list[Wait]
    ukeire: list[Ukeire]
    total_ukeire: int
    discard_options: list[DiscardOption]
    discard_safety: list[DiscardSafety]
    wait_value_scenarios: list[WaitValueScenario]


class RuleAnalyzer:
    def analyze_player(self, table: TableState, actor: int) -> RuleAnalysisResult:
        if not 0 <= actor < len(table.players):
            raise ValueError(f"actor must be a valid player seat, got {actor}.")

        player = table.players[actor]
        hand = player.hand
        fixed_melds = len(player.melds)
        visible_counts = _table_visible_counts34(table)
        shanten = calculate_shanten(hand, fixed_melds=fixed_melds)

        waits: list[Wait] = []
        ukeire: list[Ukeire] = []
        discard_options: list[DiscardOption] = []
        wait_value_scenarios: list[WaitValueScenario] = []
        effective_tile_count = len(hand) + 3 * fixed_melds
        is_draw_phase = effective_tile_count % 3 == 2
        if shanten.best >= 0 and is_draw_phase:
            discard_options = analyze_discards(
                hand,
                visible_counts,
                fixed_melds=fixed_melds,
            )
        elif shanten.best == 0:
            waits = find_waits(
                hand,
                visible_counts,
                fixed_melds=fixed_melds,
            )
            wait_value_scenarios = _wait_value_scenarios(
                table,
                actor,
                visible_counts,
            )
        elif shanten.best >= 1:
            ukeire = calculate_ukeire(
                hand,
                visible_counts,
                fixed_melds=fixed_melds,
            )

        discard_safety = analyze_discard_safety(
            table,
            actor,
            [option.tile for option in discard_options],
        )

        return RuleAnalysisResult(
            actor=actor,
            shanten=shanten,
            waits=waits,
            ukeire=ukeire,
            total_ukeire=total_ukeire_tiles(ukeire),
            discard_options=discard_options,
            discard_safety=discard_safety,
            wait_value_scenarios=wait_value_scenarios,
        )


def rule_analysis_to_dict(result: RuleAnalysisResult) -> dict:
    return {
        "actor": result.actor,
        "shanten": {
            "normal": result.shanten.normal,
            "chiitoitsu": result.shanten.chiitoitsu,
            "kokushi": result.shanten.kokushi,
            "best": result.shanten.best,
            "best_types": list(result.shanten.best_types),
        },
        "waits": [_wait_to_dict(wait) for wait in result.waits],
        "ukeire": [_ukeire_to_dict(item) for item in result.ukeire],
        "total_ukeire": result.total_ukeire,
        "discard_options": [
            {
                "tile": option.tile.to_mjai(),
                "tile_kind": option.tile.kind_index(),
                "resulting_shanten": option.shanten.best,
                "best_types": list(option.shanten.best_types),
                "waits": [_wait_to_dict(wait) for wait in option.waits],
                "ukeire": [_ukeire_to_dict(item) for item in option.ukeire],
                "total_effective_tiles": option.total_effective_tiles,
            }
            for option in result.discard_options
        ],
        "discard_safety": [
            discard_safety_to_dict(item) for item in result.discard_safety
        ],
        "wait_value_scenarios": [
            wait_value_scenario_to_dict(item)
            for item in result.wait_value_scenarios
        ],
    }


def _wait_to_dict(wait: Wait) -> dict:
    return {
        "tile": kind_index_to_mjai(wait.tile_kind),
        "tile_kind": wait.tile_kind,
        "remaining": wait.remaining,
    }


def _ukeire_to_dict(item: Ukeire) -> dict:
    return {
        "tile": kind_index_to_mjai(item.tile_kind),
        "tile_kind": item.tile_kind,
        "remaining": item.remaining,
        "resulting_shanten": item.resulting_shanten,
    }


def _table_visible_counts34(table: TableState) -> list[int]:
    counts = [0] * 34
    for tile_kind, count in table.visible_tiles.items():
        if 0 <= tile_kind < 34:
            counts[tile_kind] = count
    return counts


def _wait_value_scenarios(
    table: TableState,
    actor: int,
    visible_counts: list[int],
) -> list[WaitValueScenario]:
    player = table.players[actor]
    if (
        table.oya is None
        or table.bakaze not in {"E", "S", "W", "N"}
        or player.wind not in {"E", "S", "W", "N"}
    ):
        return []

    is_riichi = player.riichi_declared or player.riichi_accepted
    base = WaitValueContext(
        dealer=actor == table.oya,
        seat_wind=player.wind,
        round_wind=table.bakaze,
        riichi=is_riichi,
        honba=table.honba,
        kyotaku=table.kyotaku,
        dora_indicators=tuple(table.dora_indicators),
    )
    scenarios = [
        WaitValueScenario(
            name="current",
            riichi=is_riichi,
            estimates=evaluate_wait_values(
                player.hand,
                player.melds,
                base,
                visible_counts,
            ),
        )
    ]
    menzen = all(meld.type == "ankan" for meld in player.melds)
    if menzen and not is_riichi:
        scenarios.append(
            WaitValueScenario(
                name="riichi_hypothetical",
                riichi=True,
                estimates=evaluate_wait_values(
                    player.hand,
                    player.melds,
                    WaitValueContext(
                        dealer=base.dealer,
                        seat_wind=base.seat_wind,
                        round_wind=base.round_wind,
                        riichi=True,
                        honba=base.honba,
                        kyotaku=base.kyotaku,
                        dora_indicators=base.dora_indicators,
                    ),
                    visible_counts,
                ),
            )
        )
    return scenarios
