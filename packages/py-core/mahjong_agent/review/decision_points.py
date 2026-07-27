from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from mahjong_agent.review.engine_snapshot import normalize_recording_engine_snapshots
from mahjong_agent.review.issues import (
    ReviewIssue,
    collect_recording_issues,
    issue_from_dict,
    issue_to_dict,
)
from mahjong_agent.review.models import ReviewError
from mahjong_agent.review.recording_review import (
    generate_recording_review,
    load_recording_artifacts,
)
from mahjong_agent.review.shape_match import (
    match_engine_to_actual_action,
    match_recommendation_to_shape_options,
)


ACTION_WINDOW_BOUNDARIES = {
    "tsumo",
    "start_kyoku",
    "end_kyoku",
    "hora",
    "ryukyoku",
    "chi",
    "pon",
    "daiminkan",
    "ankan",
    "kakan",
    "reach_accepted",
}


def build_decision_point_index(recording_dir: str | Path) -> dict[str, Any]:
    artifacts = load_recording_artifacts(recording_dir)
    review = generate_recording_review(recording_dir).to_dict()
    engine_snapshots = normalize_recording_engine_snapshots(recording_dir)
    issues = collect_recording_issues(recording_dir)
    report = {
        "review": review,
        "engine_snapshots": engine_snapshots,
        "issues": [issue_to_dict(issue) for issue in issues],
    }
    data = build_decision_point_index_from_report(report)
    data["recording"] = {
        "path": str(artifacts.path).replace("\\", "/"),
        "event_count": len(artifacts.events),
        "step_count": len(artifacts.steps),
        "recording_id": artifacts.manifest.get("recording_id"),
    }
    return _ordered(data)


def build_decision_point_index_from_report(report: Mapping[str, Any]) -> dict[str, Any]:
    review = _mapping(report.get("review"))
    engine_snapshots = _mapping(report.get("engine_snapshots"))
    issues = _issues_from_report(report)
    snapshots = _snapshots_by_sequence(engine_snapshots)
    steps = _list_of_mappings(review.get("steps"))
    points = [
        _decision_point(step, snapshots=snapshots, issues=issues, fallback_sequence=index)
        for index, step in enumerate(steps, start=1)
    ]
    points = _link_actual_actions(points)
    return _ordered(
        {
            "ok": True,
            "schema": "decision_point_index_v2",
            "summary": _summary(points),
            "decision_points": points,
        }
    )


def build_decision_point_index_from_report_file(path: str | Path) -> dict[str, Any]:
    return build_decision_point_index_from_report(_read_json_object(Path(path)))


def _decision_point(
    step: Mapping[str, Any],
    *,
    snapshots: dict[int, Mapping[str, Any]],
    issues: list[ReviewIssue],
    fallback_sequence: int,
) -> dict[str, Any]:
    sequence = _int_or(step.get("sequence"), fallback_sequence)
    snapshot = dict(snapshots.get(sequence, {}))
    engine_result = _mapping(snapshot.get("engine_result"))
    engine_validation = _mapping(snapshot.get("engine_validation"))
    recommendation = _recommendation(step, engine_result)
    validation_status = _string_or(
        step.get("engine_validation_status"),
        _string_or(engine_validation.get("status"), None),
    )
    engine_status = _engine_status(engine_result, validation_status)
    point_issues = _issues_for_point(issues, sequence)
    discard_options = _stable_ranked_options(step.get("discard_options"))
    discard_option_keys = _stable_ranked_options(step.get("discard_option_keys"))
    all_discard_options = _merge_shape_options(discard_options, discard_option_keys)
    discard_option_count = _int_or(
        step.get("discard_option_count"),
        len(discard_options),
    )
    recommendation_shape_match = _mapping(step.get("recommendation_shape_match"))
    if not recommendation_shape_match:
        recommendation_shape_match = (
            match_recommendation_to_shape_options(
                recommendation,
                all_discard_options,
            )
            or {}
        )
    return _ordered(
        {
            "actor": _optional_int(step.get("actor")),
            "actual_action": None,
            "actual_shape_match": None,
            "engine_status": engine_status,
            "event_index": sequence - 1,
            "event_type": _string_or(step.get("event_type"), None),
            "has_engine_result": bool(engine_result),
            "has_shape_discard_options": discard_option_count > 0,
            "has_usable_recommendation": bool(
                recommendation is not None and validation_status == "valid"
            ),
            "issue_codes": sorted({issue.code for issue in point_issues}),
            "issues": [issue_to_dict(issue) for issue in point_issues],
            "recommended_action": recommendation,
            "recommendation_shape_match": (
                _stable_value(recommendation_shape_match)
                if recommendation_shape_match
                else None
            ),
            "discard_option_count": discard_option_count,
            "discard_options": discard_options,
            "discard_option_keys": discard_option_keys,
            "engine_actual_match": None,
            "event_action": (
                _stable_value(_mapping(step.get("event_action")))
                if _mapping(step.get("event_action"))
                else None
            ),
            "sequence": sequence,
            "shanten": _optional_int(step.get("shanten")),
            "snapshot": _snapshot_summary(sequence, snapshot),
            "ukeire_total": _optional_int(step.get("ukeire_total")),
            "validation_status": validation_status,
            "waits": _stable_list(step.get("waits")),
        }
    )


