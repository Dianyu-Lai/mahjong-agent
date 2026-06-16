from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from mahjong_agent.state.table_state import TableState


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
class EngineDecision:
    actor: int
    candidates: list[DecisionCandidate]
    raw: dict[str, Any] | None = None


class DecisionEngine(Protocol):
    def predict(self, table: TableState, actor: int) -> EngineDecision:
        ...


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


def engine_decision_to_dict(decision: EngineDecision) -> dict:
    return {
        "actor": decision.actor,
        "candidates": [
            decision_candidate_to_dict(candidate)
            for candidate in decision.candidates
        ],
        "raw": decision.raw,
    }
