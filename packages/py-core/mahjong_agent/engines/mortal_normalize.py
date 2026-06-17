from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from mahjong_agent.engines.base import (
    DecisionCandidate,
    EngineCandidate,
    EngineDecision,
    EngineDiagnostics,
    EngineRequest,
    EngineResult,
    engine_candidate_to_dict,
)
from mahjong_agent.protocol.tiles import Tile


ACTION_ALIASES = ("action", "recommended_action", "best_action", "decision")
CANDIDATE_ALIASES = ("candidates", "actions", "action_scores")
SCORE_ALIASES = ("score", "value", "q", "logit", "prob")
RANK_ALIASES = ("rank", "index")
METADATA_ALIASES = ("metadata", "meta", "info")

_SUPPORTED_ACTIONS = {"dahai", "discard", "reach", "riichi"}
_ACTION_TYPE_ALIASES = {
    "discard": "dahai",
    "riichi": "reach",
}
_DISCARD_ACTIONS = {"dahai"}
_REACH_ACTIONS = {"reach"}


@dataclass(frozen=True, slots=True)
class MortalCandidate:
    engine_candidate: EngineCandidate
    decision_candidate: DecisionCandidate
    original_index: int

    @property
    def action_key(self) -> tuple[Any, ...]:
        action = self.engine_candidate.action
        return (
            action.get("type"),
            action.get("actor"),
            action.get("pai"),
        )


def normalize_mortal_response(
    raw: Mapping[str, Any],
    request: EngineRequest,
    *,
    engine_name: str = "mortal_subprocess",
    engine_version: str | None = None,
    latency_ms: float | None = None,
) -> EngineResult:
    """Map a Mortal-like JSON object into the stable engine contract."""

    warnings: list[str] = []
    errors: list[str] = []
    stable_raw = _stable_raw(raw)
    if not raw:
        return _invalid_result(
            request,
            engine_name=engine_name,
            engine_version=engine_version,
            latency_ms=latency_ms,
            raw=stable_raw,
            errors=["Mortal response was empty."],
        )

    top_level_metadata = _metadata_from_aliases(raw, warnings, field_prefix="response")
    explicit_candidate = _explicit_action_candidate(
        raw,
        request=request,
        engine_name=engine_name,
        warnings=warnings,
    )
    parsed_candidates = parse_mortal_candidates(
        raw,
        request,
        engine_name=engine_name,
        warnings=warnings,
    )

    normalized_candidates = _deduplicate_candidates(
        parsed_candidates,
        warnings=warnings,
    )
    ordered_candidates = sorted(
        normalized_candidates,
        key=lambda candidate: (
            candidate.engine_candidate.rank,
            candidate.original_index,
        ),
    )

    decision_candidates: list[DecisionCandidate] = []
    recommended_action: DecisionCandidate | None = None
    if explicit_candidate is not None:
        recommended_action = _with_rank(explicit_candidate.decision_candidate, 1)
        decision_candidates.append(recommended_action)
        explicit_key = explicit_candidate.action_key
        next_rank = 2
        for candidate in ordered_candidates:
            if candidate.action_key == explicit_key:
                continue
            decision_candidates.append(_with_rank(candidate.decision_candidate, next_rank))
            next_rank += 1
    elif ordered_candidates:
        decision_candidates = [
            _with_rank(candidate.decision_candidate, rank)
            for rank, candidate in enumerate(ordered_candidates, start=1)
        ]
        recommended_action = decision_candidates[0]
    else:
        errors.append("Mortal response did not contain a usable action.")

    status = _diagnostic_status(warnings, errors, has_decision=recommended_action is not None)
    diagnostics = EngineDiagnostics(
        status=status,
        latency_ms=latency_ms,
        warnings=warnings,
        errors=errors,
        raw=stable_raw,
    )
    if recommended_action is None:
        return EngineResult(
            ok=False,
            request_id=request.request_id,
            decision=None,
            diagnostics=diagnostics,
        )

    engine_candidates = [
        explicit_candidate.engine_candidate
        for explicit_candidate in [explicit_candidate]
        if explicit_candidate is not None
    ]
    explicit_key = explicit_candidate.action_key if explicit_candidate is not None else None
    engine_candidates.extend(
        candidate.engine_candidate
        for candidate in ordered_candidates
        if candidate.action_key != explicit_key
    )
    decision = EngineDecision(
        actor=request.actor,
        candidates=decision_candidates,
        raw={
            "source": "mortal_normalize",
            "metadata": top_level_metadata,
            "engine_candidates": [
                engine_candidate_to_dict(candidate)
                for candidate in engine_candidates
            ],
            "raw": stable_raw,
        },
        request_id=request.request_id,
        engine_name=engine_name,
        engine_version=engine_version,
        recommended_action=recommended_action,
        confidence=recommended_action.score,
        diagnostics={
            "status": diagnostics.status,
            "latency_ms": diagnostics.latency_ms,
            "warnings": list(warnings),
            "errors": list(errors),
        },
    )
    return EngineResult(
        ok=status in {"ok", "warning"},
        request_id=request.request_id,
        decision=decision,
        diagnostics=diagnostics,
    )


