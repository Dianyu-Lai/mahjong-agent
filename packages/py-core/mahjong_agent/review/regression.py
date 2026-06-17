from __future__ import annotations

from pathlib import Path
from typing import Any

from mahjong_agent.agent.realtime_agent import RealtimeAgent
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.review.models import RegressionCheckResult, ReviewError, ReviewIssue
from mahjong_agent.review.recording_review import (
    load_recording_artifacts,
    summarize_recording_artifacts,
)
from mahjong_agent.services.session_service import (
    MahjongSession,
    session_step_result_to_dict,
)


def run_recording_regression(path: str | Path) -> RegressionCheckResult:
    try:
        artifacts = load_recording_artifacts(path)
    except ReviewError as exc:
        return RegressionCheckResult(
            passed=False,
            recording_id=None,
            event_count=0,
            recorded_step_count=0,
            replayed_event_count=0,
            replayed_step_count=0,
            issues=[
                ReviewIssue(
                    code="recording_load_failed",
                    message=str(exc),
                    severity="error",
                )
            ],
            error=str(exc),
        )

    manifest = artifacts.manifest
    report = summarize_recording_artifacts(artifacts)
    actor = report.actor if report.actor is not None else 0
    replayed_results: list[dict[str, Any]] = []
    issues: list[ReviewIssue] = []
    error = None

    session = MahjongSession(actor=actor, agent=RealtimeAgent(engine=None))
    try:
        for index, raw in enumerate(artifacts.events, start=1):
            try:
                result = session.apply_event(MjaiEvent.from_dict(raw))
            except Exception as exc:  # defensive conversion boundary
                issues.append(
                    ReviewIssue(
                        code="replay_event_failed",
                        message=f"Failed to replay event {index}: {exc}",
                        severity="error",
                    )
                )
                error = str(exc)
                break
            replayed_results.append(session_step_result_to_dict(result))
            if result.analysis_error is not None:
                issues.append(
                    ReviewIssue(
                        code="replay_analysis_error",
                        message=result.analysis_error,
                        severity="error",
                        sequence=index,
                    )
                )
    finally:
        session.close()

    final_replayed_shanten = _final_replayed_shanten(replayed_results)
    final_recorded_shanten = report.shanten.last
    final_recorded_hand = _final_recorded_actor_hand(artifacts.steps, actor)
    final_replayed_hand = _actor_hand_from_snapshot(session.snapshot(), actor)

    if len(replayed_results) != len(artifacts.events):
        issues.append(
            ReviewIssue(
                code="replayed_event_count_mismatch",
                message=(
                    f"Replayed {len(replayed_results)} of "
                    f"{len(artifacts.events)} events."
                ),
                severity="error",
            )
        )
    if len(replayed_results) != len(artifacts.steps):
        issues.append(
            ReviewIssue(
                code="replayed_step_count_mismatch",
                message=(
                    f"Replay produced {len(replayed_results)} steps but "
                    f"recording contains {len(artifacts.steps)} steps."
                ),
                severity="error",
            )
        )
    if (
        final_recorded_shanten is not None
        and final_replayed_shanten is not None
        and final_recorded_shanten != final_replayed_shanten
    ):
        issues.append(
            ReviewIssue(
                code="final_shanten_mismatch",
                message=(
                    f"Recorded final shanten {final_recorded_shanten} differs "
                    f"from replayed final shanten {final_replayed_shanten}."
                ),
                severity="error",
            )
        )
    if (
        final_recorded_hand is not None
        and final_replayed_hand is not None
        and final_recorded_hand != final_replayed_hand
    ):
        issues.append(
            ReviewIssue(
                code="final_actor_hand_mismatch",
                message="Recorded final actor hand differs from replayed final actor hand.",
                severity="error",
            )
        )

    passed = not any(issue.severity == "error" for issue in issues)
    return RegressionCheckResult(
        passed=passed,
        recording_id=_optional_str(manifest.get("recording_id")),
        event_count=len(artifacts.events),
        recorded_step_count=len(artifacts.steps),
        replayed_event_count=len(replayed_results),
        replayed_step_count=len(replayed_results),
        final_recorded_shanten=final_recorded_shanten,
        final_replayed_shanten=final_replayed_shanten,
        final_recorded_actor_hand=final_recorded_hand,
        final_replayed_actor_hand=final_replayed_hand,
        issues=issues,
        error=error,
    )


def _final_replayed_shanten(results: list[dict[str, Any]]) -> int | None:
    for result in reversed(results):
        analysis = result.get("agent_analysis")
        if not isinstance(analysis, dict):
            continue
        rule_analysis = analysis.get("rule_analysis")
        if not isinstance(rule_analysis, dict):
            continue
        shanten = rule_analysis.get("shanten")
        if isinstance(shanten, dict):
            value = _optional_int(shanten.get("best"))
            if value is not None:
                return value
    return None


def _final_recorded_actor_hand(
    steps: list[dict[str, Any]],
    actor: int,
) -> list[str] | None:
    for step in reversed(steps):
        view = step.get("view")
        if not isinstance(view, dict):
            continue
        table = view.get("table")
        if not isinstance(table, dict):
            continue
        players = table.get("players")
        if not isinstance(players, list) or not 0 <= actor < len(players):
            continue
        player = players[actor]
        if not isinstance(player, dict):
            continue
        hand = player.get("hand")
        if isinstance(hand, list) and all(isinstance(tile, str) for tile in hand):
            return list(hand)
    return None


def _actor_hand_from_snapshot(snapshot: dict[str, Any], actor: int) -> list[str] | None:
    table = snapshot.get("table")
    if not isinstance(table, dict):
        return None
    players = table.get("players")
    if not isinstance(players, list) or not 0 <= actor < len(players):
        return None
    player = players[actor]
    if not isinstance(player, dict):
        return None
    hand = player.get("hand")
    if isinstance(hand, list) and all(isinstance(tile, str) for tile in hand):
        return list(hand)
    return None


def _optional_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _optional_str(value: Any) -> str | None:
    return value if isinstance(value, str) else None
