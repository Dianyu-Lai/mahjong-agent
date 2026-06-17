"""Recording review and replay regression helpers."""

from mahjong_agent.review.models import (
    EngineDecisionSummary,
    GoldenCaseResult,
    GoldenSuiteReport,
    RecordingArtifacts,
    RecordingReviewReport,
    RegressionCheckResult,
    ReviewDiffItem,
    ReviewDiffReport,
    ReviewError,
    ReviewIssue,
    ReviewStepSummary,
    ShantenSummary,
    UkeireSummary,
    WaitsSummary,
)
from mahjong_agent.review.recording_review import (
    generate_recording_review,
    load_recording_artifacts,
)
from mahjong_agent.review.regression import run_recording_regression
from mahjong_agent.review.diff import (
    diff_recording_dirs,
    diff_review_report_files,
    diff_review_reports,
)
from mahjong_agent.review.qa import (
    discover_golden_cases,
    normalize_regression_report_for_snapshot,
    normalize_review_report_for_snapshot,
    run_golden_suite,
)
from mahjong_agent.review.engine_snapshot import (
    DEFAULT_ENGINE_SNAPSHOT_FIXTURES_DIR,
    normalize_engine_decision_snapshot,
    normalize_engine_result_snapshot,
    normalize_engine_snapshot_fixture_input,
    normalize_recording_engine_snapshots,
    run_engine_snapshot_fixture_suite,
)

__all__ = [
    "EngineDecisionSummary",
    "GoldenCaseResult",
    "GoldenSuiteReport",
    "RecordingArtifacts",
    "RecordingReviewReport",
    "RegressionCheckResult",
    "ReviewDiffItem",
    "ReviewDiffReport",
    "ReviewError",
    "ReviewIssue",
    "ReviewStepSummary",
    "ShantenSummary",
    "UkeireSummary",
    "WaitsSummary",
    "DEFAULT_ENGINE_SNAPSHOT_FIXTURES_DIR",
    "generate_recording_review",
    "load_recording_artifacts",
    "run_recording_regression",
    "diff_recording_dirs",
    "diff_review_report_files",
    "diff_review_reports",
    "discover_golden_cases",
    "normalize_regression_report_for_snapshot",
    "normalize_review_report_for_snapshot",
    "run_golden_suite",
    "normalize_engine_decision_snapshot",
    "normalize_engine_result_snapshot",
    "normalize_engine_snapshot_fixture_input",
    "normalize_recording_engine_snapshots",
    "run_engine_snapshot_fixture_suite",
]
