from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import uuid4

from mahjong_agent.agent.realtime_agent import RealtimeAgent
from mahjong_agent.engines.mortal_runtime import (
    MortalRuntimeConfig,
    run_mortal_runtime_preflight,
)
from mahjong_agent.engines.mortal_subprocess import MortalSubprocessEngine
from mahjong_agent.recording import SessionRecorder
from mahjong_agent.review.diff import diff_recording_dirs
from mahjong_agent.review.engine_snapshot import normalize_recording_engine_snapshots
from mahjong_agent.review.issues import (
    ReviewIssue,
    collect_recording_issues,
    issue_to_dict,
    make_issue,
    summarize_issues,
)
from mahjong_agent.review.recording_review import generate_recording_review
from mahjong_agent.review.regression import run_recording_regression
from mahjong_agent.services.session_service import (
    MahjongSession,
    session_step_result_to_dict,
)
from mahjong_agent.sources.replay_source import ReplayEventSource
from mahjong_agent.view.session_view import session_step_result_to_view


@dataclass(frozen=True, slots=True)
class MortalRuntimeRecordingReviewResult:
    ok: bool
    preflight: dict[str, Any]
    replay_path: str
    recording_root: str
    recording: dict[str, Any] | None = None
    review: dict[str, Any] | None = None
    regression: dict[str, Any] | None = None
    engine_snapshots: dict[str, Any] | None = None
    self_diff: dict[str, Any] | None = None
    events_applied: int = 0
    analysis_errors: list[str] = field(default_factory=list)
    issues: list[ReviewIssue] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        issue_summary = summarize_issues(self.issues, ok=self.ok)
        return {
            "analysis_errors": list(self.analysis_errors),
            "engine_snapshots": self.engine_snapshots,
            "events_applied": self.events_applied,
            "issues": [issue_to_dict(issue) for issue in self.issues],
            "issues_summary": issue_summary,
            "ok": self.ok,
            "preflight": self.preflight,
            "recording": self.recording,
            "recording_root": self.recording_root,
            "regression": self.regression,
            "replay_path": _path_text(self.replay_path),
            "review": self.review,
            "self_diff": self.self_diff,
        }


def run_mortal_runtime_recording_review(
    config: MortalRuntimeConfig,
    *,
    replay_path: str | Path,
    recording_root: str | Path,
    actor: int = 0,
    allow_external: bool | None = None,
) -> MortalRuntimeRecordingReviewResult:
    preflight = run_mortal_runtime_preflight(config, allow_external=allow_external)
    preflight_data = preflight.to_dict()
    replay_text = str(replay_path)
    recording_root_text = str(recording_root)
    if not preflight.ok:
        return MortalRuntimeRecordingReviewResult(
            ok=False,
            preflight=preflight_data,
            replay_path=replay_text,
            recording_root=recording_root_text,
            issues=list(preflight.issues),
        )

    session_id = f"mortal-runtime-recording-{uuid4()}"
    engine = MortalSubprocessEngine(config.to_subprocess_config())
    session = MahjongSession(actor=actor, agent=RealtimeAgent(engine=engine))
    recorder = SessionRecorder(
        session_id=session_id,
        actor=actor,
        engine=_recording_engine_info(config),
        directory=recording_root,
    )
    events_applied = 0
    analysis_errors: list[str] = []
    runtime_issues: list[ReviewIssue] = []
    try:
        try:
            for event in ReplayEventSource(replay_path).events():
                result = session.apply_event(event)
                result_dict = session_step_result_to_dict(result)
                view = session_step_result_to_view(result, table=session.table)
                raw = dict(event.raw) if event.raw else {"type": event.type}
                recorder.record_step(event=raw, result=result_dict, view=view)
                events_applied += 1
                if result.analysis_error is not None:
                    analysis_errors.append(result.analysis_error)
                    runtime_issues.append(
                        make_issue(
                            severity="error",
                            category="replay",
                            code="replay.state_error",
                            message=result.analysis_error,
                            source={
                                "component": "review",
                                "name": "mortal-runtime-recording",
                            },
                            location={"event_index": events_applied},
                        )
                    )
        except Exception as exc:
            runtime_issues.append(
                make_issue(
                    severity="error",
                    category="replay",
                    code="replay.event_error",
                    message=f"Failed to replay runtime recording event: {exc}",
                    details={"replay_path": str(replay_path)},
                    source={"component": "review", "name": "mortal-runtime-recording"},
                    location={"event_index": events_applied + 1},
                )
            )
    finally:
        recording_info = recorder.finalize()
        session.close()

    recording_dir = Path(recording_info["path"])
    review = generate_recording_review(recording_dir).to_dict()
    regression = run_recording_regression(recording_dir).to_dict()
    engine_snapshots = normalize_recording_engine_snapshots(recording_dir)
    self_diff = diff_recording_dirs(recording_dir, recording_dir).to_dict()
    issues = list(runtime_issues)
    issues.extend(collect_recording_issues(recording_dir))
    ok = (
        not any(issue.severity == "error" for issue in issues)
        and bool(regression.get("passed"))
        and bool(self_diff.get("ok"))
    )
    return MortalRuntimeRecordingReviewResult(
        ok=ok,
        preflight=preflight_data,
        replay_path=replay_text,
        recording_root=recording_root_text,
        recording=recording_info,
        review=review,
        regression=regression,
        engine_snapshots=engine_snapshots,
        self_diff=self_diff,
        events_applied=events_applied,
        analysis_errors=analysis_errors,
        issues=issues,
    )


def _recording_engine_info(config: MortalRuntimeConfig) -> dict[str, Any]:
    return {
        "kind": "mortal_subprocess",
        "configured": bool(config.command),
        "timeout_seconds": config.timeout_s,
        "lifecycle": "jsonl",
        "status": "runtime_recording",
    }


def _path_text(value: str) -> str:
    return value.replace("\\", "/")
