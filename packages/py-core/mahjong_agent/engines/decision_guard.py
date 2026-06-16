from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from mahjong_agent.engines.base import (
    DecisionCandidate,
    EngineDecision,
    decision_candidate_to_dict,
)
from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.state.table_state import TableState


DecisionValidationStatus = Literal[
    "valid",
    "not_applicable",
    "unsupported",
    "illegal",
    "engine_error",
    "unavailable",
]

_SUPPORTED_ACTIONS = {"dahai", "discard", "reach", "riichi"}
_DISCARD_ACTIONS = {"dahai", "discard"}
_REACH_ACTIONS = {"reach", "riichi"}
_UNAVAILABLE_ERROR_CODES = {
    "broken_pipe",
    "missing_binary",
    "missing_command",
    "nonzero_exit",
    "process_exited",
    "timeout",
    "unavailable",
}


@dataclass(frozen=True, slots=True)
class DecisionValidationIssue:
    code: str
    message: str
    severity: str = "error"
    candidate_rank: int | None = None


@dataclass(frozen=True, slots=True)
class DecisionValidationResult:
    status: DecisionValidationStatus
    is_usable: bool
    issues: list[DecisionValidationIssue]
    selected_action: DecisionCandidate | None = None
    fallback_reason: str | None = None


def validate_engine_decision(
    decision: EngineDecision,
    table: TableState,
    actor: int,
) -> DecisionValidationResult:
    base_issues = _decision_issues(decision, table, actor)
    if base_issues:
        return DecisionValidationResult(
            status="illegal",
            is_usable=False,
            issues=base_issues,
            fallback_reason=base_issues[0].message,
        )

    if not decision.candidates:
        return DecisionValidationResult(
            status="not_applicable",
            is_usable=False,
            issues=[],
            fallback_reason="Engine returned no recommendation.",
        )

    selected = min(decision.candidates, key=lambda candidate: candidate.rank)
    selected_issues = _candidate_issues(selected, table, actor)
    extra_issues = [
        issue
        for candidate in decision.candidates
        if candidate is not selected
        for issue in _candidate_issues(candidate, table, actor)
    ]
    issues = selected_issues + extra_issues

    if selected_issues:
        status = _status_for_issues(selected_issues)
        return DecisionValidationResult(
            status=status,
            is_usable=False,
            issues=issues,
            selected_action=selected,
            fallback_reason=selected_issues[0].message,
        )

    return DecisionValidationResult(
        status="valid",
        is_usable=True,
        issues=issues,
        selected_action=selected,
    )


def engine_error_validation(exc: BaseException) -> DecisionValidationResult:
    code = _exception_code(exc)
    message = _exception_message(exc)
    status: DecisionValidationStatus = (
        "unavailable" if code in _UNAVAILABLE_ERROR_CODES else "engine_error"
    )
    issue = DecisionValidationIssue(
        code=code,
        message=message,
    )
    return DecisionValidationResult(
        status=status,
        is_usable=False,
        issues=[issue],
        fallback_reason=message,
    )


def decision_validation_to_dict(result: DecisionValidationResult) -> dict[str, Any]:
    return {
        "status": result.status,
        "is_usable": result.is_usable,
        "issues": [
            {
                "code": issue.code,
                "message": issue.message,
                "severity": issue.severity,
                "candidate_rank": issue.candidate_rank,
            }
            for issue in result.issues
        ],
        "selected_action": (
            decision_candidate_to_dict(result.selected_action)
            if result.selected_action is not None
            else None
        ),
        "fallback_reason": result.fallback_reason,
    }


def _decision_issues(
    decision: EngineDecision,
    table: TableState,
    actor: int,
) -> list[DecisionValidationIssue]:
    issues = []
    if not 0 <= actor < len(table.players):
        issues.append(
            DecisionValidationIssue(
                code="invalid_actor",
                message=f"Actor {actor} is not a valid player seat.",
            )
        )
    if decision.actor != actor:
        issues.append(
            DecisionValidationIssue(
                code="actor_mismatch",
                message=(
                    f"Engine decision actor {decision.actor} did not match "
                    f"requested actor {actor}."
                ),
            )
        )
    if not 0 <= decision.actor < len(table.players):
        issues.append(
            DecisionValidationIssue(
                code="invalid_engine_actor",
                message=f"Engine decision actor {decision.actor} is not a valid player seat.",
            )
        )
    return issues


