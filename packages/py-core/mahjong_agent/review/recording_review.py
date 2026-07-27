from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mahjong_agent.protocol.tiles import Tile

from mahjong_agent.review.models import (
    ActualActionsSummary,
    DiscardOptionsSummary,
    EngineDecisionSummary,
    RecordingArtifacts,
    RecordingReviewReport,
    ReviewError,
    ReviewIssue,
    ReviewStepSummary,
    ShapeMatchSummary,
    ShantenSummary,
    UkeireSummary,
    WaitsSummary,
)
from mahjong_agent.review.shape_match import match_recommendation_to_shape_options

REQUIRED_FILES = ("manifest.json", "events.jsonl", "steps.jsonl")
VALIDATION_STATUSES = {
    "valid",
    "not_applicable",
    "unsupported",
    "illegal",
    "engine_error",
    "unavailable",
}
MAX_REVIEW_DISCARD_OPTIONS = 8


def load_recording_artifacts(path: str | Path) -> RecordingArtifacts:
    recording_dir = Path(path)
    if not recording_dir.exists():
        raise ReviewError(f"Recording directory does not exist: {recording_dir}")
    if not recording_dir.is_dir():
        raise ReviewError(f"Recording path is not a directory: {recording_dir}")

    for filename in REQUIRED_FILES:
        if not (recording_dir / filename).exists():
            raise ReviewError(f"Missing required recording artifact: {filename}")

    manifest = _read_json_object(recording_dir / "manifest.json")
    events = _read_jsonl_objects(recording_dir / "events.jsonl")
    steps = _read_jsonl_objects(recording_dir / "steps.jsonl")
    return RecordingArtifacts(
        path=recording_dir,
        manifest=manifest,
        events=events,
        steps=steps,
    )


def generate_recording_review(path: str | Path) -> RecordingReviewReport:
    artifacts = load_recording_artifacts(path)
    return summarize_recording_artifacts(artifacts)


def summarize_recording_artifacts(
    artifacts: RecordingArtifacts,
) -> RecordingReviewReport:
    manifest = artifacts.manifest
    issues = _manifest_issues(manifest, len(artifacts.events), len(artifacts.steps))
    engine = manifest.get("engine") if isinstance(manifest.get("engine"), dict) else {}
    engine_configured = bool(engine and engine.get("kind") != "none")

    step_summaries = [
        _step_summary(index, step, engine_configured=engine_configured)
        for index, step in enumerate(artifacts.steps, start=1)
    ]
    for step_summary in step_summaries:
        issues.extend(step_summary.issues)

    return RecordingReviewReport(
        recording_id=_optional_str(manifest.get("recording_id")),
        session_id=_optional_str(manifest.get("session_id")),
        actor=_optional_int(manifest.get("actor")),
        schema_version=_optional_int(manifest.get("schema_version")),
        event_count=len(artifacts.events),
        step_count=len(artifacts.steps),
        engine=engine,
        shanten=_shanten_summary(step_summaries),
        waits=_waits_summary(step_summaries),
        ukeire=_ukeire_summary(step_summaries),
        discard_options=_discard_options_summary(step_summaries),
        recommendation_shape=_shape_match_summary(step_summaries),
        actual_actions=_actual_actions_summary(step_summaries),
        engine_decisions=_engine_decision_summary(step_summaries),
        steps=step_summaries,
        issues=issues,
    )


