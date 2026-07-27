from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mahjong_agent.review.models import (
    RecordingReviewReport,
    RegressionCheckResult,
    ReviewDiffItem,
    ReviewDiffReport,
    ReviewError,
)
from mahjong_agent.review.recording_review import generate_recording_review
from mahjong_agent.review.regression import run_recording_regression


def diff_recording_dirs(
    baseline_path: str | Path,
    candidate_path: str | Path,
) -> ReviewDiffReport:
    baseline_review = generate_recording_review(baseline_path).to_dict()
    candidate_review = generate_recording_review(candidate_path).to_dict()
    baseline_regression = run_recording_regression(baseline_path).to_dict()
    candidate_regression = run_recording_regression(candidate_path).to_dict()
    return diff_review_dicts(
        baseline_review,
        candidate_review,
        baseline_regression=baseline_regression,
        candidate_regression=candidate_regression,
    )


def diff_review_reports(
    baseline: RecordingReviewReport | dict[str, Any],
    candidate: RecordingReviewReport | dict[str, Any],
) -> ReviewDiffReport:
    return diff_review_dicts(_as_dict(baseline), _as_dict(candidate))


def diff_review_report_files(
    baseline_path: str | Path,
    candidate_path: str | Path,
) -> ReviewDiffReport:
    return diff_review_dicts(
        _read_report_json(Path(baseline_path)),
        _read_report_json(Path(candidate_path)),
    )


def diff_review_dicts(
    baseline: dict[str, Any],
    candidate: dict[str, Any],
    *,
    baseline_regression: dict[str, Any] | RegressionCheckResult | None = None,
    candidate_regression: dict[str, Any] | RegressionCheckResult | None = None,
) -> ReviewDiffReport:
    baseline_regression_dict = (
        _as_dict(baseline_regression) if baseline_regression is not None else None
    )
    candidate_regression_dict = (
        _as_dict(candidate_regression) if candidate_regression is not None else None
    )

    diffs: list[ReviewDiffItem] = []
    _compare_breaking_field(diffs, baseline, candidate, "event_count", "Event count changed.")
    _compare_breaking_field(diffs, baseline, candidate, "step_count", "Step count changed.")
    _compare_breaking_field(diffs, baseline, candidate, "actor", "Actor changed.")

    _compare_issue_counts(diffs, baseline, candidate)
    _compare_engine_validation_counts(diffs, baseline, candidate)
    _compare_regression_status(
        diffs,
        baseline_regression_dict,
        candidate_regression_dict,
    )

    _compare_warning_field(diffs, baseline, candidate, "shanten", "Shanten summary changed.")
    _compare_warning_field(diffs, baseline, candidate, "waits", "Waits summary changed.")
    _compare_warning_field(diffs, baseline, candidate, "ukeire", "Ukeire summary changed.")
    _compare_warning_field(
        diffs,
        baseline,
        candidate,
        "discard_options",
        "Discard option summary changed.",
    )
    _compare_warning_field(
        diffs,
        baseline,
        candidate,
        "recommendation_shape",
        "Recommendation shape cross-reference changed.",
    )
    _compare_warning_field(
        diffs,
        baseline,
        candidate,
        "actual_actions",
        "Actual action summary changed.",
    )
    _compare_recommendation(diffs, baseline, candidate)
    _compare_warning_engine_counts(diffs, baseline, candidate)

    _compare_info_field(diffs, baseline, candidate, "recording_id", "Recording id changed.")
    _compare_info_field(diffs, baseline, candidate, "session_id", "Session id changed.")
    _compare_info_field(diffs, baseline, candidate, "schema_version", "Schema version changed.")
    _compare_info_field(diffs, baseline, candidate, "engine", "Engine metadata changed.")

    return _build_report(diffs)


def _compare_breaking_field(
    diffs: list[ReviewDiffItem],
    baseline: dict[str, Any],
    candidate: dict[str, Any],
    path: str,
    message: str,
) -> None:
    _add_if_changed(diffs, "breaking", path, baseline.get(path), candidate.get(path), message)


def _compare_warning_field(
    diffs: list[ReviewDiffItem],
    baseline: dict[str, Any],
    candidate: dict[str, Any],
    path: str,
    message: str,
) -> None:
    _add_if_changed(diffs, "warning", path, baseline.get(path), candidate.get(path), message)


def _compare_info_field(
    diffs: list[ReviewDiffItem],
    baseline: dict[str, Any],
    candidate: dict[str, Any],
    path: str,
    message: str,
) -> None:
    _add_if_changed(diffs, "info", path, baseline.get(path), candidate.get(path), message)


