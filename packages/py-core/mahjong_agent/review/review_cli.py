from __future__ import annotations

import argparse
import json
import sys

from mahjong_agent.review.recording_review import generate_recording_review
from mahjong_agent.review.regression import run_recording_regression
from mahjong_agent.review.models import ReviewError
from mahjong_agent.review.diff import diff_recording_dirs, diff_review_report_files
from mahjong_agent.review.qa import run_golden_suite
from mahjong_agent.review.engine_snapshot import (
    normalize_recording_engine_snapshots,
    run_engine_snapshot_fixture_suite,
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
    except ReviewError as exc:
        print(f"review error: {exc}", file=sys.stderr)
        return 1
    return 2


def _print_json(data: dict, pretty: bool) -> None:
    indent = 2 if pretty else None
    print(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=indent))


if __name__ == "__main__":
    raise SystemExit(main())
