from __future__ import annotations

from dataclasses import dataclass
from math import isfinite

from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.rules.defense import (
    SAFETY_ORDER,
    DiscardSafety,
)
from mahjong_agent.rules.discards import DiscardOption
from mahjong_agent.rules.wait_value import (
    WaitValueScenario,
    wait_value_scenario_to_dict,
)


@dataclass(frozen=True, slots=True)
class FusionWeights:
    shanten: float = 4.0
    effective_tiles: float = 2.0
    wait_value: float = 1.0
    safety: float = 1.0

    def __post_init__(self) -> None:
        values = (
            self.shanten,
            self.effective_tiles,
            self.wait_value,
            self.safety,
        )
        if any(not isfinite(value) or value < 0 for value in values):
            raise ValueError("Fusion weights must be finite and non-negative.")
        if sum(values) <= 0:
            raise ValueError("At least one fusion weight must be positive.")


@dataclass(frozen=True, slots=True)
class DecisionFusionConfig:
    normal: FusionWeights = FusionWeights()
    threat: FusionWeights = FusionWeights(safety=3.0)


@dataclass(frozen=True, slots=True)
class FusionMetric:
    raw: int | None
    normalized: float
    weight: float
    contribution: float


@dataclass(frozen=True, slots=True)
class DiscardAdviceCandidate:
    tile: Tile
    resulting_shanten: int
    effective_tiles: int
    wait_count: int
    value_scenario: str | None
    best_point_lower_bound: int | None
    supported_value_outcomes: int
    total_value_outcomes: int
    priority_safety: str
    priority_opponents: tuple[int, ...]
    wait_value_scenarios: tuple[WaitValueScenario, ...]
    pareto: bool
    weighted_score: float
    metrics: tuple[tuple[str, FusionMetric], ...]


@dataclass(frozen=True, slots=True)
class DiscardDecisionAdvice:
    profile: str
    weights: FusionWeights
    available_metrics: tuple[str, ...]
    candidates: tuple[DiscardAdviceCandidate, ...]
    pareto_tiles: tuple[Tile, ...]


@dataclass(frozen=True, slots=True)
class _RawCandidate:
    option: DiscardOption
    safety: DiscardSafety
    wait_value_scenarios: tuple[WaitValueScenario, ...]
    value_scenario: str | None
    best_point_lower_bound: int | None
    supported_value_outcomes: int
    total_value_outcomes: int


def build_discard_decision_advice(
    options: list[DiscardOption],
    safety_items: list[DiscardSafety],
    wait_values_by_tile: dict[Tile, tuple[WaitValueScenario, ...]] | None = None,
    *,
    config: DecisionFusionConfig | None = None,
    safety_available: bool = True,
    wait_value_available: bool = True,
) -> DiscardDecisionAdvice | None:
    if not options:
        return None

    config = config or DecisionFusionConfig()
    safety_by_tile = {item.tile: item for item in safety_items}
    wait_values_by_tile = wait_values_by_tile or {}
    raw_candidates = [
        _raw_candidate(
            option,
            safety_by_tile.get(option.tile),
            wait_values_by_tile.get(option.tile, ()),
        )
        for option in options
    ]
    threat_active = any(
        opponent.threat in {"riichi", "open"}
        for item in safety_items
        for opponent in item.opponents
    )
    profile = "threat" if threat_active else "normal"
    configured_weights = config.threat if threat_active else config.normal
    weights = FusionWeights(
        shanten=configured_weights.shanten,
        effective_tiles=configured_weights.effective_tiles,
        wait_value=(
            configured_weights.wait_value if wait_value_available else 0.0
        ),
        safety=configured_weights.safety if safety_available else 0.0,
    )
    available_metrics = ["shanten", "effective_tiles"]
    if wait_value_available:
        available_metrics.append("wait_value")
    if safety_available:
        available_metrics.append("safety")
    pareto_flags = [
        not any(
            _dominates(other, candidate)
            for other in raw_candidates
            if other is not candidate
        )
        for candidate in raw_candidates
    ]

    shanten_values = [item.option.shanten.best for item in raw_candidates]
    effective_values = [
        item.option.total_effective_tiles for item in raw_candidates
    ]
    value_values = [
        item.best_point_lower_bound
        for item in raw_candidates
        if item.best_point_lower_bound is not None
    ]
    candidates = [
        _candidate_with_metrics(
            item,
            pareto=pareto,
            weights=weights,
            shanten_values=shanten_values,
            effective_values=effective_values,
            value_values=value_values,
        )
        for item, pareto in zip(raw_candidates, pareto_flags, strict=True)
    ]
    candidates.sort(
        key=lambda item: (
            not item.pareto,
            -item.weighted_score,
            item.resulting_shanten,
            -item.effective_tiles,
            item.tile.kind_index(),
            item.tile.red,
        )
    )
    return DiscardDecisionAdvice(
        profile=profile,
        weights=weights,
        available_metrics=tuple(available_metrics),
        candidates=tuple(candidates),
        pareto_tiles=tuple(
            candidate.tile for candidate in candidates if candidate.pareto
        ),
    )


