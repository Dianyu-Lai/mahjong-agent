from __future__ import annotations

from dataclasses import dataclass

from mahjong_agent.protocol.tiles import kind_index_to_mjai
from mahjong_agent.rules.shanten import ShantenResult, calculate_shanten
from mahjong_agent.rules.ukeire import (
    Ukeire,
    Wait,
    calculate_ukeire,
    find_waits,
    total_ukeire_tiles,
)
from mahjong_agent.state.table_state import TableState


@dataclass(frozen=True, slots=True)
class RuleAnalysisResult:
    actor: int
    shanten: ShantenResult
    waits: list[Wait]
    ukeire: list[Ukeire]
    total_ukeire: int


class RuleAnalyzer:
    def analyze_player(self, table: TableState, actor: int) -> RuleAnalysisResult:
        if not 0 <= actor < len(table.players):
            raise ValueError(f"actor must be a valid player seat, got {actor}.")

        hand = table.players[actor].hand
        visible_counts = _table_visible_counts34(table)
        shanten = calculate_shanten(hand)

        waits: list[Wait] = []
        ukeire: list[Ukeire] = []
        if shanten.best == 0:
            waits = find_waits(hand, visible_counts)
        elif shanten.best >= 1:
            ukeire = calculate_ukeire(hand, visible_counts)

        return RuleAnalysisResult(
            actor=actor,
            shanten=shanten,
            waits=waits,
            ukeire=ukeire,
            total_ukeire=total_ukeire_tiles(ukeire),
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
        "waits": [
            {
                "tile": kind_index_to_mjai(wait.tile_kind),
                "tile_kind": wait.tile_kind,
                "remaining": wait.remaining,
            }
            for wait in result.waits
        ],
        "ukeire": [
            {
                "tile": kind_index_to_mjai(item.tile_kind),
                "tile_kind": item.tile_kind,
                "remaining": item.remaining,
                "resulting_shanten": item.resulting_shanten,
            }
            for item in result.ukeire
        ],
        "total_ukeire": result.total_ukeire,
    }


def _table_visible_counts34(table: TableState) -> list[int]:
    counts = [0] * 34
    for tile_kind, count in table.visible_tiles.items():
        if 0 <= tile_kind < 34:
            counts[tile_kind] = count
    return counts