def looks_like_mortal_response(raw: Mapping[str, Any]) -> bool:
    response_type = raw.get("type")
    if response_type == "mortal":
        return True
    aliases = set(ACTION_ALIASES) | set(CANDIDATE_ALIASES) | set(SCORE_ALIASES)
    return any(alias in raw for alias in aliases)


def parse_mortal_candidates(
    raw: Mapping[str, Any],
    request: EngineRequest,
    *,
    engine_name: str = "mortal_subprocess",
    warnings: list[str] | None = None,
) -> list[MortalCandidate]:
    local_warnings = warnings if warnings is not None else []
    field_name, value = _first_alias(raw, CANDIDATE_ALIASES)
    if field_name is None:
        return []

    payloads = _candidate_payloads(field_name, value, local_warnings)
    candidates: list[MortalCandidate] = []
    for index, payload in enumerate(payloads, start=1):
        candidate = _candidate_from_payload(
            payload,
            request=request,
            engine_name=engine_name,
            fallback_rank=index,
            original_index=index,
            warnings=local_warnings,
        )
        if candidate is not None:
            candidates.append(candidate)
    return candidates


def normalize_mortal_score(
    value: Any,
    *,
    warnings: list[str] | None = None,
    field: str = "score",
) -> float | None:
    if value is None or isinstance(value, bool):
        if value is not None and warnings is not None:
            warnings.append(f"Ignored non-numeric {field}: {value!r}.")
        return None
    try:
        score = float(value)
    except (TypeError, ValueError):
        if warnings is not None:
            warnings.append(f"Ignored non-numeric {field}: {value!r}.")
        return None
    if not math.isfinite(score):
        if warnings is not None:
            warnings.append(f"Ignored non-finite {field}: {value!r}.")
        return None
    return score


def normalize_mortal_metadata(
    value: Any,
    *,
    warnings: list[str] | None = None,
    field: str = "metadata",
) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        if warnings is not None:
            warnings.append(f"Ignored non-object {field}.")
        return {}
    return dict(_stable_raw(value))


def parse_mortal_action(
    value: Any,
    request: EngineRequest,
    *,
    warnings: list[str] | None = None,
    field: str = "action",
) -> dict[str, Any] | None:
    local_warnings = warnings if warnings is not None else []
    if isinstance(value, str):
        return _action_from_string(value, request=request, warnings=local_warnings, field=field)
    if not isinstance(value, Mapping):
        local_warnings.append(f"Ignored non-object/non-string {field}.")
        return None
    return _action_from_mapping(value, request=request, warnings=local_warnings, field=field)


def _explicit_action_candidate(
    raw: Mapping[str, Any],
    *,
    request: EngineRequest,
    engine_name: str,
    warnings: list[str],
) -> MortalCandidate | None:
    field_name, value = _first_alias(raw, ACTION_ALIASES)
    if field_name is None:
        return None
    action = parse_mortal_action(value, request, warnings=warnings, field=field_name)
    if action is None:
        warnings.append(f"Ignored invalid top-level {field_name}.")
        return None
    score_field, score_value = _first_alias(raw, SCORE_ALIASES)
    score = normalize_mortal_score(
        score_value,
        warnings=warnings,
        field=score_field or "score",
    )
    metadata = _metadata_from_aliases(raw, warnings, field_prefix="top-level action")
    return _mortal_candidate(
        action=action,
        rank=1,
        score=score,
        metadata=metadata,
        raw_action=value,
        original_index=0,
        engine_name=engine_name,
    )


