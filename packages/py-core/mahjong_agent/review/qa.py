from __future__ import annotations

import json
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mahjong_agent.review.diff import diff_recording_dirs
from mahjong_agent.review.decision_points import build_decision_point_index
from mahjong_agent.review.models import GoldenCaseResult, GoldenSuiteReport, ReviewError
from mahjong_agent.review.recording_review import generate_recording_review
from mahjong_agent.review.regression import run_recording_regression


DEFAULT_GOLDEN_FIXTURES_DIR = (
    Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "golden_recordings"
)


@dataclass(frozen=True, slots=True)
class GoldenCase:
    name: str
    path: Path
    events_path: Path
    metadata: dict[str, Any]


def discover_golden_cases(fixtures_dir: str | Path | None = None) -> list[GoldenCase]:
    root = Path(fixtures_dir) if fixtures_dir is not None else DEFAULT_GOLDEN_FIXTURES_DIR
    if not root.exists():
        raise ReviewError(f"Golden fixture directory does not exist: {root}")
    if not root.is_dir():
        raise ReviewError(f"Golden fixture path is not a directory: {root}")

    cases: list[GoldenCase] = []
    for path in sorted(item for item in root.iterdir() if item.is_dir()):
        events_path = path / "events.jsonl"
        if not events_path.exists():
            continue
        cases.append(
            GoldenCase(
                name=path.name,
                path=path,
                events_path=events_path,
                metadata=_read_metadata(path / "metadata.json"),
            )
        )
    return cases


def run_golden_suite(
    fixtures_dir: str | Path | None = None,
    *,
    work_dir: str | Path | None = None,
) -> GoldenSuiteReport:
    cases = discover_golden_cases(fixtures_dir)
    if work_dir is not None:
        results = [
            run_golden_case(case, Path(work_dir) / case.name)
            for case in cases
        ]
    else:
        with tempfile.TemporaryDirectory(prefix="mahjong-agent-golden-qa-") as temp_dir:
            results = [
                run_golden_case(case, Path(temp_dir) / case.name)
                for case in cases
            ]
    passed = sum(1 for result in results if result.ok)
    failed = len(results) - passed
    return GoldenSuiteReport(
        ok=failed == 0,
        case_count=len(results),
        passed_count=passed,
        failed_count=failed,
        cases=results,
    )


def run_golden_case(case: GoldenCase, output_root: Path) -> GoldenCaseResult:
    errors: list[str] = []
    event_count: int | None = None
    step_count: int | None = None
    review_ok = False
    regression_ok = False
    diff_ok: bool | None = None

    try:
        events = _read_jsonl(case.events_path)
        event_count = len(events)
        recording_dir = _record_events(
            events,
            output_root=output_root,
            actor=_metadata_int(case.metadata, "actor", default=0),
            engine=_metadata_engine(case.metadata),
        )
        review = generate_recording_review(recording_dir).to_dict()
        decision_points = build_decision_point_index(recording_dir)
        regression = run_recording_regression(recording_dir).to_dict()
        diff = diff_recording_dirs(recording_dir, recording_dir).to_dict()

        step_count = review["step_count"]
        review_ok = not review["issues"]
        regression_ok = bool(regression["passed"])
        diff_ok = bool(diff["ok"]) and not bool(diff["changed"])

        _compare_expected_snapshot(
            errors,
            case.path / "expected" / "review_snapshot.json",
            normalize_review_report_for_snapshot(review),
            "review",
        )
        _compare_expected_snapshot(
            errors,
            case.path / "expected" / "decision_points_snapshot.json",
            normalize_decision_point_index_for_snapshot(decision_points),
            "decision-points",
        )
        _compare_expected_snapshot(
            errors,
            case.path / "expected" / "regression_snapshot.json",
            normalize_regression_report_for_snapshot(regression),
            "regression",
        )
    except Exception as exc:  # defensive case boundary for QA suites
        errors.append(str(exc))

    ok = review_ok and regression_ok and bool(diff_ok) and not errors
    return GoldenCaseResult(
        name=case.name,
        ok=ok,
        event_count=event_count,
        step_count=step_count,
        review_ok=review_ok,
        regression_ok=regression_ok,
        diff_ok=diff_ok,
        errors=errors,
    )


def normalize_review_report_for_snapshot(report: dict[str, Any]) -> dict[str, Any]:
    return {
        "event_count": report.get("event_count"),
        "step_count": report.get("step_count"),
        "actor": report.get("actor"),
        "issue_count": _list_count(report.get("issues")),
        "engine_decisions": _stable_engine_decisions(report.get("engine_decisions")),
        "shanten": report.get("shanten"),
        "waits": report.get("waits"),
        "ukeire": report.get("ukeire"),
        "discard_options": report.get("discard_options"),
        "recommendation_shape": report.get("recommendation_shape"),
        "actual_actions": report.get("actual_actions"),
        "steps": _stable_review_steps(report.get("steps")),
    }


