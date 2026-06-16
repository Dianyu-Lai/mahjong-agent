from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from mahjong_agent.agent.explanation import build_explanation
from mahjong_agent.engines.base import (
    DecisionCandidate,
    DecisionEngine,
    EngineDecision,
    decision_candidate_to_dict,
    engine_decision_to_dict,
)
from mahjong_agent.rules.analyzer import (
    RuleAnalysisResult,
    RuleAnalyzer,
    rule_analysis_to_dict,
)
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.state.table_state import TableState


@dataclass(frozen=True, slots=True)
class AgentAnalysisResult:
    actor: int
    rule_analysis: RuleAnalysisResult
    engine_decision: EngineDecision | None
    recommended_action: DecisionCandidate | None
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
        engine_decision = (
            _predict_engine(self.engine, table, actor, event_history)
            if self.engine
            else None
        )
        recommended_action = _top_candidate(engine_decision)
        explanation = build_explanation(
            rule_analysis,
            engine_decision,
            recommended_action,
        )
        return AgentAnalysisResult(
            actor=actor,
            rule_analysis=rule_analysis,
            engine_decision=engine_decision,
            recommended_action=recommended_action,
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
        "recommended_action": (
            decision_candidate_to_dict(result.recommended_action)
            if result.recommended_action is not None
            else None
        ),
        "explanation": result.explanation,
    }


def _top_candidate(
    engine_decision: EngineDecision | None,
) -> DecisionCandidate | None:
    if engine_decision is None or not engine_decision.candidates:
        return None
    return min(engine_decision.candidates, key=lambda candidate: candidate.rank)


def _predict_engine(
    engine: DecisionEngine,
    table: TableState,
    actor: int,
    event_history: Iterable[MjaiEvent] | None,
) -> EngineDecision:
    predict_with_events = getattr(engine, "predict_with_events", None)
    if callable(predict_with_events):
        return predict_with_events(
            table,
            actor,
            event_history=event_history or [],
        )
    predict: Any = engine.predict
    return predict(table, actor)
