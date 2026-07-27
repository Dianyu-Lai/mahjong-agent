from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from mahjong_agent.agent.explanation import build_explanation
from mahjong_agent.engines.base import (
    DecisionCandidate,
    DecisionEngine,
    EngineDecision,
    EngineResult,
    build_engine_request,
    decision_candidate_to_dict,
    engine_decision_to_dict,
    engine_result_to_dict,
)
from mahjong_agent.engines.decision_guard import (
    DecisionValidationResult,
    decision_validation_to_dict,
    engine_error_validation,
    validate_engine_decision,
)
from mahjong_agent.rules.analyzer import (
    RuleAnalysisResult,
    RuleAnalyzer,
    rule_analysis_to_dict,
)
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.state.table_state import TableState


@dataclass(frozen=True, slots=True)
class AgentAnalysisResult:
    actor: int
    rule_analysis: RuleAnalysisResult
    engine_decision: EngineDecision | None
    engine_result: EngineResult | None
    engine_validation: DecisionValidationResult | None
    recommended_action: DecisionCandidate | None
    engine_advice_comparison: dict[str, Any] | None
    explanation: str


class RealtimeAgent:
    def __init__(
        self,
        rule_analyzer: RuleAnalyzer | None = None,
        engine: DecisionEngine | None = None,
    ):
        self.rule_analyzer = rule_analyzer or RuleAnalyzer()
        self.engine = engine

    def analyze(
        self,
        table: TableState,
        actor: int,
        *,
        event_history: Iterable[MjaiEvent] | None = None,
    ) -> AgentAnalysisResult:
        rule_analysis = self.rule_analyzer.analyze_player(table, actor)
        engine_decision: EngineDecision | None = None
        engine_result: EngineResult | None = None
        engine_validation: DecisionValidationResult | None = None
        if self.engine:
            try:
                engine_result = _analyze_engine(
                    self.engine,
                    table,
                    actor,
                    event_history,
                )
                engine_decision = engine_result.decision
                if engine_result.ok and engine_decision is not None:
                    engine_validation = validate_engine_decision(
                        engine_decision,
                        table,
                        actor,
                    )
                else:
                    engine_validation = _validation_from_engine_result(engine_result)
            except Exception as exc:  # pragma: no cover - defensive engine boundary
                engine_validation = engine_error_validation(exc)

        recommended_action = _usable_top_candidate(engine_validation)
        engine_advice_comparison = _compare_engine_with_advice(
            recommended_action,
            rule_analysis,
        )
        explanation = build_explanation(
            rule_analysis,
            engine_decision,
            recommended_action,
            engine_validation,
        )
        return AgentAnalysisResult(
            actor=actor,
            rule_analysis=rule_analysis,
            engine_decision=engine_decision,
            engine_result=engine_result,
            engine_validation=engine_validation,
            recommended_action=recommended_action,
            engine_advice_comparison=engine_advice_comparison,
            explanation=explanation,
        )

    def close(self) -> None:
        close = getattr(self.engine, "close", None)
        if callable(close):
            close()

    def engine_status(self) -> dict[str, Any]:
        status_summary = getattr(self.engine, "status_summary", None)
        if callable(status_summary):
            return status_summary()
        return {}


def agent_analysis_to_dict(result: AgentAnalysisResult) -> dict:
    return {
        "actor": result.actor,
        "rule_analysis": rule_analysis_to_dict(result.rule_analysis),
        "engine_decision": (
            engine_decision_to_dict(result.engine_decision)
            if result.engine_decision is not None
            else None
        ),
        "engine_result": (
            engine_result_to_dict(result.engine_result)
            if result.engine_result is not None
            else None
        ),
        "engine_validation": (
            decision_validation_to_dict(result.engine_validation)
            if result.engine_validation is not None
            else None
        ),
        "recommended_action": (
            decision_candidate_to_dict(result.recommended_action)
            if result.recommended_action is not None
            else None
        ),
        "engine_advice_comparison": result.engine_advice_comparison,
        "explanation": result.explanation,
    }