def normalize_decision_point_index_for_snapshot(
    index: dict[str, Any],
) -> dict[str, Any]:
    summary = index.get("summary")
    summary = summary if isinstance(summary, dict) else {}
    summary_keys = (
        "point_count",
        "shape_candidate_point_count",
        "shape_exact_match_count",
        "shape_kind_match_count",
        "shape_unmatched_count",
        "actual_action_link_count",
        "actual_shape_exact_count",
        "actual_shape_kind_count",
        "actual_shape_unmatched_count",
        "engine_actual_exact_count",
        "engine_actual_kind_count",
        "engine_actual_different_count",
    )
    return {
        "schema": index.get("schema"),
        "summary": {key: summary.get(key) for key in summary_keys},
        "decision_points": _stable_decision_points(index.get("decision_points")),
    }


def normalize_regression_report_for_snapshot(report: dict[str, Any]) -> dict[str, Any]:
    return {
        "passed": report.get("passed"),
        "event_count": report.get("event_count"),
        "recorded_step_count": report.get("recorded_step_count"),
        "replayed_event_count": report.get("replayed_event_count"),
        "replayed_step_count": report.get("replayed_step_count"),
        "final_recorded_shanten": report.get("final_recorded_shanten"),
        "final_replayed_shanten": report.get("final_replayed_shanten"),
        "issue_count": _list_count(report.get("issues")),
    }


def _record_events(
    events: list[dict[str, Any]],
    *,
    output_root: Path,
    actor: int,
    engine: str | dict[str, Any],
) -> Path:
    from mahjong_agent.api.session_manager import SessionManager

    output_root.mkdir(parents=True, exist_ok=True)
    manager = SessionManager()
    session_id = manager.create_session(
        actor=actor,
        engine=engine,
        recording={"enabled": True, "directory": str(output_root)},
    )
    for event in events:
        manager.apply_raw_event(session_id, event)
    return Path(manager.recording_info(session_id)["path"])


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    try:
        with path.open("r", encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                stripped = line.strip()
                if not stripped:
                    continue
                data = json.loads(stripped)
                if not isinstance(data, dict):
                    raise ReviewError(
                        f"{path.name} line {line_number} must contain a JSON object."
                    )
                records.append(data)
    except json.JSONDecodeError as exc:
        raise ReviewError(f"Malformed {path.name}: {exc}") from exc
    except OSError as exc:
        raise ReviewError(f"Failed to read {path.name}: {exc}") from exc
    return records


def _read_metadata(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ReviewError(f"Malformed {path.name}: {exc}") from exc
    except OSError as exc:
        raise ReviewError(f"Failed to read {path.name}: {exc}") from exc
    if not isinstance(data, dict):
        raise ReviewError(f"{path.name} must contain a JSON object.")
    return data


def _compare_expected_snapshot(
    errors: list[str],
    path: Path,
    actual: dict[str, Any],
    label: str,
) -> None:
    if not path.exists():
        return
    expected = _read_metadata(path)
    if not _matches_expected_subset(actual, expected):
        errors.append(f"{label} snapshot mismatch for {path}")


def _metadata_int(metadata: dict[str, Any], key: str, *, default: int) -> int:
    value = metadata.get(key, default)
    if isinstance(value, bool):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _metadata_engine(metadata: dict[str, Any]) -> str | dict[str, Any]:
    engine = metadata.get("engine", "mock")
    return engine if isinstance(engine, (str, dict)) else "mock"


def _stable_engine_decisions(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    keys = (
        "usable_count",
        "invalid_count",
        "unsupported_count",
        "unavailable_count",
        "error_count",
        "not_applicable_count",
    )
    return {key: value.get(key) for key in keys}


def _stable_review_steps(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    keys = (
        "sequence",
        "event_type",
        "actor",
        "shanten",
        "discard_option_count",
        "discard_options",
        "recommendation_shape_match",
        "event_action",
    )
    return [
        {key: step.get(key) for key in keys}
        for step in value
        if isinstance(step, dict)
    ]


def _stable_decision_points(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    keys = (
        "sequence",
        "event_type",
        "actor",
        "shanten",
        "discard_option_count",
        "discard_options",
        "recommended_action",
        "recommendation_shape_match",
        "event_action",
        "actual_action",
        "actual_shape_match",
        "engine_actual_match",
    )
    return [
        {key: point.get(key) for key in keys}
        for point in value
        if isinstance(point, dict)
    ]


def _list_count(value: Any) -> int:
    return len(value) if isinstance(value, list) else 0


def _matches_expected_subset(actual: Any, expected: Any) -> bool:
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return False
        return all(
            key in actual and _matches_expected_subset(actual[key], value)
            for key, value in expected.items()
        )
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            return False
        return all(
            _matches_expected_subset(actual_item, expected_item)
            for actual_item, expected_item in zip(actual, expected)
        )
    return actual == expected
