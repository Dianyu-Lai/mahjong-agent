from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class ReviewError(RuntimeError):
    """Raised when recording review artifacts cannot be loaded or parsed."""


@dataclass(frozen=True, slots=True)
class ReviewIssue:
    code: str
    message: str
    severity: str = "warning"
    sequence: int | None = None

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "code": self.code,
            "message": self.message,
            "severity": self.severity,
        }
        if self.sequence is not None:
            data["sequence"] = self.sequence
        return data


@dataclass(frozen=True, slots=True)
class RecordingArtifacts:
    path: Path
    manifest: dict[str, Any]
    events: list[dict[str, Any]]
    steps: list[dict[str, Any]]


@dataclass(frozen=True, slots=True)
class ReviewStepSummary:
    sequence: int
    event_type: str | None
    event_action: dict[str, Any] | None
    actor: int | None
    shanten: int | None
    waits: list[dict[str, Any]]
    ukeire_total: int | None
    discard_option_count: int
    discard_options: list[dict[str, Any]]
    discard_option_keys: list[dict[str, Any]]
    recommendation: dict[str, Any] | None
    recommendation_shape_match: dict[str, Any] | None
    engine_validation_status: str | None
    issues: list[ReviewIssue] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "sequence": self.sequence,
            "event_type": self.event_type,
            "event_action": self.event_action,
            "actor": self.actor,
            "shanten": self.shanten,
            "waits": list(self.waits),
            "ukeire_total": self.ukeire_total,
            "discard_option_count": self.discard_option_count,
            "discard_options": list(self.discard_options),
            "discard_option_keys": list(self.discard_option_keys),
            "recommendation": self.recommendation,
            "recommendation_shape_match": self.recommendation_shape_match,
            "engine_validation_status": self.engine_validation_status,
            "issues": [issue.to_dict() for issue in self.issues],
        }


@dataclass(frozen=True, slots=True)
class ShantenSummary:
    first: int | None = None
    last: int | None = None
    min: int | None = None
    max: int | None = None
    changes: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "first": self.first,
            "last": self.last,
            "min": self.min,
            "max": self.max,
            "changes": list(self.changes),
        }


@dataclass(frozen=True, slots=True)
class WaitsSummary:
    latest: list[dict[str, Any]] = field(default_factory=list)
    first_tenpai_step: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "latest": list(self.latest),
            "first_tenpai_step": self.first_tenpai_step,
        }


@dataclass(frozen=True, slots=True)
class UkeireSummary:
    latest_total: int | None = None
    max_total: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "latest_total": self.latest_total,
            "max_total": self.max_total,
        }


@dataclass(frozen=True, slots=True)
class DiscardOptionsSummary:
    draw_phase_step_count: int = 0
    latest_sequence: int | None = None
    latest_option_count: int = 0
    latest_top_options: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "draw_phase_step_count": self.draw_phase_step_count,
            "latest_sequence": self.latest_sequence,
            "latest_option_count": self.latest_option_count,
            "latest_top_options": list(self.latest_top_options),
        }


@dataclass(frozen=True, slots=True)
class ShapeMatchSummary:
    evaluated_count: int = 0
    exact_count: int = 0
    kind_count: int = 0
    unmatched_count: int = 0
    not_available_count: int = 0
    not_applicable_count: int = 0
    latest: dict[str, Any] | None = None
    latest_evaluated: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "evaluated_count": self.evaluated_count,
            "exact_count": self.exact_count,
            "kind_count": self.kind_count,
            "unmatched_count": self.unmatched_count,
            "not_available_count": self.not_available_count,
            "not_applicable_count": self.not_applicable_count,
            "latest": self.latest,
            "latest_evaluated": self.latest_evaluated,
        }


@dataclass(frozen=True, slots=True)
class ActualActionsSummary:
    discard_count: int = 0
    latest: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "discard_count": self.discard_count,
            "latest": self.latest,
        }


@dataclass(frozen=True, slots=True)
class EngineDecisionSummary:
    usable_count: int = 0
    invalid_count: int = 0
    unsupported_count: int = 0
    unavailable_count: int = 0
    error_count: int = 0
    not_applicable_count: int = 0
    latest_recommendation: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "usable_count": self.usable_count,
            "invalid_count": self.invalid_count,
            "unsupported_count": self.unsupported_count,
            "unavailable_count": self.unavailable_count,
            "error_count": self.error_count,
            "not_applicable_count": self.not_applicable_count,
            "latest_recommendation": self.latest_recommendation,
        }


