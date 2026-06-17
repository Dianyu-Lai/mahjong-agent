from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from mahjong_agent.protocol.tiles import kind_index_to_mjai
from mahjong_agent.state.table_state import TableState


EngineDiagnosticsStatus = Literal[
    "ok",
    "unavailable",
    "timeout",
    "invalid_request",
    "engine_error",
    "unsupported",
    "warning",
    "invalid_response",
]


@dataclass(frozen=True, slots=True)
class EngineRequest:
    request_id: str
    actor: int
    session_id: str | None = None
    event_index: int | None = None
    step_index: int | None = None
    table_state: dict[str, Any] = field(default_factory=dict)
    legal_actions: list[dict[str, Any]] = field(default_factory=list)
    context: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class DecisionCandidate:
    action_type: str
    tile: str | None
    tile_kind: int | None
    rank: int
    score: float | None
    source: str
    raw: dict[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class EngineCandidate:
    action: dict[str, Any]
    rank: int
    score: float | None = None
    reason: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class EngineDecision:
    actor: int
    candidates: list[DecisionCandidate]
    raw: dict[str, Any] | None = None
    request_id: str | None = None
    engine_name: str = "unknown"
    engine_version: str | None = None
    recommended_action: DecisionCandidate | None = None
    confidence: float | None = None
    diagnostics: dict[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class EngineDiagnostics:
    status: EngineDiagnosticsStatus
    latency_ms: float | None = None
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    raw: dict[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class EngineResult:
    ok: bool
    request_id: str
    decision: EngineDecision | None
    diagnostics: EngineDiagnostics


class DecisionEngine(Protocol):
    def predict(self, table: TableState, actor: int) -> EngineDecision:
        ...


class EngineAdapter(Protocol):
    @property
    def name(self) -> str:
        ...

    def analyze(self, request: EngineRequest) -> EngineResult:
        ...


def build_engine_request(
    table: TableState,
    actor: int,
    *,
    request_id: str | None = None,
    session_id: str | None = None,
    event_index: int | None = None,
    step_index: int | None = None,
    context: dict[str, Any] | None = None,
) -> EngineRequest:
    stable_request_id = request_id or _request_id(
        session_id=session_id,
        event_index=event_index,
        step_index=step_index,
        actor=actor,
    )
    return EngineRequest(
        request_id=stable_request_id,
        session_id=session_id,
        actor=actor,
        event_index=event_index,
        step_index=step_index,
        table_state=table_state_for_engine(table),
        legal_actions=legal_actions_for_engine(table, actor),
        context=dict(context or {}),
    )


def table_state_for_engine(table: TableState) -> dict[str, Any]:
    return {
        "round": {
            "bakaze": table.bakaze,
            "kyoku": table.kyoku,
            "honba": table.honba,
            "kyotaku": table.kyotaku,
            "oya": table.oya,
            "turn": table.turn,
            "wall_remaining": table.wall_remaining,
            "current_actor": table.current_actor,
        },
        "dora_indicators": [tile.to_mjai() for tile in table.dora_indicators],
        "players": [
            {
                "seat": player.seat,
                "hand": [tile.to_mjai() for tile in player.hand],
                "discards": [discard.tile.to_mjai() for discard in player.discards],
                "meld_count": len(player.melds),
                "riichi_declared": player.riichi_declared,
                "riichi_accepted": player.riichi_accepted,
                "menzen": player.menzen,
                "score": player.score,
                "wind": player.wind,
            }
            for player in table.players
        ],
    }


def legal_actions_for_engine(table: TableState, actor: int) -> list[dict[str, Any]]:
    if not 0 <= actor < len(table.players):
        return []
    return [
        {
            "action_type": "dahai",
            "tile": kind_index_to_mjai(tile_kind),
            "tile_kind": tile_kind,
        }
        for tile_kind in sorted({tile.kind_index() for tile in table.players[actor].hand})
    ]


def decision_candidate_to_dict(candidate: DecisionCandidate) -> dict:
    return {
        "action_type": candidate.action_type,
        "tile": candidate.tile,
        "tile_kind": candidate.tile_kind,
        "rank": candidate.rank,
        "score": candidate.score,
        "source": candidate.source,
        "raw": candidate.raw,
    }


def engine_candidate_to_dict(candidate: EngineCandidate) -> dict:
    return {
        "action": dict(candidate.action),
        "rank": candidate.rank,
        "score": candidate.score,
        "reason": candidate.reason,
        "metadata": dict(candidate.metadata),
    }


def engine_decision_to_dict(decision: EngineDecision) -> dict:
    return {
        "actor": decision.actor,
        "candidates": [
            decision_candidate_to_dict(candidate)
            for candidate in decision.candidates
        ],
        "raw": decision.raw,
        "request_id": decision.request_id,
        "engine_name": decision.engine_name,
        "engine_version": decision.engine_version,
        "recommended_action": (
            decision_candidate_to_dict(decision.recommended_action)
            if decision.recommended_action is not None
            else None
        ),
        "confidence": decision.confidence,
        "diagnostics": decision.diagnostics,
    }


def engine_diagnostics_to_dict(diagnostics: EngineDiagnostics) -> dict:
    return {
        "status": diagnostics.status,
        "latency_ms": diagnostics.latency_ms,
        "warnings": list(diagnostics.warnings),
        "errors": list(diagnostics.errors),
        "raw": diagnostics.raw,
    }


def engine_request_to_dict(request: EngineRequest) -> dict:
    return {
        "request_id": request.request_id,
        "session_id": request.session_id,
        "actor": request.actor,
        "event_index": request.event_index,
        "step_index": request.step_index,
        "table_state": dict(request.table_state),
        "legal_actions": [dict(action) for action in request.legal_actions],
        "context": dict(request.context),
    }


def engine_result_to_dict(result: EngineResult) -> dict:
    return {
        "ok": result.ok,
        "request_id": result.request_id,
        "decision": (
            engine_decision_to_dict(result.decision)
            if result.decision is not None
            else None
        ),
        "diagnostics": engine_diagnostics_to_dict(result.diagnostics),
    }


def _request_id(
    *,
    session_id: str | None,
    event_index: int | None,
    step_index: int | None,
    actor: int,
) -> str:
    session = session_id or "local"
    event = event_index if event_index is not None else "none"
    step = step_index if step_index is not None else "none"
    return f"engine:{session}:event:{event}:step:{step}:actor:{actor}"
