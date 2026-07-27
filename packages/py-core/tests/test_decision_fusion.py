import pytest

from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.rules.decision_fusion import (
    DecisionFusionConfig,
    FusionWeights,
    build_discard_decision_advice,
    discard_decision_advice_to_dict,
)
from mahjong_agent.rules.defense import DiscardSafety, OpponentSafety
from mahjong_agent.rules.discards import DiscardOption
from mahjong_agent.rules.shanten import ShantenResult


def tile(value: str) -> Tile:
    return Tile.from_mjai(value)


def option(value: str, *, shanten: int, effective: int) -> DiscardOption:
    return DiscardOption(
        tile=tile(value),
        shanten=ShantenResult(
            normal=shanten,
            chiitoitsu=99,
            kokushi=99,
            best=shanten,
            best_types=("normal",),
        ),
        waits=[],
        ukeire=[],
        total_effective_tiles=effective,
    )


def safety(
    value: str,
    level: str,
    *,
    threat: str = "none",
) -> DiscardSafety:
    return DiscardSafety(
        tile=tile(value),
        priority_safety=level,
        priority_opponents=(1,),
        opponents=(
            OpponentSafety(
                opponent=1,
                threat=threat,
                safety=level,
                evidence=(),
            ),
        ),
    )


def test_fusion_weights_reject_invalid_values() -> None:
    with pytest.raises(ValueError, match="finite and non-negative"):
        FusionWeights(safety=-1)
    with pytest.raises(ValueError, match="At least one"):
        FusionWeights(0, 0, 0, 0)


def test_pareto_shortlist_keeps_tradeoffs_and_drops_dominated_option() -> None:
    options = [
        option("1m", shanten=0, effective=2),
        option("2m", shanten=1, effective=20),
        option("3m", shanten=1, effective=10),
    ]
    safety_items = [
        safety("1m", "no_evidence"),
        safety("2m", "confirmed_safe"),
        safety("3m", "no_evidence"),
    ]

    result = build_discard_decision_advice(options, safety_items)

    assert result is not None
    assert {item.tile.to_mjai() for item in result.candidates if item.pareto} == {
        "1m",
        "2m",
    }
    dominated = next(
        item for item in result.candidates if item.tile.to_mjai() == "3m"
    )
    assert not dominated.pareto


def test_threat_profile_uses_configured_safety_weight_and_components() -> None:
    options = [
        option("1m", shanten=1, effective=8),
        option("2m", shanten=1, effective=8),
    ]
    safety_items = [
        safety("1m", "no_evidence", threat="riichi"),
        safety("2m", "confirmed_safe", threat="riichi"),
    ]
    config = DecisionFusionConfig(
        normal=FusionWeights(safety=0),
        threat=FusionWeights(
            shanten=0,
            effective_tiles=0,
            wait_value=0,
            safety=5,
        ),
    )

    result = build_discard_decision_advice(
        options,
        safety_items,
        config=config,
    )
    data = discard_decision_advice_to_dict(result)

    assert result is not None
    assert result.profile == "threat"
    assert result.candidates[0].tile.to_mjai() == "2m"
    assert data is not None
    assert data["weights"]["safety"] == 5
    assert data["candidates"][0]["metrics"]["safety"] == {
        "raw": 3,
        "normalized": 1.0,
        "weight": 5,
        "contribution": 5.0,
    }


def test_red_and_normal_five_remain_distinct_candidates() -> None:
    result = build_discard_decision_advice(
        [
            option("5m", shanten=1, effective=8),
            option("0m", shanten=1, effective=8),
        ],
        [],
    )

    assert result is not None
    assert [item.tile.to_mjai() for item in result.candidates] == ["5m", "0m"]