def _compare_issue_counts(
    diffs: list[ReviewDiffItem],
    baseline: dict[str, Any],
    candidate: dict[str, Any],
) -> None:
    baseline_count = _issue_count(baseline)
    candidate_count = _issue_count(candidate)
    if baseline_count == candidate_count:
        return
    severity = "breaking" if candidate_count > baseline_count else "info"
    message = (
        "Structural issue count increased."
        if candidate_count > baseline_count
        else "Structural issue count decreased."
    )
    diffs.append(
        ReviewDiffItem(
            severity=severity,
            path="issues.count",
            baseline=baseline_count,
            candidate=candidate_count,
            message=message,
        )
    )


def _compare_engine_validation_counts(
    diffs: list[ReviewDiffItem],
    baseline: dict[str, Any],
    candidate: dict[str, Any],
) -> None:
    for key in ("invalid_count", "unavailable_count", "error_count"):
        baseline_value = _engine_count(baseline, key)
        candidate_value = _engine_count(candidate, key)
        if candidate_value > baseline_value:
            diffs.append(
                ReviewDiffItem(
                    severity="breaking",
                    path=f"engine_decisions.{key}",
                    baseline=baseline_value,
                    candidate=candidate_value,
                    message=f"Engine {key} increased.",
                )
            )
        elif candidate_value < baseline_value:
            diffs.append(
                ReviewDiffItem(
                    severity="info",
                    path=f"engine_decisions.{key}",
                    baseline=baseline_value,
                    candidate=candidate_value,
                    message=f"Engine {key} decreased.",
                )
            )


def _compare_warning_engine_counts(
    diffs: list[ReviewDiffItem],
    baseline: dict[str, Any],
    candidate: dict[str, Any],
) -> None:
    for key in ("usable_count", "unsupported_count", "not_applicable_count"):
        _add_if_changed(
            diffs,
            "warning",
            f"engine_decisions.{key}",
            _engine_count(baseline, key),
            _engine_count(candidate, key),
            f"Engine {key} changed.",
        )


def _compare_regression_status(
    diffs: list[ReviewDiffItem],
    baseline_regression: dict[str, Any] | None,
    candidate_regression: dict[str, Any] | None,
) -> None:
    if baseline_regression is None or candidate_regression is None:
        return
    baseline_passed = bool(baseline_regression.get("passed"))
    candidate_passed = bool(candidate_regression.get("passed"))
    if baseline_passed and not candidate_passed:
        diffs.append(
            ReviewDiffItem(
                severity="breaking",
                path="regression.passed",
                baseline=baseline_passed,
                candidate=candidate_passed,
                message="Regression status changed from pass to fail.",
            )
        )
    elif baseline_passed != candidate_passed:
        diffs.append(
            ReviewDiffItem(
                severity="info",
                path="regression.passed",
                baseline=baseline_passed,
                candidate=candidate_passed,
                message="Regression status changed.",
            )
        )


def _compare_recommendation(
    diffs: list[ReviewDiffItem],
    baseline: dict[str, Any],
    candidate: dict[str, Any],
) -> None:
    _add_if_changed(
        diffs,
        "warning",
        "engine_decisions.latest_recommendation",
        _engine_decisions(baseline).get("latest_recommendation"),
        _engine_decisions(candidate).get("latest_recommendation"),
        "Latest recommendation changed.",
    )


def _add_if_changed(
    diffs: list[ReviewDiffItem],
    severity: str,
    path: str,
    baseline: Any,
    candidate: Any,
    message: str,
) -> None:
    if baseline == candidate:
        return
    diffs.append(
        ReviewDiffItem(
            severity=severity,
            path=path,
            baseline=baseline,
            candidate=candidate,
            message=message,
        )
    )


def _build_report(diffs: list[ReviewDiffItem]) -> ReviewDiffReport:
    breaking = sum(1 for diff in diffs if diff.severity == "breaking")
    warnings = sum(1 for diff in diffs if diff.severity == "warning")
    info = sum(1 for diff in diffs if diff.severity == "info")
    return ReviewDiffReport(
        ok=breaking == 0,
        changed=bool(diffs),
        breaking_change_count=breaking,
        warning_count=warnings,
        info_count=info,
        diffs=diffs,
    )


def _engine_count(report: dict[str, Any], key: str) -> int:
    value = _engine_decisions(report).get(key)
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _engine_decisions(report: dict[str, Any]) -> dict[str, Any]:
    value = report.get("engine_decisions")
    return value if isinstance(value, dict) else {}


def _issue_count(report: dict[str, Any]) -> int:
    issues = report.get("issues")
    return len(issues) if isinstance(issues, list) else 0


def _as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    to_dict = getattr(value, "to_dict", None)
    if callable(to_dict):
        data = to_dict()
        if isinstance(data, dict):
            return data
    return {}


def _read_report_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ReviewError(f"Failed to read {path.name}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ReviewError(f"Malformed {path.name}: {exc}") from exc
    if not isinstance(data, dict):
        raise ReviewError(f"{path.name} must contain a JSON object.")
    return data