def _usable_top_candidate(
    engine_validation: DecisionValidationResult | None,
) -> DecisionCandidate | None:
    if engine_validation is None or not engine_validation.is_usable:
        return None
    return engine_validation.selected_action


def _compare_engine_with_advice(
    candidate: DecisionCandidate | None,
    rule_analysis: RuleAnalysisResult,
) -> dict[str, Any] | None:
    advice = rule_analysis.discard_advice
    if candidate is None or advice is None or not advice.candidates:
        return None
    top = advice.candidates[0]
    base = {
        "engine_action_type": candidate.action_type,
        "engine_tile": candidate.tile,
        "advice_tile": top.tile.to_mjai(),
        "advice_profile": advice.profile,
    }
    if candidate.action_type.casefold() not in {"dahai", "discard"}:
        return {"status": "not_applicable", **base}
    engine_tile = _candidate_tile(candidate)
    if engine_tile is None:
        return {"status": "not_available", **base}
    top_status = _tile_match_status(engine_tile, top.tile)
    pareto_statuses = [
        _tile_match_status(engine_tile, tile)
        for tile in advice.pareto_tiles
    ]
    pareto_match = (
        "exact"
        if "exact" in pareto_statuses
        else "kind"
        if "kind" in pareto_statuses
        else "none"
    )
    return {
        "status": top_status,
        **base,
        "pareto_match": pareto_match,
        "engine_in_pareto": pareto_match != "none",
    }


def _candidate_tile(candidate: DecisionCandidate) -> Tile | None:
    if candidate.tile is not None:
        try:
            return Tile.from_mjai(candidate.tile)
        except ValueError:
            pass
    if candidate.tile_kind is None:
        return None
    from mahjong_agent.rules.ukeire import tile_from_kind

    try:
        return tile_from_kind(candidate.tile_kind)
    except (IndexError, ValueError):
        return None


def _tile_match_status(left: Tile, right: Tile) -> str:
    if left == right:
        return "exact"
    if left.same_kind(right):
        return "kind"
    return "different"


def _analyze_engine(
    engine: DecisionEngine,
    table: TableState,
    actor: int,
    event_history: Iterable[MjaiEvent] | None,
) -> EngineResult:
    events = list(event_history or [])
    analyze = getattr(engine, "analyze", None)
    if callable(analyze):
        return analyze(
            build_engine_request(
                table,
                actor,
                event_index=len(events) - 1 if events else None,
                context={"event_history_count": len(events)},
            )
        )
    predict_with_events = getattr(engine, "predict_with_events", None)
    if callable(predict_with_events):
        decision = predict_with_events(
            table,
            actor,
            event_history=events,
        )
    else:
        predict: Any = engine.predict
        decision = predict(table, actor)
    return EngineResult(
        ok=True,
        request_id=decision.request_id or f"legacy:actor:{actor}",
        decision=decision,
        diagnostics=_ok_diagnostics(),
    )


def _ok_diagnostics():
    from mahjong_agent.engines.base import EngineDiagnostics

    return EngineDiagnostics(status="ok")


def _validation_from_engine_result(
    result: EngineResult,
) -> DecisionValidationResult:
    from mahjong_agent.engines.decision_guard import DecisionValidationIssue

    status = result.diagnostics.status
    validation_status = {
        "unavailable": "unavailable",
        "timeout": "unavailable",
        "unsupported": "unsupported",
        "invalid_request": "illegal",
        "engine_error": "engine_error",
        "invalid_response": "engine_error",
    }.get(status, "not_applicable")
    errors = result.diagnostics.errors or [f"Engine diagnostics status: {status}"]
    return DecisionValidationResult(
        status=validation_status,
        is_usable=False,
        issues=[
            DecisionValidationIssue(
                code=status,
                message=message,
            )
            for message in errors
        ],
        fallback_reason=errors[0] if errors else None,
    )
