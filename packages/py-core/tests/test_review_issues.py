from __future__ import annotations

from pathlib import Path

import pytest

from mahjong_agent.api.session_manager import SessionManager
from mahjong_agent.review import (
    collect_diff_issues,
    collect_engine_diagnostic_issues,
    collect_engine_snapshot_qa_issues,
    collect_golden_qa_issues,
    collect_recording_issues,
    collect_regression_issues,
    collect_report_issues,
    collect_review_issues,
    generate_recording_review,
    issue_from_dict,
    issue_to_dict,
    make_issue,
    normalize_issue,
    run_engine_snapshot_fixture_suite,
    run_golden_suite,
    run_review_issue_fixture_suite,
    summarize_issues,
)
from mahjong_agent.review.diff import diff_recording_dirs
from mahjong_agent.review.regression import run_recording_regression


def start_event() -> dict:
    return {
        "type": "start_kyoku",
        "bakaze": "E",
        "kyoku": 1,
        "honba": 0,
        "kyotaku": 0,
        "oya": 0,
        "scores": [25000, 25000, 25000, 25000],
        "tehais": [["4m", "5m", "1p", "2p"], [], [], []],
        "dora_marker": "4m",
    }


def create_recording(tmp_path: Path) -> Path:
    manager = SessionManager()
    session_id = manager.create_session(
        actor=0,
        engine="mock",
        recording={"enabled": True, "directory": str(tmp_path)},
    )
    try:
        manager.apply_raw_event(session_id, start_event())
        return Path(manager.recording_info(session_id)["path"])
    finally:
        manager.delete_session(session_id)


def test_issue_serialization_is_stable_and_json_compatible() -> None:
    issue = make_issue(
        severity="warning",
        category="engine",
        code="engine.warning",
        message="Engine warning.",
        details={"b": 2, "a": {"path": "C:\\tmp\\x", "pid": 123}},
        source={"name": "diagnostics", "component": "engine"},
        location={"step_index": 2, "actor": 0},
    )

    data = issue_to_dict(issue)

    assert list(data) == [
        "category",
        "code",
        "details",
        "location",
        "message",
        "severity",
        "source",
    ]
    assert data["details"]["a"]["path"] == "C:/tmp/x"
    assert data["details"]["a"]["pid"] == "<pid>"
    assert issue_to_dict(issue_from_dict(data)) == data


def test_issue_validation_rejects_invalid_values() -> None:
    with pytest.raises(ValueError):
        make_issue(
            severity="bad",
            category="engine",
            code="engine.warning",
            message="bad",
        )
    with pytest.raises(ValueError):
        make_issue(
            severity="warning",
            category="bad",
            code="engine.warning",
            message="bad",
        )
    with pytest.raises(ValueError):
        make_issue(
            severity="warning",
            category="engine",
            code="not stable",
            message="bad",
        )


def test_normalize_issue_falls_back_for_unknown_shapes() -> None:
    data = normalize_issue({"severity": "bad", "message": "C:\\tmp\\x pid=42"})

    assert data["code"] == "unknown.issue"
    assert data["message"] == "C:/tmp/x pid=<pid>"


def test_engine_diagnostics_mapping() -> None:
    assert collect_engine_diagnostic_issues({"diagnostics": {"status": "ok"}}) == []

    warning = collect_engine_diagnostic_issues(
        {
            "decision": {"engine_name": "mortal-subprocess"},
            "diagnostics": {
                "status": "warning",
                "warnings": ["candidate ignored"],
            },
        }
    )
    invalid = collect_engine_diagnostic_issues(
        {
            "diagnostics": {
                "status": "invalid_response",
                "errors": ["bad response"],
            }
        }
    )
    malformed = collect_engine_diagnostic_issues(
        {
            "diagnostics": {
                "status": "engine_error",
                "errors": ["response was not valid JSON"],
            }
        }
    )

    assert issue_to_dict(warning[0])["code"] == "engine.warning"
    assert issue_to_dict(warning[0])["severity"] == "warning"
    assert issue_to_dict(invalid[0])["code"] == "engine.invalid_response"
    assert issue_to_dict(malformed[0])["code"] == "engine.malformed_json"


