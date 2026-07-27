import json
import shutil
from pathlib import Path

import pytest

from mahjong_agent.review import ReviewError
from mahjong_agent.review.qa import (
    DEFAULT_GOLDEN_FIXTURES_DIR,
    discover_golden_cases,
    normalize_review_report_for_snapshot,
    _matches_expected_subset,
    run_golden_case,
    run_golden_suite,
)
from mahjong_agent.review.review_cli import main as review_cli_main


def test_golden_suite_discovery_finds_expected_cases() -> None:
    cases = discover_golden_cases()

    names = {case.name for case in cases}

    assert {"basic_draw_discard", "red_five_equivalence", "reach_and_dora"} <= names


def test_running_golden_suite_returns_structured_json(tmp_path: Path) -> None:
    report = run_golden_suite(work_dir=tmp_path).to_dict()

    assert report["case_count"] >= 3
    assert set(report) == {
        "ok",
        "case_count",
        "passed_count",
        "failed_count",
        "cases",
    }
    assert all("name" in case and "errors" in case for case in report["cases"])


def test_all_included_valid_golden_cases_pass(tmp_path: Path) -> None:
    report = run_golden_suite(work_dir=tmp_path).to_dict()

    assert report["ok"] is True
    assert report["failed_count"] == 0
    assert report["passed_count"] == report["case_count"]


def test_invalid_golden_case_is_reported_without_crashing(tmp_path: Path) -> None:
    case_dir = tmp_path / "invalid_case"
    case_dir.mkdir()
    (case_dir / "metadata.json").write_text('{"actor": 0}\n', encoding="utf-8")
    (case_dir / "events.jsonl").write_text("{not-json\n", encoding="utf-8")

    report = run_golden_suite(fixtures_dir=tmp_path, work_dir=tmp_path / "out").to_dict()

    assert report["ok"] is False
    assert report["failed_count"] == 1
    assert report["cases"][0]["ok"] is False
    assert report["cases"][0]["errors"]


def test_qa_golden_cli_pretty_outputs_json(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert review_cli_main(
        ["qa-golden", "--fixtures", str(DEFAULT_GOLDEN_FIXTURES_DIR), "--pretty"]
    ) == 0

    output = capsys.readouterr().out

    assert "\n  " in output
    assert json.loads(output)["ok"] is True


def test_snapshot_normalization_ignores_unstable_fields() -> None:
    base = {
        "recording_id": "a",
        "session_id": "s1",
        "created_at": "now",
        "actor": 0,
        "event_count": 1,
        "step_count": 1,
        "issues": [],
        "engine_decisions": {
            "usable_count": 1,
            "invalid_count": 0,
            "unsupported_count": 0,
            "unavailable_count": 0,
            "error_count": 0,
            "not_applicable_count": 0,
            "latest_recommendation": {"tile": "1m"},
        },
        "shanten": {"first": 1, "last": 1, "min": 1, "max": 1, "changes": []},
        "waits": {"latest": [], "first_tenpai_step": None},
        "ukeire": {"latest_total": 12, "max_total": 12},
    }
    changed = dict(base)
    changed["recording_id"] = "b"
    changed["session_id"] = "s2"
    changed["created_at"] = "later"

    assert normalize_review_report_for_snapshot(base) == normalize_review_report_for_snapshot(
        changed
    )


def test_self_diff_of_golden_recording_is_ok(tmp_path: Path) -> None:
    case = next(
        case for case in discover_golden_cases() if case.name == "basic_draw_discard"
    )

    result = run_golden_case(case, tmp_path).to_dict()

    assert result["ok"] is True
    assert result["diff_ok"] is True


def test_missing_golden_fixture_directory_returns_clear_error(tmp_path: Path) -> None:
    with pytest.raises(ReviewError, match="Golden fixture directory does not exist"):
        discover_golden_cases(tmp_path / "missing")


def test_expected_subset_recurses_through_ordered_list_items() -> None:
    actual = [{"sequence": 1, "status": "exact", "new_field": "additive"}]
    expected = [{"sequence": 1, "status": "exact"}]

    assert _matches_expected_subset(actual, expected) is True
    assert _matches_expected_subset(actual, [{"sequence": 2}]) is False
    assert _matches_expected_subset(actual, []) is False


def test_mutated_decision_pipeline_snapshot_fails_golden_case(tmp_path: Path) -> None:
    source = next(
        case for case in discover_golden_cases() if case.name == "red_five_equivalence"
    )
    fixture_root = tmp_path / "fixtures"
    copied = fixture_root / source.name
    shutil.copytree(source.path, copied)
    snapshot_path = copied / "expected" / "decision_points_snapshot.json"
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    snapshot["summary"]["actual_shape_kind_count"] = 0
    snapshot_path.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    case = discover_golden_cases(fixture_root)[0]

    result = run_golden_case(case, tmp_path / "out").to_dict()

    assert result["ok"] is False
    assert result["review_ok"] is True
    assert result["regression_ok"] is True
    assert any("decision-points snapshot mismatch" in error for error in result["errors"])
