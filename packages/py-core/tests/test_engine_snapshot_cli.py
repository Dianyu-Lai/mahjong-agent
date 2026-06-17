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


def test_engine_snapshot_cli_outputs_compact_and_pretty_json(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    recording_dir = create_recording(tmp_path)

    assert review_cli_main(["engine-snapshot", str(recording_dir)]) == 0
    compact = capsys.readouterr().out
    assert json.loads(compact)["summary"]["snapshot_count"] == 1

    assert review_cli_main(["engine-snapshot", str(recording_dir), "--pretty"]) == 0
    pretty = capsys.readouterr().out
    assert "\n  " in pretty
    assert json.loads(pretty)["snapshots"][0]["engine_validation"]["status"] == "valid"


def test_qa_engine_snapshots_cli_outputs_json(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert review_cli_main(["qa-engine-snapshots", "--pretty"]) == 0

    output = capsys.readouterr().out

    assert "\n  " in output
    assert json.loads(output)["ok"] is True


def test_engine_snapshot_cli_missing_recording_returns_clear_error(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert review_cli_main(["engine-snapshot", str(tmp_path / "missing")]) == 1

    captured = capsys.readouterr()

    assert "review error:" in captured.err
    assert "does not exist" in captured.err