def _read_json_object(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ReviewError(f"Failed to read {path.name}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ReviewError(f"Malformed {path.name}: {exc}") from exc
    if not isinstance(data, dict):
        raise ReviewError(f"{path.name} must contain a JSON object.")
    return data


def _read_jsonl_objects(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    try:
        handle = path.open("r", encoding="utf-8")
    except OSError as exc:
        raise ReviewError(f"Failed to read {path.name}: {exc}") from exc
    with handle:
        for line_number, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                data = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ReviewError(
                    f"Malformed {path.name} line {line_number}: {exc}"
                ) from exc
            if not isinstance(data, dict):
                raise ReviewError(
                    f"{path.name} line {line_number} must contain a JSON object."
                )
            records.append(data)
    return records


def _manifest_issues(
    manifest: dict[str, Any],
    actual_event_count: int,
    actual_step_count: int,
) -> list[ReviewIssue]:
    issues: list[ReviewIssue] = []
    for field in ("recording_id", "session_id", "actor", "schema_version", "engine"):
        if field not in manifest:
            issues.append(
                ReviewIssue(
                    code="manifest_missing_field",
                    message=f"manifest.json is missing field: {field}",
                )
            )

    manifest_event_count = manifest.get("event_count")
    if manifest_event_count != actual_event_count:
        issues.append(
            ReviewIssue(
                code="manifest_event_count_mismatch",
                message=(
                    f"manifest event_count={manifest_event_count!r} "
                    f"but events.jsonl contains {actual_event_count} records."
                ),
            )
        )
    manifest_step_count = manifest.get("step_count")
    if manifest_step_count != actual_step_count:
        issues.append(
            ReviewIssue(
                code="manifest_step_count_mismatch",
                message=(
                    f"manifest step_count={manifest_step_count!r} "
                    f"but steps.jsonl contains {actual_step_count} records."
                ),
            )
        )
    if actual_event_count != actual_step_count:
        issues.append(
            ReviewIssue(
                code="event_step_count_mismatch",
                message=(
                    f"events.jsonl contains {actual_event_count} records but "
                    f"steps.jsonl contains {actual_step_count} records."
                ),
            )
        )
    return issues


def _step_summary(
    index: int,
    step: dict[str, Any],
    *,
    engine_configured: bool,
) -> ReviewStepSummary:
    issues: list[ReviewIssue] = []
    sequence = _optional_int(step.get("sequence")) or index
    event = _dict_or_none(step.get("event"))
    result = _dict_or_none(step.get("result"))
    view = _dict_or_none(step.get("view"))
    if event is None:
        issues.append(_step_issue("missing_event", "Step is missing event.", sequence))
    if result is None:
        issues.append(_step_issue("missing_result", "Step is missing result.", sequence))
    if view is None:
        issues.append(_step_issue("missing_view", "Step is missing view.", sequence))

    analysis = _agent_analysis(result, view)
    rule_analysis = _dict_or_none(analysis.get("rule_analysis")) if analysis else None
    shanten = _extract_shanten(rule_analysis, analysis)
    waits = _extract_waits(rule_analysis, analysis)
    ukeire_total = _extract_ukeire_total(rule_analysis, analysis)
    (
        discard_option_count,
        discard_options,
        invalid_discard_option_count,
        all_discard_options,
        discard_option_keys,
    ) = _extract_discard_options(rule_analysis, analysis)
    recommendation = _dict_or_none(analysis.get("recommended_action")) if analysis else None
    recommendation_shape_match = match_recommendation_to_shape_options(
        recommendation,
        all_discard_options,
    )
    actor = _optional_int(result.get("actor")) if result else None
    if actor is None and event is not None:
        actor = _optional_int(event.get("actor"))
    event_action = _event_action(event, sequence)

    if analysis is not None and rule_analysis is not None and shanten is None:
        issues.append(
            _step_issue(
                "missing_shanten",
                "Step has rule analysis but no shanten.best value.",
                sequence,
            )
        )
    if invalid_discard_option_count:
        issues.append(
            _step_issue(
                "invalid_discard_option",
                (
                    "Step contains "
                    f"{invalid_discard_option_count} malformed discard option(s)."
                ),
                sequence,
            )
        )

    engine_validation = _dict_or_none(step.get("engine_validation"))
    if engine_validation is None and analysis is not None:
        engine_validation = _dict_or_none(analysis.get("engine_validation"))
    status = _optional_str(engine_validation.get("status")) if engine_validation else None
    if status is None and engine_configured and analysis is not None:
        issues.append(
            _step_issue(
                "missing_engine_validation",
                "Step has agent analysis but no engine validation diagnostics.",
                sequence,
            )
        )
    elif status is not None and status not in VALIDATION_STATUSES:
        issues.append(
            _step_issue(
                "unknown_engine_validation_status",
                f"Unknown engine validation status: {status}",
                sequence,
            )
        )
    elif status in {"illegal", "unsupported", "unavailable", "engine_error"}:
        issues.append(
            _step_issue(
                f"engine_validation_{status}",
                f"Engine validation reported status: {status}",
                sequence,
            )
        )

    return ReviewStepSummary(
        sequence=sequence,
        event_type=_optional_str(event.get("type")) if event else None,
        event_action=event_action,
        actor=actor,
        shanten=shanten,
        waits=waits,
        ukeire_total=ukeire_total,
        discard_option_count=discard_option_count,
        discard_options=discard_options,
        discard_option_keys=discard_option_keys,
        recommendation=recommendation,
        recommendation_shape_match=recommendation_shape_match,
        engine_validation_status=status,
        issues=issues,
    )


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


def _extract_shanten(
    rule_analysis: dict[str, Any] | None,
    analysis: dict[str, Any] | None,
) -> int | None:
    if rule_analysis is not None:
        shanten = _dict_or_none(rule_analysis.get("shanten"))
        if shanten is not None:
            value = _optional_int(shanten.get("best"))
            if value is not None:
                return value
    if analysis is not None:
        shanten = _dict_or_none(analysis.get("shanten"))
        if shanten is not None:
            return _optional_int(shanten.get("best"))
    return None


def _extract_waits(
    rule_analysis: dict[str, Any] | None,
    analysis: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    waits = None
    if rule_analysis is not None:
        waits = rule_analysis.get("waits")
    if waits is None and analysis is not None:
        waits = analysis.get("waits")
    if not isinstance(waits, list):
        return []
    return [dict(item) for item in waits if isinstance(item, dict)]


def _extract_ukeire_total(
    rule_analysis: dict[str, Any] | None,
    analysis: dict[str, Any] | None,
) -> int | None:
    if rule_analysis is not None:
        value = _optional_int(rule_analysis.get("total_ukeire"))
        if value is not None:
            return value
    if analysis is not None:
        return _optional_int(analysis.get("total_ukeire"))
    return None


def _event_action(
    event: dict[str, Any] | None,
    sequence: int,
) -> dict[str, Any] | None:
    if event is None or event.get("type") != "dahai":
        return None
    tile = _optional_str(event.get("pai"))
    tile_kind = None
    if tile:
        try:
            tile_kind = Tile.from_mjai(tile).kind_index()
        except ValueError:
            tile_kind = None
    data: dict[str, Any] = {
        "action_type": "dahai",
        "actor": _optional_int(event.get("actor")),
        "tile": tile,
        "tile_kind": tile_kind,
        "sequence": sequence,
        "event_index": sequence - 1,
    }
    if isinstance(event.get("tsumogiri"), bool):
        data["tsumogiri"] = event["tsumogiri"]
    return {key: value for key, value in data.items() if value is not None}


def _extract_discard_options(
    rule_analysis: dict[str, Any] | None,
    analysis: dict[str, Any] | None,
) -> tuple[
    int,
    list[dict[str, Any]],
    int,
    list[dict[str, Any]],
    list[dict[str, Any]],
]:
    raw_options: Any = None
    if rule_analysis is not None:
        raw_options = rule_analysis.get("discard_options")
    if raw_options is None and analysis is not None:
        raw_options = analysis.get("discard_options")
    if raw_options is None:
        return 0, [], 0, [], []
    if not isinstance(raw_options, list):
        return 0, [], 1, [], []

    summaries: list[dict[str, Any]] = []
    invalid_count = 0
    for raw in raw_options:
        if not isinstance(raw, dict):
            invalid_count += 1
            continue
        tile = _optional_str(raw.get("tile"))
        tile_kind = _optional_int(raw.get("tile_kind"))
        resulting_shanten = _optional_int(raw.get("resulting_shanten"))
        total_effective_tiles = _optional_int(raw.get("total_effective_tiles"))
        if not tile or None in (
            tile_kind,
            resulting_shanten,
            total_effective_tiles,
        ):
            invalid_count += 1
            continue
        best_types = raw.get("best_types")
        best_types = (
            sorted(item for item in best_types if isinstance(item, str))
            if isinstance(best_types, list)
            else []
        )
        waits = raw.get("waits")
        ukeire = raw.get("ukeire")
        summaries.append(
            {
                "rank": len(summaries) + 1,
                "tile": tile,
                "tile_kind": tile_kind,
                "resulting_shanten": resulting_shanten,
                "best_types": best_types,
                "total_effective_tiles": total_effective_tiles,
                "wait_count": _mapping_list_count(waits),
                "ukeire_kind_count": _mapping_list_count(ukeire),
            }
        )

    return (
        len(summaries),
        summaries[:MAX_REVIEW_DISCARD_OPTIONS],
        invalid_count,
        summaries,
        [
            {
                "rank": option["rank"],
                "tile": option["tile"],
                "tile_kind": option["tile_kind"],
            }
            for option in summaries
        ],
    )


def _shanten_summary(steps: list[ReviewStepSummary]) -> ShantenSummary:
    values = [(step.sequence, step.shanten) for step in steps if step.shanten is not None]
    if not values:
        return ShantenSummary()

    changes: list[dict[str, Any]] = []
    previous_sequence, previous = values[0]
    for sequence, value in values[1:]:
        if value != previous:
            changes.append(
                {
                    "sequence": sequence,
                    "from": previous,
                    "to": value,
                    "previous_sequence": previous_sequence,
                }
            )
        previous_sequence = sequence
        previous = value

    shanten_values = [value for _, value in values]
    return ShantenSummary(
        first=shanten_values[0],
        last=shanten_values[-1],
        min=min(shanten_values),
        max=max(shanten_values),
        changes=changes,
    )


def _waits_summary(steps: list[ReviewStepSummary]) -> WaitsSummary:
    latest = []
    first_tenpai_step = None
    for step in steps:
        if step.waits:
            latest = step.waits
        if first_tenpai_step is None and step.shanten == 0:
            first_tenpai_step = step.sequence
    return WaitsSummary(latest=latest, first_tenpai_step=first_tenpai_step)


def _ukeire_summary(steps: list[ReviewStepSummary]) -> UkeireSummary:
    totals = [
        (step.sequence, step.ukeire_total)
        for step in steps
        if step.ukeire_total is not None
    ]
    if not totals:
        return UkeireSummary()
    return UkeireSummary(
        latest_total=totals[-1][1],
        max_total=max(total for _, total in totals),
    )


def _discard_options_summary(
    steps: list[ReviewStepSummary],
) -> DiscardOptionsSummary:
    draw_steps = [step for step in steps if step.discard_option_count > 0]
    if not draw_steps:
        return DiscardOptionsSummary()
    latest = draw_steps[-1]
    return DiscardOptionsSummary(
        draw_phase_step_count=len(draw_steps),
        latest_sequence=latest.sequence,
        latest_option_count=latest.discard_option_count,
        latest_top_options=list(latest.discard_options),
    )


def _shape_match_summary(steps: list[ReviewStepSummary]) -> ShapeMatchSummary:
    matches = [
        step.recommendation_shape_match
        for step in steps
        if step.recommendation_shape_match is not None
    ]
    statuses = [match.get("status") for match in matches]
    evaluated = [
        match
        for match in matches
        if match.get("status") in {"exact", "kind", "unmatched"}
    ]
    return ShapeMatchSummary(
        evaluated_count=sum(
            status in {"exact", "kind", "unmatched"} for status in statuses
        ),
        exact_count=statuses.count("exact"),
        kind_count=statuses.count("kind"),
        unmatched_count=statuses.count("unmatched"),
        not_available_count=statuses.count("not_available"),
        not_applicable_count=statuses.count("not_applicable"),
        latest=dict(matches[-1]) if matches else None,
        latest_evaluated=dict(evaluated[-1]) if evaluated else None,
    )


def _actual_actions_summary(steps: list[ReviewStepSummary]) -> ActualActionsSummary:
    actions = [step.event_action for step in steps if step.event_action is not None]
    return ActualActionsSummary(
        discard_count=len(actions),
        latest=dict(actions[-1]) if actions else None,
    )


def _engine_decision_summary(
    steps: list[ReviewStepSummary],
) -> EngineDecisionSummary:
    usable = invalid = unsupported = unavailable = errors = not_applicable = 0
    latest_recommendation = None
    for step in steps:
        if step.recommendation is not None:
            latest_recommendation = step.recommendation
        status = step.engine_validation_status
        if status == "valid":
            usable += 1
        elif status == "illegal":
            invalid += 1
        elif status == "unsupported":
            unsupported += 1
        elif status == "unavailable":
            unavailable += 1
        elif status == "engine_error":
            errors += 1
        elif status == "not_applicable":
            not_applicable += 1
    return EngineDecisionSummary(
        usable_count=usable,
        invalid_count=invalid,
        unsupported_count=unsupported,
        unavailable_count=unavailable,
        error_count=errors,
        not_applicable_count=not_applicable,
        latest_recommendation=latest_recommendation,
    )


def _step_issue(code: str, message: str, sequence: int) -> ReviewIssue:
    return ReviewIssue(code=code, message=message, sequence=sequence)


def _dict_or_none(value: Any) -> dict[str, Any] | None:
    return value if isinstance(value, dict) else None


def _mapping_list_count(value: Any) -> int:
    if not isinstance(value, list):
        return 0
    return sum(1 for item in value if isinstance(item, dict))


def _optional_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _optional_str(value: Any) -> str | None:
    return value if isinstance(value, str) else None
