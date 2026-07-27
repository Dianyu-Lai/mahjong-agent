from __future__ import annotations

from dataclasses import dataclass

from mahjong_agent.state.table_state import TableState


@dataclass(frozen=True, slots=True)
class AnalysisCapability:
    status: str
    missing: tuple[str, ...] = ()

    @property
    def available(self) -> bool:
        return self.status == "available"


@dataclass(frozen=True, slots=True)
class AnalysisContextAudit:
    source: str
    tile_efficiency: AnalysisCapability
    scoring: AnalysisCapability
    defense: AnalysisCapability
    combined_recommendation: str
    warnings: tuple[str, ...]


def audit_table_context(table: TableState, actor: int) -> AnalysisContextAudit:
    hand_known = actor in table.observed_hands or bool(table.players[actor].hand)
    tile_efficiency = _capability(
        [] if hand_known else ["own_hand"],
    )

    scoring_missing: list[str] = []
    if not table.round_context_observed:
        scoring_missing.append("round_context")
    if not table.scores_observed:
        scoring_missing.append("scores")
    if not table.scores_observed:
        scoring_missing.append("scores")
    if not table.dora_observed:
        scoring_missing.append("dora_indicators")
    if not table.public_events_observed:
        scoring_missing.append("meld_history")
    scoring = _capability(scoring_missing)

    defense_missing = (
        [] if table.public_events_observed else ["opponent_discards_calls_riichi"]
    )
    defense = _capability(defense_missing)

    available_dimensions = ["tile_efficiency"] if tile_efficiency.available else []
    if scoring.available:
        available_dimensions.append("scoring")
    if defense.available:
        available_dimensions.append("defense")
    combined = (
        "full"
        if scoring.available and defense.available
        else "shape_only"
        if available_dimensions == ["tile_efficiency"]
        else "partial"
    )

    warnings = []
    if not scoring.available:
        warnings.append(
            "Scoring estimates are unavailable because required table context is missing."
        )
    if not defense.available:
        warnings.append(
            "Defense evidence is unavailable because opponent public events are incomplete."
        )
    return AnalysisContextAudit(
        source=table.observation_source,
        tile_efficiency=tile_efficiency,
        scoring=scoring,
        defense=defense,
        combined_recommendation=combined,
        warnings=tuple(warnings),
    )


def passive_hand_context_audit() -> AnalysisContextAudit:
    return AnalysisContextAudit(
        source="passive_screen_own_hand",
        tile_efficiency=AnalysisCapability(status="available"),
        scoring=AnalysisCapability(
            status="unavailable",
            missing=("round_context", "dora_indicators", "meld_history"),
        ),
        defense=AnalysisCapability(
            status="unavailable",
            missing=("opponent_discards_calls_riichi",),
        ),
        combined_recommendation="shape_only",
        warnings=(
            "Only own-hand tile efficiency is available from this observation.",
            "Point and defense conclusions are withheld until table context is observed.",
        ),
    )


def analysis_context_audit_to_dict(result: AnalysisContextAudit) -> dict:
    return {
        "source": result.source,
        "capabilities": {
            "tile_efficiency": _capability_to_dict(result.tile_efficiency),
            "scoring": _capability_to_dict(result.scoring),
            "defense": _capability_to_dict(result.defense),
        },
        "combined_recommendation": result.combined_recommendation,
        "warnings": list(result.warnings),
    }


def _capability(missing: list[str]) -> AnalysisCapability:
    return AnalysisCapability(
        status="unavailable" if missing else "available",
        missing=tuple(missing),
    )


def _capability_to_dict(result: AnalysisCapability) -> dict:
    return {
        "status": result.status,
        "missing": list(result.missing),
    }