def _candidate_from_payload(
    payload: Any,
    *,
    request: EngineRequest,
    engine_name: str,
    fallback_rank: int,
    original_index: int,
    warnings: list[str],
) -> MortalCandidate | None:
    if isinstance(payload, str):
        action = parse_mortal_action(
            payload,
            request,
            warnings=warnings,
            field=f"candidate[{original_index}].action",
        )
        if action is None:
            return None
        return _mortal_candidate(
            action=action,
            rank=fallback_rank,
            score=None,
            metadata={},
            raw_action=payload,
            original_index=original_index,
            engine_name=engine_name,
        )
    if not isinstance(payload, Mapping):
        warnings.append(f"Ignored malformed candidate at index {original_index}.")
        return None

    action_field, action_value = _first_alias(payload, ACTION_ALIASES)
    if action_field is None:
        action_value = payload
        action_field = f"candidate[{original_index}]"
    action = parse_mortal_action(
        action_value,
        request,
        warnings=warnings,
        field=action_field,
    )
    if action is None:
        warnings.append(f"Ignored candidate at index {original_index} without usable action.")
        return None

    score_field, score_value = _first_alias(payload, SCORE_ALIASES)
    score = normalize_mortal_score(
        score_value,
        warnings=warnings,
        field=score_field or f"candidate[{original_index}].score",
    )
    rank = _rank_from_aliases(payload, fallback=fallback_rank, warnings=warnings)
    metadata = _metadata_from_aliases(
        payload,
        warnings,
        field_prefix=f"candidate[{original_index}]",
    )
    return _mortal_candidate(
        action=action,
        rank=rank,
        score=score,
        metadata=metadata,
        raw_action=payload,
        original_index=original_index,
        engine_name=engine_name,
    )


def _mortal_candidate(
    *,
    action: dict[str, Any],
    rank: int,
    score: float | None,
    metadata: dict[str, Any],
    raw_action: Any,
    original_index: int,
    engine_name: str,
) -> MortalCandidate:
    candidate_action = dict(action)
    engine_candidate = EngineCandidate(
        action=candidate_action,
        rank=rank,
        score=score,
        metadata=metadata,
    )
    decision_candidate = DecisionCandidate(
        action_type=str(candidate_action["type"]),
        tile=candidate_action.get("pai") if isinstance(candidate_action.get("pai"), str) else None,
        tile_kind=_tile_kind(candidate_action.get("pai")),
        rank=rank,
        score=score,
        source=engine_name,
        raw={
            **candidate_action,
            "metadata": metadata,
            "raw": _stable_raw(raw_action),
        },
    )
    return MortalCandidate(
        engine_candidate=engine_candidate,
        decision_candidate=decision_candidate,
        original_index=original_index,
    )


def _candidate_payloads(
    field_name: str,
    value: Any,
    warnings: list[str],
) -> list[Any]:
    if isinstance(value, Mapping):
        return [
            {"action": action, "score": score}
            for action, score in sorted(value.items(), key=lambda item: str(item[0]))
        ]
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return list(value)
    warnings.append(f"Ignored non-list/non-object {field_name}.")
    return []


def _deduplicate_candidates(
    candidates: list[MortalCandidate],
    *,
    warnings: list[str],
) -> list[MortalCandidate]:
    seen: set[tuple[Any, ...]] = set()
    unique: list[MortalCandidate] = []
    for candidate in candidates:
        key = candidate.action_key
        if key in seen:
            warnings.append(f"Ignored duplicate candidate action: {_action_label(candidate)}.")
            continue
        seen.add(key)
        unique.append(candidate)
    return unique


def _with_rank(candidate: DecisionCandidate, rank: int) -> DecisionCandidate:
    if candidate.rank == rank:
        return candidate
    return DecisionCandidate(
        action_type=candidate.action_type,
        tile=candidate.tile,
        tile_kind=candidate.tile_kind,
        rank=rank,
        score=candidate.score,
        source=candidate.source,
        raw=dict(candidate.raw or {}),
    )


def _action_from_string(
    value: str,
    *,
    request: EngineRequest,
    warnings: list[str],
    field: str,
) -> dict[str, Any] | None:
    text = value.strip()
    if not text:
        warnings.append(f"Ignored empty {field}.")
        return None
    if text in _SUPPORTED_ACTIONS:
        action_type = _normalize_action_type(text)
        if action_type in _REACH_ACTIONS:
            return {"type": action_type, "actor": request.actor}
        warnings.append(f"Ignored discard action {field} without a tile.")
        return None
    if _tile_kind(text) is None:
        warnings.append(f"Ignored unsupported action string {field}: {text!r}.")
        return None
    return {"type": "dahai", "actor": request.actor, "pai": text}