def _candidate_issues(
    candidate: DecisionCandidate,
    table: TableState,
    actor: int,
) -> list[DecisionValidationIssue]:
    issues = []
    action = candidate.action_type
    if action == "none":
        return [
            DecisionValidationIssue(
                code="none_candidate",
                message="Engine returned 'none' as a candidate action.",
                candidate_rank=candidate.rank,
            )
        ]
    if action not in _SUPPORTED_ACTIONS:
        return [
            DecisionValidationIssue(
                code="unsupported_action",
                message=f"Engine action '{action}' is not supported by the guardrail.",
                candidate_rank=candidate.rank,
            )
        ]

    raw_actor = _raw_actor(candidate.raw)
    if raw_actor is not None and raw_actor != actor:
        issues.append(
            DecisionValidationIssue(
                code="candidate_actor_mismatch",
                message=(
                    f"Engine candidate actor {raw_actor} did not match requested actor {actor}."
                ),
                candidate_rank=candidate.rank,
            )
        )

    if action in _DISCARD_ACTIONS:
        issues.extend(_tile_action_issues(candidate, table, actor, required=True))
    elif action in _REACH_ACTIONS:
        if table.players[actor].riichi_declared:
            issues.append(
                DecisionValidationIssue(
                    code="already_reached",
                    message=f"Actor {actor} has already declared reach.",
                    candidate_rank=candidate.rank,
                )
            )
        issues.extend(_tile_action_issues(candidate, table, actor, required=False))
    return issues


def _tile_action_issues(
    candidate: DecisionCandidate,
    table: TableState,
    actor: int,
    *,
    required: bool,
) -> list[DecisionValidationIssue]:
    if candidate.tile is None:
        if not required:
            return []
        return [
            DecisionValidationIssue(
                code="missing_tile",
                message=f"Engine action '{candidate.action_type}' requires a tile.",
                candidate_rank=candidate.rank,
            )
        ]

    try:
        tile = Tile.from_mjai(candidate.tile)
    except ValueError as exc:
        return [
            DecisionValidationIssue(
                code="invalid_tile",
                message=f"Engine returned invalid tile {candidate.tile!r}: {exc}",
                candidate_rank=candidate.rank,
            )
        ]

    if candidate.tile_kind is not None and candidate.tile_kind != tile.kind_index():
        return [
            DecisionValidationIssue(
                code="tile_kind_mismatch",
                message=(
                    f"Engine tile_kind {candidate.tile_kind} does not match "
                    f"tile {candidate.tile}."
                ),
                candidate_rank=candidate.rank,
            )
        ]

    if not any(hand_tile.same_kind(tile) for hand_tile in table.players[actor].hand):
        return [
            DecisionValidationIssue(
                code="tile_not_in_hand",
                message=(
                    f"Engine recommended {candidate.action_type} {candidate.tile}, "
                    f"but actor {actor} does not have that tile kind."
                ),
                candidate_rank=candidate.rank,
            )
        ]
    return []


def _status_for_issues(
    issues: list[DecisionValidationIssue],
) -> DecisionValidationStatus:
    if any(issue.code == "unsupported_action" for issue in issues):
        return "unsupported"
    return "illegal"


def _raw_actor(raw: dict[str, Any] | None) -> int | None:
    if raw is None:
        return None
    actor = raw.get("actor")
    return actor if isinstance(actor, int) else None


def _exception_code(exc: BaseException) -> str:
    code = getattr(exc, "code", None)
    return code if isinstance(code, str) and code else exc.__class__.__name__


def _exception_message(exc: BaseException) -> str:
    message = getattr(exc, "message", None)
    if isinstance(message, str) and message:
        return message
    return str(exc) or exc.__class__.__name__
