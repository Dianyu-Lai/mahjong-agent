from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from mahjong_agent.protocol.tiles import Tile


DISCARD_ACTIONS = {"dahai", "discard"}
MATCHED_OPTION_FIELDS = (
    "rank",
    "tile",
    "tile_kind",
    "resulting_shanten",
    "best_types",
    "total_effective_tiles",
    "wait_count",
    "ukeire_kind_count",
)


def match_recommendation_to_shape_options(
    recommendation: Mapping[str, Any] | None,
    discard_options: Sequence[Mapping[str, Any]],
) -> dict[str, Any] | None:
    if not isinstance(recommendation, Mapping) or not recommendation:
        return None

    action_type = _action_type(recommendation)
    recommended_tile = _string(recommendation.get("tile")) or _string(
        recommendation.get("pai")
    )
    canonical_tile, parsed_kind = _tile_identity(recommended_tile)
    recommended_kind = parsed_kind
    if recommended_kind is None:
        recommended_kind = _optional_int(recommendation.get("tile_kind"))

    base = {
        "action_type": action_type,
        "recommended_tile": recommended_tile,
        "recommended_tile_kind": recommended_kind,
    }
    if action_type not in DISCARD_ACTIONS:
        return _without_none({"status": "not_applicable", **base})
    if not discard_options:
        return _without_none({"status": "not_available", **base})

    exact_match: Mapping[str, Any] | None = None
    kind_match: Mapping[str, Any] | None = None
    for option in discard_options:
        option_tile = _string(option.get("tile"))
        option_canonical, option_parsed_kind = _tile_identity(option_tile)
        option_kind = option_parsed_kind
        if option_kind is None:
            option_kind = _optional_int(option.get("tile_kind"))
        if canonical_tile is not None and canonical_tile == option_canonical:
            exact_match = option
            break
        if (
            kind_match is None
            and recommended_kind is not None
            and recommended_kind == option_kind
        ):
            kind_match = option

    matched = exact_match or kind_match
    if matched is None:
        return _without_none({"status": "unmatched", **base})
    return _without_none(
        {
            "status": "exact" if exact_match is not None else "kind",
            **base,
            "matched_option": {
                field: matched[field]
                for field in MATCHED_OPTION_FIELDS
                if field in matched
            },
        }
    )


def match_engine_to_actual_action(
    recommendation: Mapping[str, Any] | None,
    actual_action: Mapping[str, Any] | None,
) -> dict[str, Any] | None:
    if not isinstance(recommendation, Mapping) or not recommendation:
        return None
    if not isinstance(actual_action, Mapping) or not actual_action:
        return None

    engine_action_type = _action_type(recommendation)
    actual_action_type = _action_type(actual_action)
    engine_tile = _string(recommendation.get("tile")) or _string(
        recommendation.get("pai")
    )
    actual_tile = _string(actual_action.get("tile")) or _string(
        actual_action.get("pai")
    )
    engine_canonical, engine_parsed_kind = _tile_identity(engine_tile)
    actual_canonical, actual_parsed_kind = _tile_identity(actual_tile)
    engine_kind = engine_parsed_kind
    if engine_kind is None:
        engine_kind = _optional_int(recommendation.get("tile_kind"))
    actual_kind = actual_parsed_kind
    if actual_kind is None:
        actual_kind = _optional_int(actual_action.get("tile_kind"))

    base = {
        "engine_action_type": engine_action_type,
        "actual_action_type": actual_action_type,
        "engine_tile": engine_tile,
        "actual_tile": actual_tile,
        "engine_tile_kind": engine_kind,
        "actual_tile_kind": actual_kind,
    }
    if engine_action_type not in DISCARD_ACTIONS or actual_action_type not in DISCARD_ACTIONS:
        return _without_none({"status": "not_applicable", **base})
    if engine_kind is None or actual_kind is None:
        return _without_none({"status": "not_available", **base})
    if engine_canonical is not None and engine_canonical == actual_canonical:
        status = "exact"
    elif engine_kind == actual_kind:
        status = "kind"
    else:
        status = "different"
    return _without_none({"status": status, **base})


def _tile_identity(value: str | None) -> tuple[str | None, int | None]:
    if value is None:
        return None, None
    try:
        tile = Tile.from_mjai(value)
    except ValueError:
        return None, None
    return tile.to_mjai(), tile.kind_index()


def _action_type(value: Mapping[str, Any]) -> str | None:
    action_type = _string(value.get("action_type")) or _string(value.get("type"))
    return action_type.casefold() if action_type is not None else None


def _string(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _optional_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _without_none(value: dict[str, Any]) -> dict[str, Any]:
    return {key: item for key, item in value.items() if item is not None}
