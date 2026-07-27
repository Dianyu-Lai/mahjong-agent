from __future__ import annotations

from typing import Any

from mahjong_agent.protocol.tiles import Tile, kind_index_to_mjai
from mahjong_agent.rules.discards import DiscardOption, analyze_discards
from mahjong_agent.rules.context import (
    analysis_context_audit_to_dict,
    passive_hand_context_audit,
)
from mahjong_agent.rules.analyzer import RuleAnalyzer, rule_analysis_to_dict
from mahjong_agent.sources.screen_table_observation import observed_table_from_dict
from mahjong_agent.rules.shanten import ShantenResult, calculate_shanten
from mahjong_agent.rules.ukeire import Ukeire, Wait, calculate_ukeire, find_waits


def analyze_recognized_hand(
    hand: list[str],
    *,
    fixed_melds: int | None = 0,
    top_discard_options: int = 5,
    observed_context: dict[str, Any] | None = None,
    actor: int = 0,
) -> dict[str, Any]:
    """Analyze a recognized concealed hand without inventing table events.

    The result deliberately uses own-hand visibility only. It is suitable for
    a passive screen-observation smoke test, not full gameplay evaluation.
    """

    if fixed_melds is not None and (
        isinstance(fixed_melds, bool) or not 0 <= fixed_melds <= 4
    ):
        raise ValueError("fixed_melds must be None or an integer between 0 and 4.")
    if top_discard_options < 1:
        raise ValueError("top_discard_options must be at least 1.")

    context_audit = analysis_context_audit_to_dict(passive_hand_context_audit())
    tiles = [Tile.from_mjai(tile) for tile in hand]
    fixed_melds_inferred = fixed_melds is None
    if fixed_melds is None:
        fixed_melds = infer_fixed_melds(len(tiles))
        if fixed_melds is None:
            return {
                "status": "not_ready",
                "hand": list(hand),
                "tile_count": len(tiles),
                "fixed_melds": None,
                "fixed_melds_source": "unresolved",
                "visibility": "own_hand_only",
                "context_audit": context_audit,
                "reason": "cannot_infer_fixed_melds",
                "expected_tile_counts": valid_concealed_tile_counts(),
            }
    # Validates that red and normal variants combined do not exceed four.
    calculate_shanten(tiles, fixed_melds=fixed_melds)

    waiting_count = 13 - 3 * fixed_melds
    draw_count = waiting_count + 1
    base: dict[str, Any] = {
        "status": "ready",
        "hand": list(hand),
        "tile_count": len(tiles),
        "fixed_melds": fixed_melds,
        "visibility": "own_hand_only",
        "context_audit": context_audit,
    }
    if fixed_melds_inferred:
        base["fixed_melds_source"] = "inferred_from_concealed_tile_count"

    if len(tiles) not in {waiting_count, draw_count}:
        return {
            **base,
            "status": "not_ready",
            "reason": "unexpected_concealed_tile_count",
            "expected_tile_counts": [waiting_count, draw_count],
        }

    if len(tiles) == draw_count:
        options = analyze_discards(tiles, fixed_melds=fixed_melds)
        result = {
            **base,
            "phase": "draw",
            "best_shanten": options[0].shanten.best if options else None,
            "discard_option_count": len(options),
            "discard_options": [
                _discard_option_to_dict(option, rank=index + 1)
                for index, option in enumerate(options[:top_discard_options])
            ],
        }
        return _with_observed_context(
            result,
            observed_context=observed_context,
            tiles=tiles,
            actor=actor,
        )

    shanten = calculate_shanten(tiles, fixed_melds=fixed_melds)
    waits = find_waits(tiles, fixed_melds=fixed_melds) if shanten.best == 0 else []
    ukeire = (
        calculate_ukeire(tiles, fixed_melds=fixed_melds)
        if shanten.best >= 1
        else []
    )
    result = {
        **base,
        "phase": "waiting",
        "shanten": _shanten_to_dict(shanten),
        "waits": [_wait_to_dict(wait) for wait in waits],
        "ukeire": [_ukeire_to_dict(item) for item in ukeire],
        "total_effective_tiles": sum(
            item.remaining for item in (waits if waits else ukeire)
        ),
    }
    return _with_observed_context(
        result,
        observed_context=observed_context,
        tiles=tiles,
        actor=actor,
    )


def _with_observed_context(
    result: dict[str, Any],
    *,
    observed_context: dict[str, Any] | None,
    tiles: list[Tile],
    actor: int,
) -> dict[str, Any]:
    if observed_context is None:
        return result
    table = observed_table_from_dict(observed_context, hand=tiles, actor=actor)
    rule_analysis = rule_analysis_to_dict(
        RuleAnalyzer().analyze_player(table, actor)
    )
    return {
        **result,
        "visibility": "own_hand_plus_observed_context",
        "context_audit": rule_analysis["context_audit"],
        "table_analysis": rule_analysis,
    }


def infer_fixed_melds(tile_count: int) -> int | None:
    """Infer completed melds from a stable concealed-hand tile count."""

    for fixed_melds in range(5):
        waiting_count = 13 - 3 * fixed_melds
        if tile_count in {waiting_count, waiting_count + 1}:
            return fixed_melds
    return None


def valid_concealed_tile_counts() -> list[int]:
    return sorted(
        {
            count
            for fixed_melds in range(5)
            for count in (13 - 3 * fixed_melds, 14 - 3 * fixed_melds)
        }
    )


def _discard_option_to_dict(option: DiscardOption, *, rank: int) -> dict[str, Any]:
    return {
        "rank": rank,
        "discard": option.tile.to_mjai(),
        "shanten": _shanten_to_dict(option.shanten),
        "waits": [_wait_to_dict(wait) for wait in option.waits],
        "ukeire": [_ukeire_to_dict(item) for item in option.ukeire],
        "total_effective_tiles": option.total_effective_tiles,
    }


def _shanten_to_dict(shanten: ShantenResult) -> dict[str, Any]:
    return {
        "best": shanten.best,
        "best_types": list(shanten.best_types),
        "normal": shanten.normal,
        "chiitoitsu": shanten.chiitoitsu,
        "kokushi": shanten.kokushi,
    }


def _wait_to_dict(wait: Wait) -> dict[str, Any]:
    return {"tile": kind_index_to_mjai(wait.tile_kind), "remaining": wait.remaining}


def _ukeire_to_dict(item: Ukeire) -> dict[str, Any]:
    return {
        "tile": kind_index_to_mjai(item.tile_kind),
        "remaining": item.remaining,
        "resulting_shanten": item.resulting_shanten,
    }
