from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from mahjong_agent.review.models import ReviewError


IssueSeverity = Literal["info", "warning", "error"]
IssueCategory = Literal[
    "recording",
    "replay",
    "state",
    "review",
    "regression",
    "diff",
    "engine",
    "snapshot",
    "fixture",
    "cli",
    "unknown",
]

SEVERITIES = {"info", "warning", "error"}
CATEGORIES = {
    "recording",
    "replay",
    "state",
    "review",
    "regression",
    "diff",
    "engine",
    "snapshot",
    "fixture",
    "cli",
    "unknown",
}
KNOWN_ISSUE_CODES = {
    "recording.missing_artifact",
    "recording.malformed_artifact",
    "recording.manifest_count_mismatch",
    "recording.invalid_manifest",
    "replay.event_error",
    "replay.state_error",
    "review.missing_step",
    "review.unexpected_step",
    "review.invalid_discard_option",
    "regression.step_mismatch",
    "regression.event_mismatch",
    "regression.actor_mismatch",
    "regression.engine_validation_changed",
    "diff.issue_count_changed",
    "diff.engine_invalid_increased",
    "engine.unavailable",
    "engine.timeout",
    "engine.process_exit",
    "engine.broken_pipe",
    "engine.malformed_json",
    "engine.invalid_response",
    "engine.external_not_enabled",
    "engine.executable_missing",
    "engine.executable_not_file",
    "engine.cwd_missing",
    "engine.weights_missing",
    "engine.invalid_timeout",
    "engine.smoke_failed",
    "engine.warning",
    "snapshot.changed",
    "snapshot.invalid_fixture",
    "fixture.missing_file",
    "fixture.invalid_case",
    "cli.invalid_args",
    "unknown.issue",
}

_CODE_PATTERN = re.compile(r"^[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*$")
_TIMING_KEYS = {
    "latency_ms",
    "duration_ms",
    "duration_s",
    "elapsed_ms",
    "elapsed_s",
    "timestamp",
    "created_at",
    "updated_at",
}
_PID_KEYS = {"pid", "process_id", "ppid"}


@dataclass(frozen=True, slots=True)
class IssueLocation:
    event_index: int | None = None
    step_index: int | None = None
    sequence: int | None = None
    actor: int | None = None
    path: str | None = None


@dataclass(frozen=True, slots=True)
class IssueSource:
    component: str = "review"
    name: str | None = None


@dataclass(frozen=True, slots=True)
class ReviewIssue:
    severity: IssueSeverity
    category: IssueCategory
    code: str
    message: str
    details: dict[str, Any] = field(default_factory=dict)
    source: IssueSource = field(default_factory=IssueSource)
    location: IssueLocation = field(default_factory=IssueLocation)


def make_issue(
    *,
    severity: IssueSeverity | str,
    category: IssueCategory | str,
    code: str,
    message: str,
    details: Mapping[str, Any] | None = None,
    source: Mapping[str, Any] | IssueSource | None = None,
    location: Mapping[str, Any] | IssueLocation | None = None,
) -> ReviewIssue:
    severity_value = _validate_severity(severity)
    category_value = _validate_category(category)
    code_value = _validate_code(code)
    return ReviewIssue(
        severity=severity_value,
        category=category_value,
        code=code_value,
        message=str(message),
        details=_stable_mapping(details),
        source=_source_from_value(source),
        location=_location_from_value(location),
    )


def issue_to_dict(issue: ReviewIssue) -> dict[str, Any]:
    return _ordered(
        {
            "severity": issue.severity,
            "category": issue.category,
            "code": issue.code,
            "message": _normalize_text(issue.message),
            "details": _stable_mapping(issue.details),
            "source": _source_to_dict(issue.source),
            "location": _location_to_dict(issue.location),
        }
    )


def issue_from_dict(value: Mapping[str, Any]) -> ReviewIssue:
    return make_issue(
        severity=_string_or(value.get("severity"), "warning"),
        category=_string_or(value.get("category"), "unknown"),
        code=_string_or(value.get("code"), "unknown.issue"),
        message=_string_or(value.get("message"), "Unknown review issue."),
        details=_mapping_or_none(value.get("details")),
        source=_mapping_or_none(value.get("source")),
        location=_mapping_or_none(value.get("location")),
    )


