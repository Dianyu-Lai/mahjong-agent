from __future__ import annotations

from mahjong_agent.engines import (
    build_engine_request,
    normalize_mortal_response,
    parse_mortal_candidates,
)
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.state.table_state import TableState


def table_with_hand() -> TableState:
    table = TableState()
    table.update(
        MjaiEvent.from_dict(
            {
                "type": "start_kyoku",
                "bakaze": "E",
                "kyoku": 1,
                "honba": 0,
                "kyotaku": 0,
                "oya": 0,
                "scores": [25000, 25000, 25000, 25000],
                "tehais": [["4m", "5m", "1p", "2p"], [], [], []],
                "dora_marker": "4m",
            }
        )
    )
    return table


def request(request_id: str = "normalize-req"):
    return build_engine_request(table_with_hand(), actor=0, request_id=request_id)


def test_top_level_action_is_recommended_before_candidates() -> None:
    result = normalize_mortal_response(
        {
            "type": "mortal",
            "action": "4m",
            "score": 0.42,
            "candidates": [
                {"action": "5m", "score": 0.9, "rank": 1},
                {"action": "4m", "score": 0.42, "rank": 2},
            ],
            "metadata": {"model": "fixture-mortal"},
        },
        request("top-level"),
        engine_name="fixture-engine",
        engine_version="v0",
    )

    assert result.ok is True
    assert result.request_id == "top-level"
    assert result.diagnostics.status == "ok"
    assert result.decision is not None
    assert result.decision.engine_name == "fixture-engine"
    assert result.decision.engine_version == "v0"
    assert result.decision.recommended_action is not None
    assert result.decision.recommended_action.tile == "4m"
    assert result.decision.candidates[0].tile == "4m"
    assert result.decision.raw is not None
    assert result.decision.raw["metadata"] == {"model": "fixture-mortal"}
    assert result.decision.raw["engine_candidates"][0]["action"]["pai"] == "4m"


def test_alias_fields_and_metadata_are_preserved() -> None:
    result = normalize_mortal_response(
        {
            "best_action": {"action_type": "discard", "tile": "5m"},
            "q": 1.5,
            "actions": [
                {
                    "decision": {"type": "dahai", "pai": "4m"},
                    "value": 1.2,
                    "index": 3,
                    "info": {"label": "candidate-a"},
                }
            ],
            "meta": {"model": "fixture-alias"},
        },
        request("aliases"),
    )

    assert result.ok is True
    assert result.diagnostics.status == "ok"
    assert result.decision is not None
    assert result.decision.recommended_action is not None
    assert result.decision.recommended_action.action_type == "dahai"
    assert result.decision.recommended_action.tile == "5m"
    assert result.decision.confidence == 1.5
    assert result.decision.raw is not None
    assert result.decision.raw["metadata"] == {"model": "fixture-alias"}
    assert result.decision.raw["engine_candidates"][1]["metadata"] == {
        "label": "candidate-a"
    }


def test_candidates_only_response_falls_back_to_first_ranked_candidate() -> None:
    result = normalize_mortal_response(
        {
            "action_scores": {
                "5m": 0.25,
                "4m": 0.75,
            }
        },
        request("candidate-only"),
    )

    assert result.ok is True
    assert result.decision is not None
    assert result.decision.recommended_action is not None
    assert result.decision.recommended_action.tile == "4m"
    assert [candidate.tile for candidate in result.decision.candidates] == ["4m", "5m"]


def test_parse_candidates_preserves_rank_and_score() -> None:
    candidates = parse_mortal_candidates(
        {
            "candidates": [
                {"action": "5m", "score": 0.2, "rank": 4},
                {"action": "4m", "prob": 0.8, "index": 1},
            ]
        },
        request(),
    )

    assert [candidate.engine_candidate.rank for candidate in candidates] == [4, 1]
    assert [candidate.engine_candidate.score for candidate in candidates] == [0.2, 0.8]


def test_bad_candidate_is_ignored_with_warning() -> None:
    result = normalize_mortal_response(
        {
            "action": "4m",
            "candidates": [
                {"action": 123, "score": 0.5},
                {"action": "4m", "score": 0.4},
                {"action": "4m", "score": 0.3},
            ],
        },
        request("bad-candidate"),
    )

    assert result.ok is True
    assert result.diagnostics.status == "warning"
    assert any("non-object/non-string" in item for item in result.diagnostics.warnings)
    assert any("duplicate candidate" in item for item in result.diagnostics.warnings)


def test_nonfinite_score_is_ignored_with_warning() -> None:
    result = normalize_mortal_response(
        {
            "action": "4m",
            "score": float("nan"),
            "candidates": [{"action": "4m", "score": float("inf")}],
        },
        request("nonfinite"),
    )

    assert result.ok is True
    assert result.diagnostics.status == "warning"
    assert result.decision is not None
    assert result.decision.recommended_action is not None
    assert result.decision.recommended_action.score is None
    assert any("non-finite" in item for item in result.diagnostics.warnings)
    assert result.diagnostics.raw == {
        "action": "4m",
        "candidates": [{"action": "4m", "score": "inf"}],
        "score": "nan",
    }


def test_empty_or_unusable_response_becomes_invalid_response() -> None:
    empty = normalize_mortal_response({}, request("empty"))
    missing_action = normalize_mortal_response(
        {"type": "mortal", "candidates": [{"score": 0.5}]},
        request("missing"),
    )

    assert empty.ok is False
    assert empty.diagnostics.status == "invalid_response"
    assert missing_action.ok is False
    assert missing_action.diagnostics.status == "invalid_response"
    assert missing_action.diagnostics.errors