@dataclass(frozen=True, slots=True)
class RecordingReviewReport:
    recording_id: str | None
    session_id: str | None
    actor: int | None
    schema_version: int | None
    event_count: int
    step_count: int
    engine: dict[str, Any]
    shanten: ShantenSummary
    waits: WaitsSummary
    ukeire: UkeireSummary
    discard_options: DiscardOptionsSummary
    recommendation_shape: ShapeMatchSummary
    actual_actions: ActualActionsSummary
    engine_decisions: EngineDecisionSummary
    steps: list[ReviewStepSummary]
    issues: list[ReviewIssue] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "recording_id": self.recording_id,
            "session_id": self.session_id,
            "actor": self.actor,
            "schema_version": self.schema_version,
            "event_count": self.event_count,
            "step_count": self.step_count,
            "engine": dict(self.engine),
            "shanten": self.shanten.to_dict(),
            "waits": self.waits.to_dict(),
            "ukeire": self.ukeire.to_dict(),
            "discard_options": self.discard_options.to_dict(),
            "recommendation_shape": self.recommendation_shape.to_dict(),
            "actual_actions": self.actual_actions.to_dict(),
            "engine_decisions": self.engine_decisions.to_dict(),
            "steps": [step.to_dict() for step in self.steps],
            "issues": [issue.to_dict() for issue in self.issues],
        }


@dataclass(frozen=True, slots=True)
class RegressionCheckResult:
    passed: bool
    recording_id: str | None
    event_count: int
    recorded_step_count: int
    replayed_event_count: int
    replayed_step_count: int
    final_recorded_shanten: int | None = None
    final_replayed_shanten: int | None = None
    final_recorded_actor_hand: list[str] | None = None
    final_replayed_actor_hand: list[str] | None = None
    issues: list[ReviewIssue] = field(default_factory=list)
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "recording_id": self.recording_id,
            "event_count": self.event_count,
            "recorded_step_count": self.recorded_step_count,
            "replayed_event_count": self.replayed_event_count,
            "replayed_step_count": self.replayed_step_count,
            "final_recorded_shanten": self.final_recorded_shanten,
            "final_replayed_shanten": self.final_replayed_shanten,
            "final_recorded_actor_hand": self.final_recorded_actor_hand,
            "final_replayed_actor_hand": self.final_replayed_actor_hand,
            "issues": [issue.to_dict() for issue in self.issues],
            "error": self.error,
        }


@dataclass(frozen=True, slots=True)
class ReviewDiffItem:
    severity: str
    path: str
    baseline: Any
    candidate: Any
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "severity": self.severity,
            "path": self.path,
            "baseline": self.baseline,
            "candidate": self.candidate,
            "message": self.message,
        }


@dataclass(frozen=True, slots=True)
class ReviewDiffReport:
    ok: bool
    changed: bool
    breaking_change_count: int
    warning_count: int
    info_count: int
    diffs: list[ReviewDiffItem] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "changed": self.changed,
            "breaking_change_count": self.breaking_change_count,
            "warning_count": self.warning_count,
            "info_count": self.info_count,
            "diffs": [diff.to_dict() for diff in self.diffs],
        }


@dataclass(frozen=True, slots=True)
class GoldenCaseResult:
    name: str
    ok: bool
    event_count: int | None
    step_count: int | None
    review_ok: bool
    regression_ok: bool
    diff_ok: bool | None
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "ok": self.ok,
            "event_count": self.event_count,
            "step_count": self.step_count,
            "review_ok": self.review_ok,
            "regression_ok": self.regression_ok,
            "diff_ok": self.diff_ok,
            "errors": list(self.errors),
        }


@dataclass(frozen=True, slots=True)
class GoldenSuiteReport:
    ok: bool
    case_count: int
    passed_count: int
    failed_count: int
    cases: list[GoldenCaseResult] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "case_count": self.case_count,
            "passed_count": self.passed_count,
            "failed_count": self.failed_count,
            "cases": [case.to_dict() for case in self.cases],
        }