def normalize_issue(value: Mapping[str, Any] | ReviewIssue) -> dict[str, Any]:
    if isinstance(value, ReviewIssue):
        return issue_to_dict(value)
    try:
        return issue_to_dict(issue_from_dict(value))
    except ValueError:
        return issue_to_dict(
            make_issue(
                severity="warning",
                category="unknown",
                code="unknown.issue",
                message=_string_or(value.get("message"), "Unknown review issue."),
                details=dict(value),
            )
        )


def summarize_issues(
    issues: list[ReviewIssue],
    *,
    ok: bool | None = None,
    label: str | None = None,
) -> dict[str, Any]:
    error_count = sum(1 for issue in issues if issue.severity == "error")
    warning_count = sum(1 for issue in issues if issue.severity == "warning")
    info_count = sum(1 for issue in issues if issue.severity == "info")
    data = {
        "ok": error_count == 0 if ok is None else bool(ok),
        "issue_count": len(issues),
        "error_count": error_count,
        "warning_count": warning_count,
        "info_count": info_count,
        "issues": [issue_to_dict(issue) for issue in sorted(issues, key=_issue_sort_key)],
    }
    if label is not None:
        data["label"] = _normalize_text(label)
    return _ordered(data)


def collect_review_issues(report: Mapping[str, Any] | Any) -> list[ReviewIssue]:
    data = _as_dict(report)
    issues: list[ReviewIssue] = []
    for raw in _list_of_mappings(data.get("issues")):
        issues.append(_legacy_review_issue(raw, source_name="review.issues"))
    for step in _list_of_mappings(data.get("steps")):
        sequence = _optional_int(step.get("sequence"))
        location = {"step_index": sequence, "sequence": sequence, "actor": step.get("actor")}
        for raw in _list_of_mappings(step.get("issues")):
            issues.append(
                _legacy_review_issue(
                    raw,
                    source_name="review.step",
                    location=location,
                )
            )
    return _deduplicate(issues)


def collect_regression_issues(report: Mapping[str, Any] | Any) -> list[ReviewIssue]:
    data = _as_dict(report)
    issues = [
        _legacy_regression_issue(raw)
        for raw in _list_of_mappings(data.get("issues"))
    ]
    if data.get("error") and not issues:
        issues.append(
            make_issue(
                severity="error",
                category="regression",
                code="regression.step_mismatch",
                message=str(data["error"]),
                source={"component": "review", "name": "regression.error"},
            )
        )
    return _deduplicate(issues)


def collect_diff_issues(report: Mapping[str, Any] | Any) -> list[ReviewIssue]:
    data = _as_dict(report)
    return _deduplicate(
        [_diff_item_issue(raw) for raw in _list_of_mappings(data.get("diffs"))]
    )


def collect_engine_diagnostic_issues(
    engine_result: Mapping[str, Any] | None,
    *,
    source: Mapping[str, Any] | None = None,
    location: Mapping[str, Any] | None = None,
) -> list[ReviewIssue]:
    if not isinstance(engine_result, Mapping):
        return []
    diagnostics = engine_result.get("diagnostics")
    if not isinstance(diagnostics, Mapping):
        return []
    issue = engine_diagnostics_to_issue(
        diagnostics,
        engine_name=_engine_name_from_result(engine_result),
        source=source,
        location=location,
    )
    return [issue] if issue is not None else []


def engine_diagnostics_to_issue(
    diagnostics: Mapping[str, Any],
    *,
    engine_name: str | None = None,
    source: Mapping[str, Any] | None = None,
    location: Mapping[str, Any] | None = None,
) -> ReviewIssue | None:
    status = _string_or(diagnostics.get("status"), "unknown")
    if status == "ok":
        return None

    warnings = _string_list(diagnostics.get("warnings"))
    errors = _string_list(diagnostics.get("errors"))
    message = _diagnostic_message(status, warnings, errors)
    details = {
        "status": status,
        "engine_name": engine_name,
        "warnings": warnings,
        "errors": errors,
    }
    raw = diagnostics.get("raw")
    if isinstance(raw, Mapping):
        details["raw"] = raw

    code = _engine_code(status, message)
    severity: IssueSeverity = "warning" if status in {"warning", "unavailable"} else "error"
    return make_issue(
        severity=severity,
        category="engine",
        code=code,
        message=message,
        details=details,
        source=source or {"component": "engine", "name": "diagnostics"},
        location=location,
    )


