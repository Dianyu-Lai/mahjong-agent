from __future__ import annotations

import json
from pathlib import Path

import pytest

from mahjong_agent.api.session_manager import SessionManager
from mahjong_agent.review.review_cli import main as review_cli_main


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


def test_issues_cli_outputs_json_and_pretty_json(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    recording_dir = create_recording(tmp_path)

    assert review_cli_main(["issues", str(recording_dir)]) == 0
    compact = capsys.readouterr().out
    assert json.loads(compact)["issue_count"] == 0

    assert review_cli_main(["issues", str(recording_dir), "--pretty"]) == 0
    pretty = capsys.readouterr().out
    assert "\n  " in pretty
    assert json.loads(pretty)["ok"] is True


def test_issues_cli_missing_recording_returns_structured_json(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert review_cli_main(["issues", str(tmp_path / "missing"), "--pretty"]) == 1

    output = json.loads(capsys.readouterr().out)

    assert output["ok"] is False
    assert output["error_count"] == 1
    assert output["issues"][0]["code"].startswith("recording.")


def test_issues_report_cli_outputs_structured_issues(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    report_path = tmp_path / "report.json"
    report_path.write_text(
        json.dumps(
            {
                "issues": [
                    {
                        "code": "manifest_event_count_mismatch",
                        "message": "manifest count mismatch",
                        "severity": "warning",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    assert review_cli_main(["issues-report", str(report_path), "--pretty"]) == 0
    output = json.loads(capsys.readouterr().out)

    assert output["warning_count"] == 1
    assert output["issues"][0]["code"] == "recording.manifest_count_mismatch"


def test_issues_report_cli_malformed_json_returns_clear_error(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    report_path = tmp_path / "report.json"
    report_path.write_text("{not-json\n", encoding="utf-8")

    assert review_cli_main(["issues-report", str(report_path)]) == 1
    captured = capsys.readouterr()

    assert "review error:" in captured.err
    assert "Malformed report.json" in captured.err