def discard_decision_advice_to_dict(
    result: DiscardDecisionAdvice | None,
) -> dict | None:
    if result is None:
        return None
    return {
        "profile": result.profile,
        "weights": _weights_to_dict(result.weights),
        "available_metrics": list(result.available_metrics),
        "pareto_tiles": [tile.to_mjai() for tile in result.pareto_tiles],
        "candidates": [
            {
                "rank": rank,
                "tile": item.tile.to_mjai(),
                "tile_kind": item.tile.kind_index(),
                "resulting_shanten": item.resulting_shanten,
                "effective_tiles": item.effective_tiles,
                "wait_count": item.wait_count,
                "value_scenario": item.value_scenario,
                "best_point_lower_bound": item.best_point_lower_bound,
                "supported_value_outcomes": item.supported_value_outcomes,
                "total_value_outcomes": item.total_value_outcomes,
                "priority_safety": item.priority_safety,
                "priority_opponents": list(item.priority_opponents),
                "pareto": item.pareto,
                "weighted_score": round(item.weighted_score, 6),
                "metrics": {
                    name: {
                        "raw": metric.raw,
                        "normalized": round(metric.normalized, 6),
                        "weight": metric.weight,
                        "contribution": round(metric.contribution, 6),
                    }
                    for name, metric in item.metrics
                },
                "wait_value_scenarios": [
                    wait_value_scenario_to_dict(scenario)
                    for scenario in item.wait_value_scenarios
                ],
            }
            for rank, item in enumerate(result.candidates, start=1)
        ],
    }


def _raw_candidate(
    option: DiscardOption,
    safety: DiscardSafety | None,
    wait_value_scenarios: tuple[WaitValueScenario, ...],
) -> _RawCandidate:
    if safety is None:
        safety = DiscardSafety(
            tile=option.tile,
            priority_safety="no_evidence",
            priority_opponents=(),
            opponents=(),
        )
    value_scenario = _selected_value_scenario(wait_value_scenarios)
    outcomes = (
        [
            result
            for estimate in value_scenario.estimates
            for result in (estimate.ron, estimate.tsumo)
        ]
        if value_scenario is not None
        else []
    )
    supported = [
        result.points.total_gain
        for result in outcomes
        if result.status == "ok" and result.points is not None
    ]
    return _RawCandidate(
        option=option,
        safety=safety,
        wait_value_scenarios=wait_value_scenarios,
        value_scenario=(
            value_scenario.name if value_scenario is not None else None
        ),
        best_point_lower_bound=max(supported) if supported else None,
        supported_value_outcomes=len(supported),
        total_value_outcomes=len(outcomes),
    )


def _selected_value_scenario(
    scenarios: tuple[WaitValueScenario, ...],
) -> WaitValueScenario | None:
    hypothetical = next(
        (
            scenario
            for scenario in scenarios
            if scenario.name == "riichi_hypothetical"
        ),
        None,
    )
    if hypothetical is not None:
        return hypothetical
    return next(
        (scenario for scenario in scenarios if scenario.name == "current"),
        None,
    )