def collect_recording_issues(path: str | Path) -> list[ReviewIssue]:
    from mahjong_agent.review.recording_review import generate_recording_review, load_recording_artifacts
    from mahjong_agent.review.regression import run_recording_regression

    recording_path = Path(path)
    try:
        artifacts = load_recording_artifacts(recording_path)
    except ReviewError as exc:
        return [
            make_issue(
                severity="error",
                category="recording",
                code=_recording_load_code(str(exc)),
                message=str(exc),
                details={"path": str(recording_path)},
                source={"component": "review", "name": "recording_loader"},
            )
        ]

    review = generate_recording_review(recording_path).to_dict()
    regression = run_recording_regression(recording_path).to_dict()
    issues = collect_review_issues(review)
    issues.extend(collect_regression_issues(regression))
    for index, step in enumerate(artifacts.steps, start=1):
        if not isinstance(step, Mapping):
            continue
        analysis = _step_agent_analysis(step)
        if not isinstance(analysis, Mapping):
            continue
        issues.extend(
            collect_engine_diagnostic_issues(
                _mapping_or_none(analysis.get("engine_result")),
                source={"component": "review", "name": "recording.engine_result"},
                location={
                    "event_index": index,
                    "step_index": _optional_int(step.get("sequence")) or index,
                    "actor": _actor_from_step(step),
                },
            )
        )
    return _deduplicate(issues)


def collect_report_issues(report: Mapping[str, Any]) -> list[ReviewIssue]:
    issues: list[ReviewIssue] = []
    if isinstance(report.get("review"), Mapping):
        issues.extend(collect_review_issues(report["review"]))
    if isinstance(report.get("regression"), Mapping):
        issues.extend(collect_regression_issues(report["regression"]))
    if isinstance(report.get("diff"), Mapping):
        issues.extend(collect_diff_issues(report["diff"]))
    if isinstance(report.get("engine_result"), Mapping):
        issues.extend(collect_engine_diagnostic_issues(report["engine_result"]))
    if isinstance(report.get("engine_snapshot_qa"), Mapping):
        issues.extend(collect_engine_snapshot_qa_issues(report["engine_snapshot_qa"]))
    if isinstance(report.get("golden_qa"), Mapping):
        issues.extend(collect_golden_qa_issues(report["golden_qa"]))
    if not issues:
        if "diffs" in report:
            issues.extend(collect_diff_issues(report))
        elif "cases" in report and any(
            "snapshot" in _string_or(case.get("name"), "")
            for case in _list_of_mappings(report.get("cases"))
        ):
            issues.extend(collect_engine_snapshot_qa_issues(report))
        elif "cases" in report:
            issues.extend(collect_golden_qa_issues(report))
        elif "passed" in report and "replayed_event_count" in report:
            issues.extend(collect_regression_issues(report))
        else:
            issues.extend(collect_review_issues(report))
    return _deduplicate(issues)


def collect_engine_snapshot_qa_issues(report: Mapping[str, Any]) -> list[ReviewIssue]:
    issues: list[ReviewIssue] = []
    for case in _list_of_mappings(report.get("cases")):
        if case.get("ok") is True:
            continue
        errors = _string_list(case.get("errors"))
        code = "snapshot.changed" if any("mismatch" in error for error in errors) else "snapshot.invalid_fixture"
        issues.append(
            make_issue(
                severity="error",
                category="snapshot",
                code=code,
                message=errors[0] if errors else "Engine snapshot fixture failed.",
                details={"case": case.get("name"), "errors": errors},
                source={"component": "review", "name": "qa-engine-snapshots"},
            )
        )
    return _deduplicate(issues)


