from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

from mahjong_agent.review.models import ReviewError
from mahjong_agent.review.recording_review import load_recording_artifacts


DEFAULT_ENGINE_SNAPSHOT_FIXTURES_DIR = (
    Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "engine_snapshots"
)

_TIMING_KEYS = {
    "latency_ms",
    "duration_ms",
    "duration_s",
    "elapsed_ms",
    "elapsed_s",
    "started_at",
    "ended_at",
    "timestamp",
    "created_at",
    "updated_at",
}
_PID_KEYS = {"pid", "process_id", "ppid"}
_EMPTY = object()


def normalize_engine_decision_snapshot(value: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None

    candidates = _candidate_snapshots(value.get("candidates"))
    recommended = _candidate_snapshot(value.get("recommended_action"))
    if recommended is None and candidates:
        recommended = candidates[0]
    return _ordered_dict(
        {
            "request_id": _stable_scalar(value.get("request_id")),
            "engine_name": _stable_scalar(value.get("engine_name")),
            "engine_version": _stable_scalar(value.get("engine_version")),
            "recommended_action": recommended,
            "candidates": candidates,
            "metadata": _decision_metadata(value),
            "diagnostics": _diagnostics_snapshot(value.get("diagnostics")),
        }
    )


def normalize_engine_result_snapshot(value: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(value, dict):
        return _ordered_dict(
            {
                "ok": False,
                "request_id": None,
                "decision": None,
                "diagnostics": _diagnostics_snapshot(None),
            }
        )
    return _ordered_dict(
        {
            "ok": bool(value.get("ok")),
            "request_id": _stable_scalar(value.get("request_id")),
            "decision": normalize_engine_decision_snapshot(value.get("decision")),
            "diagnostics": _diagnostics_snapshot(value.get("diagnostics")),
        }
    )


def normalize_recording_engine_snapshots(recording_dir: str | Path) -> dict[str, Any]:
    artifacts = load_recording_artifacts(recording_dir)
    snapshots = []
    for index, step in enumerate(artifacts.steps, start=1):
        if not isinstance(step, dict):
            continue
        result = _dict_or_none(step.get("result"))
        view = _dict_or_none(step.get("view"))
        analysis = _agent_analysis(result, view)
        engine_result = _dict_or_none(analysis.get("engine_result")) if analysis else None
        engine_decision = _dict_or_none(analysis.get("engine_decision")) if analysis else None
        engine_validation = _dict_or_none(step.get("engine_validation"))
        if engine_validation is None and analysis is not None:
            engine_validation = _dict_or_none(analysis.get("engine_validation"))
        event = _dict_or_none(step.get("event"))
        snapshots.append(
            _ordered_dict(
                {
                    "sequence": _stable_int(step.get("sequence"), index),
                    "event_type": _stable_scalar(event.get("type")) if event else None,
                    "engine_result": (
                        normalize_engine_result_snapshot(engine_result)
                        if engine_result is not None
                        else None
                    ),
                    "engine_decision": (
                        normalize_engine_decision_snapshot(engine_decision)
                        if engine_result is None
                        else None
                    ),
                    "engine_validation": _engine_validation_snapshot(engine_validation),
                }
            )
        )

    return _ordered_dict(
        {
            "schema": "engine_decision_snapshot_v0",
            "recording": _ordered_dict(
                {
                    "event_count": len(artifacts.events),
                    "step_count": len(artifacts.steps),
                    "engine": _stable_value(artifacts.manifest.get("engine")),
                }
            ),
            "summary": _ordered_dict(
                {
                    "snapshot_count": len(snapshots),
                    "engine_result_count": sum(
                        1 for snapshot in snapshots if snapshot["engine_result"] is not None
                    ),
                    "engine_validation_count": sum(
                        1
                        for snapshot in snapshots
                        if snapshot["engine_validation"] is not None
                    ),
                }
            ),
            "snapshots": snapshots,
        }
    )


def normalize_engine_snapshot_fixture_input(value: dict[str, Any]) -> dict[str, Any]:
    engine_result = _dict_or_none(value.get("engine_result"))
    engine_decision = _dict_or_none(value.get("engine_decision"))
    return _ordered_dict(
        {
            "engine_result": (
                normalize_engine_result_snapshot(engine_result)
                if engine_result is not None
                else None
            ),
            "engine_decision": (
                normalize_engine_decision_snapshot(engine_decision)
                if engine_result is None
                else None
            ),
            "engine_validation": _engine_validation_snapshot(
                _dict_or_none(value.get("engine_validation"))
            ),
        }
    )


def run_engine_snapshot_fixture_suite(
    fixtures_dir: str | Path | None = None,
) -> dict[str, Any]:
    root = Path(fixtures_dir) if fixtures_dir is not None else DEFAULT_ENGINE_SNAPSHOT_FIXTURES_DIR
    if not root.exists():
        raise ReviewError(f"Engine snapshot fixture directory does not exist: {root}")
    if not root.is_dir():
        raise ReviewError(f"Engine snapshot fixture path is not a directory: {root}")

    cases = []
    for case_dir in sorted(path for path in root.iterdir() if path.is_dir()):
        input_path = case_dir / "input.json"
        expected_path = case_dir / "expected_snapshot.json"
        if not input_path.exists() or not expected_path.exists():
            continue
        errors = []
        try:
            actual = normalize_engine_snapshot_fixture_input(_read_json_object(input_path))
            expected = _read_json_object(expected_path)
            if not _matches_expected_subset(actual, expected):
                errors.append(f"engine snapshot mismatch for {case_dir.name}")
        except Exception as exc:  # defensive fixture-suite boundary
            errors.append(str(exc))
        cases.append(
            _ordered_dict(
                {
                    "name": case_dir.name,
                    "ok": not errors,
                    "errors": errors,
                }
            )
        )

    passed = sum(1 for case in cases if case["ok"])
    failed = len(cases) - passed
    return _ordered_dict(
        {
            "ok": failed == 0,
            "case_count": len(cases),
            "passed_count": passed,
            "failed_count": failed,
            "cases": cases,
        }
    )


def _candidate_snapshots(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    candidates = [
        (snapshot, index)
        for index, item in enumerate(value)
        for snapshot in [_candidate_snapshot(item)]
        if snapshot is not None
    ]
    return [
        snapshot
        for snapshot, _index in sorted(
            candidates,
            key=lambda item: (
                _rank_sort(item[0].get("rank")),
                _score_sort(item[0].get("score"), has_rank=item[0].get("rank") is not None),
                _action_sort(item[0].get("action")),
                item[1],
            ),
        )
    ]


def _candidate_snapshot(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    action = _action_snapshot(value)
    metadata = _metadata_from_candidate(value)
    rank = _stable_rank(value.get("rank"))
    score = _stable_score(value.get("score"))
    return _ordered_dict(
        {
            "action": action,
            "score": score,
            "rank": rank,
            "metadata": metadata,
        }
    )


def _action_snapshot(value: dict[str, Any]) -> dict[str, Any]:
    if isinstance(value.get("action"), dict):
        action = value["action"]
        data = {
            "type": action.get("type", action.get("action_type")),
            "actor": action.get("actor"),
            "tile": action.get("pai", action.get("tile")),
            "tile_kind": action.get("tile_kind"),
        }
    else:
        raw = _dict_or_none(value.get("raw")) or {}
        data = {
            "type": value.get("action_type", raw.get("type", raw.get("action_type"))),
            "actor": raw.get("actor"),
            "tile": value.get("tile", raw.get("pai", raw.get("tile"))),
            "tile_kind": value.get("tile_kind", raw.get("tile_kind")),
        }
    return _ordered_dict(
        {
            key: _stable_value(item)
            for key, item in data.items()
            if item is not None
        }
    )


def _metadata_from_candidate(value: dict[str, Any]) -> dict[str, Any]:
    metadata = value.get("metadata")
    if not isinstance(metadata, dict):
        raw = _dict_or_none(value.get("raw")) or {}
        metadata = raw.get("metadata")
    if not isinstance(metadata, dict):
        return {}
    return _stable_value(metadata)


def _decision_metadata(value: dict[str, Any]) -> dict[str, Any]:
    metadata = value.get("metadata")
    if not isinstance(metadata, dict):
        raw = _dict_or_none(value.get("raw")) or {}
        metadata = raw.get("metadata")
    if not isinstance(metadata, dict):
        return {}
    return _stable_value(metadata)


def _diagnostics_snapshot(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return _ordered_dict(
            {
                "status": None,
                "code": None,
                "message": None,
                "details": {},
            }
        )
    warnings = _stable_string_list(value.get("warnings"))
    errors = _stable_string_list(value.get("errors"))
    details: dict[str, Any] = {}
    raw_details = value.get("details")
    if isinstance(raw_details, dict):
        details.update(_stable_value(raw_details))
    if warnings:
        details["warnings"] = warnings
    if errors:
        details["errors"] = errors
    return _ordered_dict(
        {
            "status": _stable_scalar(value.get("status")),
            "code": _stable_scalar(value.get("code", value.get("status"))),
            "message": _stable_message(value, warnings=warnings, errors=errors),
            "details": _stable_value(details),
        }
    )


def _engine_validation_snapshot(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    issues = value.get("issues")
    stable_issues = []
    if isinstance(issues, list):
        stable_issues = sorted(
            [
                _ordered_dict(
                    {
                        "code": _stable_scalar(issue.get("code")),
                        "message": _normalize_text(issue.get("message")),
                        "severity": _stable_scalar(issue.get("severity")),
                        "candidate_rank": _stable_rank(issue.get("candidate_rank")),
                    }
                )
                for issue in issues
                if isinstance(issue, dict)
            ],
            key=lambda item: (
                str(item.get("code")),
                str(item.get("candidate_rank")),
                str(item.get("message")),
            ),
        )
    return _ordered_dict(
        {
            "status": _stable_scalar(value.get("status")),
            "is_usable": bool(value.get("is_usable")),
            "issues": stable_issues,
            "selected_action": _candidate_snapshot(
                value.get("selected_action"),
            ),
            "fallback_reason": _normalize_text(value.get("fallback_reason")),
        }
    )


def _stable_value(value: Any) -> Any:
    if isinstance(value, dict):
        result = {}
        for key, item in sorted(value.items(), key=lambda pair: str(pair[0])):
            key_text = str(key)
            normalized = _stable_value(item)
            if normalized is _EMPTY:
                continue
            if key_text in _TIMING_KEYS:
                continue
            if key_text in _PID_KEYS:
                result[key_text] = "<pid>"
                continue
            result[key_text] = normalized
        return result
    if isinstance(value, list):
        normalized_items = [_stable_value(item) for item in value]
        stable_items = [item for item in normalized_items if item is not _EMPTY]
        if all(_sortable(item) for item in stable_items):
            return sorted(stable_items, key=lambda item: json.dumps(item, sort_keys=True))
        return stable_items
    if isinstance(value, tuple):
        return _stable_value(list(value))
    if isinstance(value, float):
        if not math.isfinite(value):
            return str(value)
        return round(value, 6)
    if isinstance(value, str):
        return _normalize_text(value)
    if isinstance(value, (int, bool)) or value is None:
        return value
    return _normalize_text(str(value))


def _stable_scalar(value: Any) -> Any:
    stable = _stable_value(value)
    if isinstance(stable, (dict, list)):
        return None
    return stable


def _stable_score(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        score = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(score):
        return None
    return round(score, 6)


def _stable_rank(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        rank = int(value)
    except (TypeError, ValueError):
        return None
    return rank if rank >= 1 else None


def _stable_int(value: Any, fallback: int) -> int:
    if isinstance(value, bool):
        return fallback
    try:
        return int(value)
    except (TypeError, ValueError):
        return fallback


def _rank_sort(value: Any) -> tuple[int, int]:
    rank = _stable_rank(value)
    return (0, rank) if rank is not None else (1, 0)


def _score_sort(value: Any, *, has_rank: bool) -> float:
    if has_rank:
        return 0.0
    score = _stable_score(value)
    return -score if score is not None else 0.0


def _action_sort(value: Any) -> str:
    return json.dumps(_stable_value(value), sort_keys=True, separators=(",", ":"))


def _stable_message(
    value: dict[str, Any],
    *,
    warnings: list[str],
    errors: list[str],
) -> str | None:
    explicit = value.get("message")
    if isinstance(explicit, str) and explicit:
        return _normalize_text(explicit)
    if errors:
        return errors[0]
    if warnings:
        return warnings[0]
    return None


def _stable_string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return sorted(
        _normalize_text(item)
        for item in value
        if isinstance(item, str) and item
    )


def _normalize_text(value: Any) -> Any:
    if not isinstance(value, str):
        return None if value is None else value
    text = value.replace("\\", "/")
    text = re.sub(r"\bpid[ =:]+\d+\b", "pid=<pid>", text, flags=re.IGNORECASE)
    text = re.sub(r"\bprocess id[ =:]+\d+\b", "process id=<pid>", text, flags=re.IGNORECASE)
    text = re.sub(
        r"\b(latency|duration|elapsed)[ _-]?(ms|s)?[ =:]+\d+(?:\.\d+)?\b",
        r"\1=<duration>",
        text,
        flags=re.IGNORECASE,
    )
    return text


def _agent_analysis(
    result: dict[str, Any] | None,
    view: dict[str, Any] | None,
) -> dict[str, Any] | None:
    if result is not None:
        analysis = _dict_or_none(result.get("agent_analysis"))
        if analysis is not None:
            return analysis
    if view is not None:
        return _dict_or_none(view.get("agent_analysis"))
    return None


def _dict_or_none(value: Any) -> dict[str, Any] | None:
    return value if isinstance(value, dict) else None


def _ordered_dict(value: dict[str, Any]) -> dict[str, Any]:
    result = {}
    for key in sorted(value):
        item = value[key]
        if key == "_original_index":
            continue
        result[key] = item
    return result


def _sortable(value: Any) -> bool:
    return isinstance(value, (str, int, float, bool, type(None), dict, list))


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


def _matches_expected_subset(actual: Any, expected: Any) -> bool:
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return False
        return all(
            key in actual and _matches_expected_subset(actual[key], value)
            for key, value in expected.items()
        )
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) < len(expected):
            return False
        return all(
            _matches_expected_subset(actual_item, expected_item)
            for actual_item, expected_item in zip(actual, expected)
        )
    return actual == expected
