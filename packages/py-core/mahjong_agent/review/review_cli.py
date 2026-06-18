from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from mahjong_agent.review.recording_review import generate_recording_review
from mahjong_agent.review.regression import run_recording_regression
from mahjong_agent.review.models import ReviewError
from mahjong_agent.review.diff import diff_recording_dirs, diff_review_report_files
from mahjong_agent.review.qa import run_golden_suite
from mahjong_agent.review.engine_snapshot import (
    normalize_recording_engine_snapshots,
    run_engine_snapshot_fixture_suite,
)
from mahjong_agent.review.issues import (
    collect_recording_issues,
    collect_report_issues,
    summarize_issues,
)
from mahjong_agent.engines.mortal_runtime import (
    MORTAL_RUNTIME_CONFIG_ENV,
    build_mortal_runtime_profile,
    load_mortal_runtime_config,
    mortal_runtime_config_path_from_env,
    redact_mortal_runtime_report,
    run_mortal_runtime_preflight,
    run_mortal_runtime_smoke,
    save_mortal_runtime_report,
)
from mahjong_agent.review.mortal_runtime_recording import (
    run_mortal_runtime_recording_review,
)
from mahjong_agent.review.decision_points import (
    build_decision_point_index,
    build_decision_point_index_from_report_file,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Summarize and regression-check mahjong-agent recordings."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    summarize = subparsers.add_parser("summarize", help="Print a review summary.")
    summarize.add_argument("path", help="Path to recordings/<recording_id>.")
    summarize.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")

    regression = subparsers.add_parser(
        "regression",
        help="Replay events.jsonl and print structural diagnostics.",
    )
    regression.add_argument("path", help="Path to recordings/<recording_id>.")
    regression.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")

    report = subparsers.add_parser(
        "report",
        help="Print review and regression diagnostics together.",
    )
    report.add_argument("path", help="Path to recordings/<recording_id>.")
    report.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")

    diff = subparsers.add_parser(
        "diff",
        help="Compare two recording directories using stable review fields.",
    )
    diff.add_argument("baseline_path", help="Baseline recordings/<recording_id> path.")
    diff.add_argument("candidate_path", help="Candidate recordings/<recording_id> path.")
    diff.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")

    diff_reports = subparsers.add_parser(
        "diff-reports",
        help="Compare two saved review report JSON files.",
    )
    diff_reports.add_argument("baseline_path", help="Baseline review report JSON.")
    diff_reports.add_argument("candidate_path", help="Candidate review report JSON.")
    diff_reports.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")

    qa_golden = subparsers.add_parser(
        "qa-golden",
        help="Run the golden recording end-to-end QA suite.",
    )
    qa_golden.add_argument(
        "--fixtures",
        default=None,
        help="Path to a golden_recordings fixture directory.",
    )
    qa_golden.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")

    engine_snapshot = subparsers.add_parser(
        "engine-snapshot",
        help="Print stable engine decision snapshots from a recording.",
    )
    engine_snapshot.add_argument("path", help="Path to recordings/<recording_id>.")
    engine_snapshot.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")

    qa_engine_snapshots = subparsers.add_parser(
        "qa-engine-snapshots",
        help="Run deterministic engine snapshot fixture checks.",
    )
    qa_engine_snapshots.add_argument(
        "--fixtures",
        default=None,
        help="Path to an engine_snapshots fixture directory.",
    )
    qa_engine_snapshots.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")

    issues = subparsers.add_parser(
        "issues",
        help="Print stable structured issues for a recording.",
    )
    issues.add_argument("path", help="Path to recordings/<recording_id>.")
    issues.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")

    issues_report = subparsers.add_parser(
        "issues-report",
        help="Print stable structured issues from a saved JSON report.",
    )
    issues_report.add_argument("path", help="Path to a review/regression/diff/report JSON file.")
    issues_report.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")

    mortal_preflight = subparsers.add_parser(
        "mortal-preflight",
        help="Check a local Mortal-compatible subprocess runtime config.",
    )
    mortal_preflight.add_argument("--config", help="Path to a local runtime JSON config.")
    mortal_preflight.add_argument("--redact", action="store_true", help="Redact local paths and env values.")
    mortal_preflight.add_argument("--output", help="Optional path to write the JSON report.")
    mortal_preflight.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")

    mortal_smoke = subparsers.add_parser(
        "mortal-smoke",
        help="Send one EngineRequest to a local Mortal-compatible subprocess.",
    )
    mortal_smoke.add_argument("--config", help="Path to a local runtime JSON config.")
    mortal_smoke.add_argument("--redact", action="store_true", help="Redact local paths and env values.")
    mortal_smoke.add_argument("--output", help="Optional path to write the JSON report.")
    mortal_smoke.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")

    mortal_profile = subparsers.add_parser(
        "mortal-profile",
        help="Print a redacted local Mortal-compatible wrapper profile.",
    )
    mortal_profile.add_argument("--config", help="Path to a local runtime JSON config.")
    mortal_profile.add_argument("--output", help="Optional path to write the JSON profile.")
    mortal_profile.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")

    mortal_recording_review = subparsers.add_parser(
        "mortal-recording-review",
        help="Replay mjai JSONL through a local Mortal runtime and review the recording.",
    )
    mortal_recording_review.add_argument("--config", help="Path to a local runtime JSON config.")
    mortal_recording_review.add_argument("--replay", required=True, help="Path to an mjai JSONL replay.")
    mortal_recording_review.add_argument(
        "--recording-root",
        default="recordings",
        help="Directory where recording artifacts will be created.",
    )
    mortal_recording_review.add_argument("--actor", type=int, default=0, help="Actor seat to analyze.")
    mortal_recording_review.add_argument("--redact", action="store_true", help="Redact local paths and env values.")
    mortal_recording_review.add_argument("--output", help="Optional path to write the JSON report.")
    mortal_recording_review.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")

    decision_points = subparsers.add_parser(
        "decision-points",
        help="Print stable decision point index for a recording.",
    )
    decision_points.add_argument("path", help="Path to recordings/<recording_id>.")
    decision_points.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")

    decision_points_report = subparsers.add_parser(
        "decision-points-report",
        help="Print stable decision point index from a saved report JSON.",
    )
    decision_points_report.add_argument("path", help="Path to a mortal-recording-review JSON report.")
    decision_points_report.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")

    args = parser.parse_args(argv)
    try:
        if args.command == "summarize":
            _print_json(generate_recording_review(args.path).to_dict(), args.pretty)
            return 0
        if args.command == "regression":
            result = run_recording_regression(args.path)
            _print_json(result.to_dict(), args.pretty)
            return 0 if result.passed else 1
        if args.command == "report":
            regression_result = run_recording_regression(args.path)
            data = {
                "review": generate_recording_review(args.path).to_dict(),
                "regression": regression_result.to_dict(),
            }
            _print_json(data, args.pretty)
            return 0 if regression_result.passed else 1
        if args.command == "diff":
            result = diff_recording_dirs(args.baseline_path, args.candidate_path)
            _print_json(result.to_dict(), args.pretty)
            return 0 if result.ok else 1
        if args.command == "diff-reports":
            result = diff_review_report_files(args.baseline_path, args.candidate_path)
            _print_json(result.to_dict(), args.pretty)
            return 0 if result.ok else 1
        if args.command == "qa-golden":
            result = run_golden_suite(args.fixtures)
            _print_json(result.to_dict(), args.pretty)
            return 0 if result.ok else 1
        if args.command == "engine-snapshot":
            _print_json(normalize_recording_engine_snapshots(args.path), args.pretty)
            return 0
        if args.command == "qa-engine-snapshots":
            result = run_engine_snapshot_fixture_suite(args.fixtures)
            _print_json(result, args.pretty)
            return 0 if result["ok"] else 1
        if args.command == "issues":
            result = summarize_issues(
                collect_recording_issues(args.path),
                label=str(args.path),
            )
            _print_json(result, args.pretty)
            return 0 if result["ok"] else 1
        if args.command == "issues-report":
            report = _read_json_report(Path(args.path))
            result = summarize_issues(
                collect_report_issues(report),
                label=str(args.path),
            )
            _print_json(result, args.pretty)
            return 0 if result["ok"] else 1
        if args.command == "mortal-preflight":
            config, _ = _load_runtime_config_for_cli(args.config)
            result = run_mortal_runtime_preflight(config)
            data = result.to_dict()
            if args.redact:
                data = redact_mortal_runtime_report(data)
            _print_json(data, args.pretty, output=args.output)
            return 0 if result.ok else 1
        if args.command == "mortal-smoke":
            config, _ = _load_runtime_config_for_cli(args.config)
            result = run_mortal_runtime_smoke(config)
            data = result.to_dict()
            if args.redact:
                data = redact_mortal_runtime_report(data)
            _print_json(data, args.pretty, output=args.output)
            return 0 if result.ok else 1
        if args.command == "mortal-profile":
            config, config_path = _load_runtime_config_for_cli(args.config)
            data = build_mortal_runtime_profile(config, config_path=config_path)
            _print_json(data, args.pretty, output=args.output)
            return 0
        if args.command == "mortal-recording-review":
            config, _ = _load_runtime_config_for_cli(args.config)
            result = run_mortal_runtime_recording_review(
                config,
                replay_path=args.replay,
                recording_root=args.recording_root,
                actor=args.actor,
            )
            data = result.to_dict()
            if args.redact:
                data = redact_mortal_runtime_report(data)
            _print_json(data, args.pretty, output=args.output)
            return 0 if result.ok else 1
        if args.command == "decision-points":
            _print_json(build_decision_point_index(args.path), args.pretty)
            return 0
        if args.command == "decision-points-report":
            _print_json(build_decision_point_index_from_report_file(args.path), args.pretty)
            return 0
    except ReviewError as exc:
        print(f"review error: {exc}", file=sys.stderr)
        return 1
    return 2


def _print_json(data: dict, pretty: bool, *, output: str | None = None) -> None:
    indent = 2 if pretty else None
    if output is not None:
        save_mortal_runtime_report(data, output, pretty=pretty)
    print(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=indent))


def _load_runtime_config_for_cli(config_path: str | None):
    path = Path(config_path) if config_path else mortal_runtime_config_path_from_env()
    if path is None:
        raise ReviewError(
            "Mortal runtime config path is required. "
            f"Pass --config or set {MORTAL_RUNTIME_CONFIG_ENV}."
        )
    return load_mortal_runtime_config(path), path


def _read_json_report(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ReviewError(f"Failed to read {path.name}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ReviewError(f"Malformed {path.name}: {exc}") from exc
    if not isinstance(data, dict):
        raise ReviewError(f"{path.name} must contain a JSON object.")
    return data


if __name__ == "__main__":
    raise SystemExit(main())