def collect_golden_qa_issues(report: Mapping[str, Any]) -> list[ReviewIssue]:
    issues: list[ReviewIssue] = []
    for case in _list_of_mappings(report.get("cases")):
        if case.get("ok") is True:
            continue
        errors = _string_list(case.get("errors"))
        issues.append(
            make_issue(
                severity="error",
                category="fixture",
                code="fixture.invalid_case",
                message=errors[0] if errors else "Golden QA case failed.",
                details={"case": case.get("name"), "errors": errors},
                source={"component": "review", "name": "qa-golden"},
            )
        )
    return _deduplicate(issues)


def run_review_issue_fixture_suite(fixtures_dir: str | Path | None = None) -> dict[str, Any]:
    root = Path(fixtures_dir) if fixtures_dir is not None else (
        Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "review_issues"
    )
    if not root.exists():
        raise ReviewError(f"Review issue fixture directory does not exist: {root}")
    if not root.is_dir():
        raise ReviewError(f"Review issue fixture path is not a directory: {root}")

    cases = []
    for case_dir in sorted(path for path in root.iterdir() if path.is_dir()):
        input_path = case_dir / "input.json"
        expected_path = case_dir / "expected_issues.json"
        if not input_path.exists() or not expected_path.exists():
            cases.append(_fixture_case(case_dir.name, ["missing input.json or expected_issues.json"]))
            continue
        errors = []
        try:
            actual = summarize_issues(collect_report_issues(_read_json_object(input_path)))
            expected = _read_json_object(expected_path)
            if not _matches_expected_subset(actual, expected):
                errors.append(f"review issue fixture mismatch for {case_dir.name}")
        except Exception as exc:  # defensive fixture-suite boundary
            errors.append(str(exc))
        cases.append(_fixture_case(case_dir.name, errors))
    passed = sum(1 for case in cases if case["ok"])
    failed = len(cases) - passed
    return {
        "ok": failed == 0,
        "case_count": len(cases),
        "passed_count": passed,
        "failed_count": failed,
        "cases": cases,
    }


def _fixture_case(name: str, errors: list[str]) -> dict[str, Any]:
    return {"name": name, "ok": not errors, "errors": list(errors)}


def _legacy_review_issue(
    raw: Mapping[str, Any],
    *,
    source_name: str,
    location: Mapping[str, Any] | None = None,
) -> ReviewIssue:
    code = _string_or(raw.get("code"), "unknown")
    mapped_code = _review_code(code)
    return make_issue(
        severity=_legacy_severity(raw.get("severity")),
        category=_category_from_code(mapped_code),
        code=mapped_code,
        message=_string_or(raw.get("message"), code),
        details={"legacy_code": code},
        source={"component": "review", "name": source_name},
        location=location or _legacy_location(raw),
    )


def _legacy_regression_issue(raw: Mapping[str, Any]) -> ReviewIssue:
    code = _string_or(raw.get("code"), "unknown")
    mapped_code = _regression_code(code)
    return make_issue(
        severity=_legacy_severity(raw.get("severity"), default="error"),
        category=_category_from_code(mapped_code),
        code=mapped_code,
        message=_string_or(raw.get("message"), code),
        details={"legacy_code": code},
        source={"component": "review", "name": "regression"},
        location=_legacy_location(raw),
    )


def _diff_item_issue(raw: Mapping[str, Any]) -> ReviewIssue:
    path = _string_or(raw.get("path"), "diff")
    code = "diff.engine_invalid_increased" if path.startswith("engine_decisions.") else "diff.issue_count_changed"
    return make_issue(
        severity=_diff_severity(raw.get("severity")),
        category="diff",
        code=code,
        message=_string_or(raw.get("message"), "Review diff changed."),
        details={
            "path": path,
            "baseline": raw.get("baseline"),
            "candidate": raw.get("candidate"),
            "legacy_severity": raw.get("severity"),
        },
        source={"component": "review", "name": "diff"},
    )


