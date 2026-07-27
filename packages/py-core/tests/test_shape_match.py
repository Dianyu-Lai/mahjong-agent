from mahjong_agent.review.shape_match import (
    match_engine_to_actual_action,
    match_recommendation_to_shape_options,
)


def option(tile: str, tile_kind: int, rank: int = 1) -> dict:
    return {
        "rank": rank,
        "tile": tile,
        "tile_kind": tile_kind,
        "resulting_shanten": 0,
        "best_types": ["normal"],
        "total_effective_tiles": 8,
        "wait_count": 2,
        "ukeire_kind_count": 0,
    }


def test_exact_recommendation_shape_match() -> None:
    result = match_recommendation_to_shape_options(
        {"action_type": "dahai", "tile": "9s"},
        [option("9s", 26)],
    )

    assert result["status"] == "exact"
    assert result["matched_option"]["rank"] == 1
    assert result["matched_option"]["total_effective_tiles"] == 8


def test_red_five_kind_match() -> None:
    result = match_recommendation_to_shape_options(
        {"action_type": "dahai", "tile": "5m"},
        [option("0m", 4)],
    )

    assert result["status"] == "kind"
    assert result["matched_option"]["tile"] == "0m"


def test_equivalent_red_five_spelling_is_exact_match() -> None:
    result = match_recommendation_to_shape_options(
        {"action_type": "dahai", "tile": "5mr"},
        [option("0m", 4)],
    )

    assert result["status"] == "exact"


def test_unmatched_discard_is_observable() -> None:
    result = match_recommendation_to_shape_options(
        {"action_type": "dahai", "tile": "1m"},
        [option("9s", 26)],
    )

    assert result == {
        "status": "unmatched",
        "action_type": "dahai",
        "recommended_tile": "1m",
        "recommended_tile_kind": 0,
    }


def test_non_discard_and_missing_options_are_not_evaluated() -> None:
    non_discard = match_recommendation_to_shape_options(
        {"action_type": "reach"},
        [option("9s", 26)],
    )
    unavailable = match_recommendation_to_shape_options(
        {"action_type": "dahai", "tile": "9s"},
        [],
    )

    assert non_discard["status"] == "not_applicable"
    assert unavailable["status"] == "not_available"


def test_missing_recommendation_has_no_match_record() -> None:
    assert match_recommendation_to_shape_options(None, [option("9s", 26)]) is None


def test_engine_actual_exact_kind_and_different() -> None:
    exact = match_engine_to_actual_action(
        {"action_type": "dahai", "tile": "9s"},
        {"action_type": "dahai", "tile": "9s"},
    )
    kind = match_engine_to_actual_action(
        {"action_type": "dahai", "tile": "5m"},
        {"action_type": "dahai", "tile": "0m"},
    )
    different = match_engine_to_actual_action(
        {"action_type": "dahai", "tile": "1m"},
        {"action_type": "dahai", "tile": "9s"},
    )

    assert exact["status"] == "exact"
    assert kind["status"] == "kind"
    assert different["status"] == "different"


def test_engine_actual_missing_and_non_discard_are_not_compared() -> None:
    assert (
        match_engine_to_actual_action(
            {"action_type": "dahai", "tile": "1m"},
            None,
        )
        is None
    )
    result = match_engine_to_actual_action(
        {"action_type": "reach"},
        {"action_type": "dahai", "tile": "1m"},
    )
    assert result["status"] == "not_applicable"