def _recommendation(
    step: Mapping[str, Any],
    engine_result: Mapping[str, Any],
) -> dict[str, Any] | None:
    recommendation = _mapping(step.get("recommendation"))
    if recommendation:
        return _action_summary(recommendation)
    decision = _mapping(engine_result.get("decision"))
    recommended = _mapping(decision.get("recommended_action"))
    if recommended:
        return _action_summary(recommended)
    return None


def _action_summary(value: Mapping[str, Any]) -> dict[str, Any]:
    raw = _mapping(value.get("raw"))
    action_type = _string_or(
        value.get("action_type"),
        _string_or(value.get("type"), _string_or(raw.get("type"), raw.get("action_type"))),
    )
    tile = _string_or(
        value.get("tile"),
        _string_or(
            value.get("pai"),
            _string_or(raw.get("pai"), raw.get("tile")),
        ),
    )
    data = {
        "action_type": action_type,
        "tile": tile,
        "tile_kind": _optional_int(value.get("tile_kind")),
        "rank": _optional_int(value.get("rank")),
        "score": _optional_float(value.get("score")),
        "source": _string_or(value.get("source"), None),
    }
    return _ordered({key: item for key, item in data.items() if item is not None})


def _engine_status(
    engine_result: Mapping[str, Any],
    validation_status: str | None,
) -> str | None:
    diagnostics = _mapping(engine_result.get("diagnostics"))
    status = _string_or(diagnostics.get("status"), None)
    if status is not None:
        return status
    return validation_status


def _snapshot_summary(sequence: int, snapshot: Mapping[str, Any]) -> dict[str, Any] | None:
    if not snapshot:
        return None
    engine_result = _mapping(snapshot.get("engine_result"))
    engine_validation = _mapping(snapshot.get("engine_validation"))
    return _ordered(
        {
            "sequence": sequence,
            "event_type": _string_or(snapshot.get("event_type"), None),
            "engine_result": engine_result if engine_result else None,
            "engine_validation": engine_validation if engine_validation else None,
        }
    )


def _summary(points: list[dict[str, Any]]) -> dict[str, Any]:
    return _ordered(
        {
            "error_count": sum(1 for point in points if _is_error(point)),
            "invalid_count": sum(
                1
                for point in points
                if point.get("validation_status") in {"illegal", "unsupported"}
            ),
            "point_count": len(points),
            "shape_candidate_point_count": sum(
                1 for point in points if point.get("has_shape_discard_options")
            ),
            "shape_exact_match_count": _shape_status_count(points, "exact"),
            "shape_kind_match_count": _shape_status_count(points, "kind"),
            "shape_unmatched_count": _shape_status_count(points, "unmatched"),
            "actual_action_link_count": sum(
                1 for point in points if point.get("actual_action") is not None
            ),
            "actual_shape_exact_count": _nested_status_count(
                points, "actual_shape_match", "exact"
            ),
            "actual_shape_kind_count": _nested_status_count(
                points, "actual_shape_match", "kind"
            ),
            "actual_shape_unmatched_count": _nested_status_count(
                points, "actual_shape_match", "unmatched"
            ),
            "engine_actual_exact_count": _nested_status_count(
                points, "engine_actual_match", "exact"
            ),
            "engine_actual_kind_count": _nested_status_count(
                points, "engine_actual_match", "kind"
            ),
            "engine_actual_different_count": _nested_status_count(
                points, "engine_actual_match", "different"
            ),
            "unavailable_count": sum(
                1
                for point in points
                if point.get("validation_status") == "unavailable"
                or point.get("engine_status") == "unavailable"
            ),
            "usable_count": sum(1 for point in points if point.get("has_usable_recommendation")),
            "warning_count": sum(1 for point in points if _has_warning(point)),
        }
    )


def _is_error(point: Mapping[str, Any]) -> bool:
    if point.get("engine_status") in {"engine_error", "timeout", "invalid_response"}:
        return True
    return any(
        isinstance(issue, Mapping) and issue.get("severity") == "error"
        for issue in _list_of_mappings(point.get("issues"))
    )


def _shape_status_count(points: list[dict[str, Any]], status: str) -> int:
    return sum(
        1
        for point in points
        if _mapping(point.get("recommendation_shape_match")).get("status") == status
    )


def _nested_status_count(
    points: list[dict[str, Any]],
    field: str,
    status: str,
) -> int:
    return sum(
        1 for point in points if _mapping(point.get(field)).get("status") == status
    )