def _action_from_mapping(
    value: Mapping[str, Any],
    *,
    request: EngineRequest,
    warnings: list[str],
    field: str,
) -> dict[str, Any] | None:
    nested_field, nested_value = _first_alias(value, ACTION_ALIASES)
    action_type = _optional_str(value.get("action_type")) or _optional_str(value.get("type"))
    tile = _optional_str(value.get("pai")) or _optional_str(value.get("tile"))

    if action_type is None and nested_field is not None:
        if isinstance(nested_value, Mapping):
            nested = parse_mortal_action(
                nested_value,
                request,
                warnings=warnings,
                field=f"{field}.{nested_field}",
            )
            if nested is not None:
                return nested
        if isinstance(nested_value, str):
            if nested_value in _SUPPORTED_ACTIONS:
                action_type = nested_value
            elif _tile_kind(nested_value) is not None:
                action_type = "dahai"
                tile = nested_value
            else:
                warnings.append(
                    f"Ignored unsupported nested action string {field}.{nested_field}: "
                    f"{nested_value!r}."
                )
                return None

    if action_type is None:
        warnings.append(f"Ignored {field} without an action type.")
        return None
    action_type = _normalize_action_type(action_type)
    if action_type not in _DISCARD_ACTIONS | _REACH_ACTIONS:
        warnings.append(f"Ignored unsupported action type {field}: {action_type!r}.")
        return None

    actor = value.get("actor", request.actor)
    if not isinstance(actor, int) or isinstance(actor, bool):
        warnings.append(f"Ignored non-integer actor in {field}.")
        actor = request.actor
    action: dict[str, Any] = {"type": action_type, "actor": actor}
    if tile is not None:
        if _tile_kind(tile) is None:
            warnings.append(f"Ignored {field} with invalid tile: {tile!r}.")
            return None
        action["pai"] = tile
    elif action_type in _DISCARD_ACTIONS:
        warnings.append(f"Ignored discard action {field} without a tile.")
        return None
    return action


def _metadata_from_aliases(
    raw: Mapping[str, Any],
    warnings: list[str],
    *,
    field_prefix: str,
) -> dict[str, Any]:
    field_name, value = _first_alias(raw, METADATA_ALIASES)
    if field_name is None:
        return {}
    return normalize_mortal_metadata(
        value,
        warnings=warnings,
        field=f"{field_prefix}.{field_name}",
    )


def _rank_from_aliases(
    raw: Mapping[str, Any],
    *,
    fallback: int,
    warnings: list[str],
) -> int:
    field_name, value = _first_alias(raw, RANK_ALIASES)
    if field_name is None:
        return fallback
    if isinstance(value, bool):
        warnings.append(f"Ignored non-integer {field_name}: {value!r}.")
        return fallback
    try:
        rank = int(value)
    except (TypeError, ValueError):
        warnings.append(f"Ignored non-integer {field_name}: {value!r}.")
        return fallback
    if rank < 1:
        warnings.append(f"Ignored non-positive {field_name}: {value!r}.")
        return fallback
    return rank


def _first_alias(
    raw: Mapping[str, Any],
    aliases: tuple[str, ...],
) -> tuple[str | None, Any]:
    for alias in aliases:
        if alias in raw:
            return alias, raw[alias]
    return None, None


def _diagnostic_status(
    warnings: list[str],
    errors: list[str],
    *,
    has_decision: bool,
) -> str:
    if not has_decision or errors:
        return "invalid_response"
    return "warning" if warnings else "ok"


def _invalid_result(
    request: EngineRequest,
    *,
    engine_name: str,
    engine_version: str | None,
    latency_ms: float | None,
    raw: dict[str, Any],
    errors: list[str],
) -> EngineResult:
    _ = engine_name, engine_version
    return EngineResult(
        ok=False,
        request_id=request.request_id,
        decision=None,
        diagnostics=EngineDiagnostics(
            status="invalid_response",
            latency_ms=latency_ms,
            errors=errors,
            raw=raw,
        ),
    )


def _normalize_action_type(value: str) -> str:
    return _ACTION_TYPE_ALIASES.get(value, value)


def _optional_str(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _tile_kind(tile: Any) -> int | None:
    if not isinstance(tile, str):
        return None
    try:
        return Tile.from_mjai(tile).kind_index()
    except ValueError:
        return None


def _stable_raw(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {
            str(key): _stable_raw(item)
            for key, item in sorted(value.items(), key=lambda item: str(item[0]))
        }
    if isinstance(value, list):
        return [_stable_raw(item) for item in value]
    if isinstance(value, tuple):
        return [_stable_raw(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    return value


def _action_label(candidate: MortalCandidate) -> str:
    action = candidate.engine_candidate.action
    tile = action.get("pai")
    if tile is None:
        return str(action.get("type"))
    return f"{action.get('type')}:{tile}"