def _dominates(left: _RawCandidate, right: _RawCandidate) -> bool:
    left_value = left.best_point_lower_bound
    right_value = right.best_point_lower_bound
    if (left_value is None) != (right_value is None):
        return False

    comparisons = [
        left.option.shanten.best <= right.option.shanten.best,
        left.option.total_effective_tiles
        >= right.option.total_effective_tiles,
        SAFETY_ORDER[left.safety.priority_safety]
        >= SAFETY_ORDER[right.safety.priority_safety],
    ]
    strict = [
        left.option.shanten.best < right.option.shanten.best,
        left.option.total_effective_tiles
        > right.option.total_effective_tiles,
        SAFETY_ORDER[left.safety.priority_safety]
        > SAFETY_ORDER[right.safety.priority_safety],
    ]
    if left_value is not None and right_value is not None:
        comparisons.append(left_value >= right_value)
        strict.append(left_value > right_value)
    return all(comparisons) and any(strict)


def _candidate_with_metrics(
    item: _RawCandidate,
    *,
    pareto: bool,
    weights: FusionWeights,
    shanten_values: list[int],
    effective_values: list[int],
    value_values: list[int],
) -> DiscardAdviceCandidate:
    shanten_normalized = _inverse_minmax(
        item.option.shanten.best,
        shanten_values,
    )
    effective_normalized = _max_ratio(
        item.option.total_effective_tiles,
        effective_values,
    )
    value_normalized = (
        _max_ratio(item.best_point_lower_bound, value_values)
        if item.best_point_lower_bound is not None
        else 0.0
    )
    safety_normalized = (
        SAFETY_ORDER[item.safety.priority_safety]
        / max(SAFETY_ORDER.values())
    )
    raw_metrics = (
        ("shanten", item.option.shanten.best, shanten_normalized, weights.shanten),
        (
            "effective_tiles",
            item.option.total_effective_tiles,
            effective_normalized,
            weights.effective_tiles,
        ),
        (
            "wait_value",
            item.best_point_lower_bound,
            value_normalized,
            weights.wait_value,
        ),
        (
            "safety",
            SAFETY_ORDER[item.safety.priority_safety],
            safety_normalized,
            weights.safety,
        ),
    )
    metrics = tuple(
        (
            name,
            FusionMetric(
                raw=raw,
                normalized=normalized,
                weight=weight,
                contribution=normalized * weight,
            ),
        )
        for name, raw, normalized, weight in raw_metrics
    )
    weighted_score = sum(
        metric.contribution for _, metric in metrics
    ) / sum(metric.weight for _, metric in metrics)
    return DiscardAdviceCandidate(
        tile=item.option.tile,
        resulting_shanten=item.option.shanten.best,
        effective_tiles=item.option.total_effective_tiles,
        wait_count=len(item.option.waits),
        value_scenario=item.value_scenario,
        best_point_lower_bound=item.best_point_lower_bound,
        supported_value_outcomes=item.supported_value_outcomes,
        total_value_outcomes=item.total_value_outcomes,
        priority_safety=item.safety.priority_safety,
        priority_opponents=item.safety.priority_opponents,
        wait_value_scenarios=item.wait_value_scenarios,
        pareto=pareto,
        weighted_score=weighted_score,
        metrics=metrics,
    )


def _inverse_minmax(value: int, values: list[int]) -> float:
    minimum = min(values)
    maximum = max(values)
    if maximum == minimum:
        return 1.0
    return (maximum - value) / (maximum - minimum)


def _max_ratio(value: int, values: list[int]) -> float:
    maximum = max(values, default=0)
    if maximum <= 0:
        return 0.0
    return value / maximum


def _weights_to_dict(result: FusionWeights) -> dict:
    return {
        "shanten": result.shanten,
        "effective_tiles": result.effective_tiles,
        "wait_value": result.wait_value,
        "safety": result.safety,
    }