def _link_actual_actions(points: list[dict[str, Any]]) -> list[dict[str, Any]]:
    for index, point in enumerate(points):
        if not point.get("has_shape_discard_options"):
            continue
        actor = _optional_int(point.get("actor"))
        if actor is None:
            continue
        for candidate in points[index + 1 :]:
            event_type = _string_or(candidate.get("event_type"), None)
            if event_type == "dahai":
                actual_action = _mapping(candidate.get("event_action"))
                if _optional_int(actual_action.get("actor")) == actor:
                    if actual_action:
                        shape_options = _merge_shape_options(
                            _list_of_mappings(point.get("discard_options")),
                            _list_of_mappings(point.get("discard_option_keys")),
                        )
                        point["actual_action"] = _stable_value(actual_action)
                        point["actual_shape_match"] = (
                            match_recommendation_to_shape_options(
                                actual_action,
                                shape_options,
                            )
                        )
                        point["engine_actual_match"] = match_engine_to_actual_action(
                            _mapping(point.get("recommended_action")),
                            actual_action,
                        )
                break
            if event_type in ACTION_WINDOW_BOUNDARIES:
                break
    return [_ordered(point) for point in points]


def _merge_shape_options(
    summaries: Sequence[Mapping[str, Any]],
    keys: Sequence[Mapping[str, Any]],
) -> list[Mapping[str, Any]]:
    merged = [dict(option) for option in summaries]
    seen_ranks = {_optional_int(option.get("rank")) for option in merged}
    merged.extend(
        dict(option)
        for option in keys
        if _optional_int(option.get("rank")) not in seen_ranks
    )
    return sorted(
        merged,
        key=lambda option: (
            _int_or(option.get("rank"), 999),
            json.dumps(option, sort_keys=True, separators=(",", ":")),
        ),
    )


def _has_warning(point: Mapping[str, Any]) -> bool:
    if point.get("engine_status") == "warning":
        return True
    return any(
        isinstance(issue, Mapping) and issue.get("severity") == "warning"
        for issue in _list_of_mappings(point.get("issues"))
    )


def _snapshots_by_sequence(value: Mapping[str, Any]) -> dict[int, Mapping[str, Any]]:
    result: dict[int, Mapping[str, Any]] = {}
    for index, item in enumerate(_list_of_mappings(value.get("snapshots")), start=1):
        sequence = _int_or(item.get("sequence"), index)
        result[sequence] = item
    return result


def _issues_from_report(report: Mapping[str, Any]) -> list[ReviewIssue]:
    raw_issues = _list_of_mappings(report.get("issues"))
    if not raw_issues:
        summary = _mapping(report.get("issues_summary"))
        raw_issues = _list_of_mappings(summary.get("issues"))
    result = []
    for raw in raw_issues:
        try:
            result.append(issue_from_dict(raw))
        except ValueError:
            continue
    return result


def _issues_for_point(issues: list[ReviewIssue], sequence: int) -> list[ReviewIssue]:
    matched = []
    for issue in issues:
        location = issue.location
        if location.sequence == sequence or location.step_index == sequence:
            matched.append(issue)
        elif location.event_index is not None and location.event_index in {sequence, sequence - 1}:
            matched.append(issue)
    return sorted(matched, key=lambda issue: (issue.severity, issue.code, issue.message))


def _mapping(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _list_of_mappings(value: Any) -> list[Mapping[str, Any]]:
    return [item for item in value if isinstance(item, Mapping)] if isinstance(value, list) else []


def _stable_list(value: Any) -> list[Any]:
    if not isinstance(value, list):
        return []
    return sorted(
        [_stable_value(item) for item in value],
        key=lambda item: json.dumps(item, sort_keys=True, separators=(",", ":")),
    )


def _stable_ranked_options(value: Any) -> list[dict[str, Any]]:
    options = [
        _ordered({str(key): _stable_value(item) for key, item in option.items()})
        for option in _list_of_mappings(value)
    ]
    return sorted(
        options,
        key=lambda option: (
            _int_or(option.get("rank"), 999),
            json.dumps(option, sort_keys=True, separators=(",", ":")),
        ),
    )


def _stable_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        return _ordered({str(key): _stable_value(item) for key, item in value.items()})
    if isinstance(value, list):
        return _stable_list(value)
    if isinstance(value, tuple):
        return _stable_list(list(value))
    if isinstance(value, float):
        return round(value, 6)
    return value


def _ordered(value: dict[str, Any]) -> dict[str, Any]:
    return {key: value[key] for key in sorted(value)}


def _string_or(value: Any, fallback: str | None) -> str | None:
    return value if isinstance(value, str) and value else fallback


def _optional_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _int_or(value: Any, fallback: int) -> int:
    parsed = _optional_int(value)
    return parsed if parsed is not None else fallback


def _optional_float(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return round(float(value), 6)
    except (TypeError, ValueError):
        return None


def _read_json_object(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ReviewError(f"Malformed {path.name}: {exc}") from exc
    except OSError as exc:
        raise ReviewError(f"Failed to read {path.name}: {exc}") from exc
    if not isinstance(data, dict):
        raise ReviewError(f"{path.name} must contain a JSON object.")
    return data
