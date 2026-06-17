from __future__ import annotations

from mahjong_agent.engines.base import (
    DecisionCandidate,
    EngineDecision,
    EngineDiagnostics,
    EngineRequest,
    EngineResult,
    build_engine_request,
)
from mahjong_agent.state.table_state import TableState


class MockDecisionEngine:
    name = "mock"

    def analyze(self, request: EngineRequest) -> EngineResult:
        candidates = [
            DecisionCandidate(
                action_type=str(action.get("action_type", "dahai")),
                tile=action.get("tile") if isinstance(action.get("tile"), str) else None,
                tile_kind=(
                    action.get("tile_kind")
                    if isinstance(action.get("tile_kind"), int)
                    else None
                ),
                rank=rank,
                score=None,
                source=self.name,
                raw=dict(action),
            )
            for rank, action in enumerate(request.legal_actions, start=1)
            if isinstance(action, dict)
        ]
        diagnostics = EngineDiagnostics(
            status="ok" if candidates else "unsupported",
            errors=[] if candidates else ["No legal actions available for mock engine."],
        )
        decision = (
            EngineDecision(
                actor=request.actor,
                candidates=candidates,
                raw={"source": self.name},
                request_id=request.request_id,
                engine_name=self.name,
                recommended_action=candidates[0],
                diagnostics={
                    "status": diagnostics.status,
                    "errors": list(diagnostics.errors),
                },
            )
            if candidates
            else None
        )
        return EngineResult(
            ok=decision is not None,
            request_id=request.request_id,
            decision=decision,
            diagnostics=diagnostics,
        )

    def predict(self, table: TableState, actor: int) -> EngineDecision:
        if not 0 <= actor < len(table.players):
            raise ValueError(f"actor must be a valid player seat, got {actor}.")

        result = self.analyze(build_engine_request(table, actor))
        if result.decision is not None:
            return result.decision
        return EngineDecision(actor=actor, candidates=[], engine_name=self.name)


class UnavailableDecisionEngine:
    name = "unavailable"

    def __init__(self, message: str = "Decision engine is unavailable."):
        self.message = message

    def analyze(self, request: EngineRequest) -> EngineResult:
        return EngineResult(
            ok=False,
            request_id=request.request_id,
            decision=None,
            diagnostics=EngineDiagnostics(
                status="unavailable",
                errors=[self.message],
            ),
        )

    def predict(self, table: TableState, actor: int) -> EngineDecision:
        _ = table
        raise RuntimeError(self.message)

    def status_summary(self) -> dict:
        return {"kind": self.name, "status": "unavailable"}