def test_collectors_map_review_regression_and_diff_issues() -> None:
    review_issues = collect_review_issues(
        {
            "issues": [
                {
                    "code": "manifest_event_count_mismatch",
                    "message": "count mismatch",
                    "severity": "warning",
                }
            ]
        }
    )
    regression_issues = collect_regression_issues(
        {
            "passed": False,
            "issues": [
                {
                    "code": "replayed_step_count_mismatch",
                    "message": "step mismatch",
                    "severity": "error",
                }
            ],
        }
    )
    diff_issues = collect_diff_issues(
        {
            "diffs": [
                {
                    "severity": "breaking",
                    "path": "engine_decisions.invalid_count",
                    "baseline": 0,
                    "candidate": 1,
                    "message": "Engine invalid_count increased.",
                }
            ]
        }
    )

    assert issue_to_dict(review_issues[0])["code"] == "recording.manifest_count_mismatch"
    assert issue_to_dict(regression_issues[0])["code"] == "regression.step_mismatch"
    assert issue_to_dict(diff_issues[0])["code"] == "diff.engine_invalid_increased"
    assert issue_to_dict(diff_issues[0])["severity"] == "error"


def test_collect_recording_issues_and_backward_compatibility(tmp_path: Path) -> None:
    recording_dir = create_recording(tmp_path)

    review = generate_recording_review(recording_dir).to_dict()
    regression = run_recording_regression(recording_dir).to_dict()
    diff = diff_recording_dirs(recording_dir, recording_dir).to_dict()
    issues = collect_recording_issues(recording_dir)

    assert issues == []
    assert "issues" in review
    assert "structured_issues" not in review
    assert regression["passed"] is True
    assert diff["ok"] is True


def test_missing_recording_maps_to_structured_issue(tmp_path: Path) -> None:
    issues = collect_recording_issues(tmp_path / "missing")
    data = issue_to_dict(issues[0])

    assert data["code"] == "recording.malformed_artifact"
    assert data["severity"] == "error"


def test_report_and_qa_issue_collection() -> None:
    report = {
        "engine_snapshot_qa": {
            "cases": [
                {
                    "name": "snapshot_case",
                    "ok": False,
                    "errors": ["engine snapshot mismatch for snapshot_case"],
                }
            ]
        },
        "golden_qa": {
            "cases": [
                {
                    "name": "invalid_case",
                    "ok": False,
                    "errors": ["bad fixture"],
                }
            ]
        },
    }

    issues = collect_report_issues(report)
    codes = [issue_to_dict(issue)["code"] for issue in issues]

    assert "snapshot.changed" in codes
    assert "fixture.invalid_case" in codes
    assert collect_engine_snapshot_qa_issues(report["engine_snapshot_qa"])
    assert collect_golden_qa_issues(report["golden_qa"])


def test_review_issue_fixture_suite_passes() -> None:
    result = run_review_issue_fixture_suite()

    assert result["ok"] is True
    assert result["failed_count"] == 0
    assert result["case_count"] >= 6


def test_golden_and_engine_snapshot_qa_unchanged(tmp_path: Path) -> None:
    golden = run_golden_suite(work_dir=tmp_path / "golden").to_dict()
    snapshots = run_engine_snapshot_fixture_suite()

    assert golden["ok"] is True
    assert snapshots["ok"] is True


def test_summarize_issues_counts_severities() -> None:
    issues = [
        make_issue(
            severity="info",
            category="review",
            code="review.unexpected_step",
            message="info",
        ),
        make_issue(
            severity="error",
            category="engine",
            code="engine.invalid_response",
            message="error",
        ),
    ]

    summary = summarize_issues(issues)

    assert summary["ok"] is False
    assert summary["info_count"] == 1
    assert summary["error_count"] == 1