def _review_code(code: str) -> str:
    if code in {"manifest_event_count_mismatch", "manifest_step_count_mismatch", "event_step_count_mismatch"}:
        return "recording.manifest_count_mismatch"
    if code == "manifest_missing_field":
        return "recording.invalid_manifest"
    if code.startswith("missing_"):
        return "review.missing_step"
    if code == "unknown_engine_validation_status":
        return "engine.warning"
    if code == "invalid_discard_option":
        return "review.invalid_discard_option"
    if code == "engine_validation_unavailable":
        return "engine.unavailable"
    if code == "engine_validation_engine_error":
        return "engine.invalid_response"
    if code.startswith("engine_validation_"):
        return "engine.warning"
    return "unknown.issue"


def _regression_code(code: str) -> str:
    if code == "recording_load_failed":
        return "recording.malformed_artifact"
    if code == "replay_event_failed":
        return "replay.event_error"
    if code == "replay_analysis_error":
        return "replay.state_error"
    if code == "replayed_event_count_mismatch":
        return "regression.event_mismatch"
    if code in {"replayed_step_count_mismatch", "final_shanten_mismatch", "final_actor_hand_mismatch"}:
        return "regression.step_mismatch"
    return "unknown.issue"


def _engine_code(status: str, message: str) -> str:
    text = message.lower()
    if status == "warning":
        return "engine.warning"
    if status == "timeout" or "timed out" in text:
        return "engine.timeout"
    if status == "unavailable":
        return "engine.unavailable"
    if status == "invalid_response":
        return "engine.invalid_response"
    if "broken" in text and "pipe" in text:
        return "engine.broken_pipe"
    if "valid json" in text or "malformed" in text:
        return "engine.malformed_json"
    if "exited" in text or "process exit" in text:
        return "engine.process_exit"
    return "engine.invalid_response"


def _recording_load_code(message: str) -> str:
    if "Missing required recording artifact" in message:
        return "recording.missing_artifact"
    if "Malformed" in message:
        return "recording.malformed_artifact"
    if "manifest" in message:
        return "recording.invalid_manifest"
    return "recording.malformed_artifact"


def _category_from_code(code: str) -> str:
    category = code.split(".", 1)[0]
    return category if category in CATEGORIES else "unknown"


def _legacy_severity(value: Any, *, default: str = "warning") -> str:
    text = value if isinstance(value, str) else default
    if text == "breaking":
        return "error"
    return text if text in SEVERITIES else default


def _diff_severity(value: Any) -> str:
    if value == "breaking":
        return "error"
    if value in {"warning", "info"}:
        return str(value)
    return "warning"


def _diagnostic_message(status: str, warnings: list[str], errors: list[str]) -> str:
    if errors:
        return errors[0]
    if warnings:
        return warnings[0]
    return f"Engine diagnostics status: {status}"


def _engine_name_from_result(value: Mapping[str, Any]) -> str | None:
    decision = value.get("decision")
    if isinstance(decision, Mapping):
        engine_name = decision.get("engine_name")
        if isinstance(engine_name, str):
            return engine_name
    return None


def _step_agent_analysis(step: Mapping[str, Any]) -> Mapping[str, Any] | None:
    result = step.get("result")
    if isinstance(result, Mapping):
        analysis = result.get("agent_analysis")
        if isinstance(analysis, Mapping):
            return analysis
    view = step.get("view")
    if isinstance(view, Mapping):
        analysis = view.get("agent_analysis")
        if isinstance(analysis, Mapping):
            return analysis
    return None


def _actor_from_step(step: Mapping[str, Any]) -> int | None:
    result = step.get("result")
    if isinstance(result, Mapping):
        actor = _optional_int(result.get("actor"))
        if actor is not None:
            return actor
    event = step.get("event")
    if isinstance(event, Mapping):
        return _optional_int(event.get("actor"))
    return None


def _source_from_value(value: Mapping[str, Any] | IssueSource | None) -> IssueSource:
    if isinstance(value, IssueSource):
        return value
    if not isinstance(value, Mapping):
        return IssueSource()
    component = _string_or(value.get("component"), "review")
    name = value.get("name")
    return IssueSource(component=component, name=name if isinstance(name, str) else None)


def _location_from_value(value: Mapping[str, Any] | IssueLocation | None) -> IssueLocation:
    if isinstance(value, IssueLocation):
        return value
    if not isinstance(value, Mapping):
        return IssueLocation()
    return IssueLocation(
        event_index=_optional_int(value.get("event_index")),
        step_index=_optional_int(value.get("step_index")),
        sequence=_optional_int(value.get("sequence")),
        actor=_optional_int(value.get("actor")),
        path=value.get("path") if isinstance(value.get("path"), str) else None,
    )


def _source_to_dict(source: IssueSource) -> dict[str, Any]:
    return _ordered(
        {
            "component": _normalize_text(source.component),
            "name": _normalize_text(source.name),
        }
    )


def _location_to_dict(location: IssueLocation) -> dict[str, Any]:
    return _ordered(
        {
            "actor": location.actor,
            "event_index": location.event_index,
            "path": _normalize_text(location.path),
            "sequence": location.sequence,
            "step_index": location.step_index,
        }
    )


def _legacy_location(raw: Mapping[str, Any]) -> dict[str, Any]:
    sequence = _optional_int(raw.get("sequence"))
    return {"step_index": sequence, "sequence": sequence}


def _stable_mapping(value: Mapping[str, Any] | None) -> dict[str, Any]:
    if value is None:
        return {}
    return _stable_value(dict(value))


def _stable_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        result = {}
        for key, item in sorted(value.items(), key=lambda pair: str(pair[0])):
            key_text = str(key)
            if key_text in _TIMING_KEYS:
                continue
            if key_text in _PID_KEYS:
                result[key_text] = "<pid>"
                continue
            result[key_text] = _stable_value(item)
        return result
    if isinstance(value, list):
        stable = [_stable_value(item) for item in value]
        return sorted(stable, key=lambda item: json.dumps(item, sort_keys=True))
    if isinstance(value, tuple):
        return _stable_value(list(value))
    if isinstance(value, str):
        return _normalize_text(value)
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return _normalize_text(str(value))


def _normalize_text(value: Any) -> Any:
    if value is None:
        return None
    if not isinstance(value, str):
        return value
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


def _ordered(value: dict[str, Any]) -> dict[str, Any]:
    return {key: value[key] for key in sorted(value)}


def _deduplicate(issues: list[ReviewIssue]) -> list[ReviewIssue]:
    seen: set[str] = set()
    result: list[ReviewIssue] = []
    for issue in sorted(issues, key=_issue_sort_key):
        key = json.dumps(issue_to_dict(issue), sort_keys=True, separators=(",", ":"))
        if key in seen:
            continue
        seen.add(key)
        result.append(issue)
    return result


def _issue_sort_key(issue: ReviewIssue) -> tuple[str, str, str, str]:
    data = issue_to_dict(issue)
    return (
        str(data["severity"]),
        str(data["category"]),
        str(data["code"]),
        json.dumps(data["location"], sort_keys=True),
    )


def _validate_severity(value: str) -> IssueSeverity:
    if value not in SEVERITIES:
        raise ValueError(f"Unsupported issue severity: {value}")
    return value  # type: ignore[return-value]


def _validate_category(value: str) -> IssueCategory:
    if value not in CATEGORIES:
        raise ValueError(f"Unsupported issue category: {value}")
    return value  # type: ignore[return-value]


def _validate_code(value: str) -> str:
    if not isinstance(value, str) or not _CODE_PATTERN.match(value):
        raise ValueError(f"Invalid issue code: {value}")
    return value


def _mapping_or_none(value: Any) -> dict[str, Any] | None:
    return dict(value) if isinstance(value, Mapping) else None


def _list_of_mappings(value: Any) -> list[Mapping[str, Any]]:
    return [item for item in value if isinstance(item, Mapping)] if isinstance(value, list) else []


def _string_list(value: Any) -> list[str]:
    return sorted(_normalize_text(item) for item in value if isinstance(item, str)) if isinstance(value, list) else []


def _string_or(value: Any, fallback: str) -> str:
    return value if isinstance(value, str) and value else fallback


def _optional_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, Mapping):
        return dict(value)
    to_dict = getattr(value, "to_dict", None)
    if callable(to_dict):
        data = to_dict()
        if isinstance(data, Mapping):
            return dict(data)
    return {}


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
