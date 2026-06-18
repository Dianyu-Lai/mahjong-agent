import json
import sys
from pathlib import Path

from mahjong_agent.engines import EXTERNAL_ENGINE_ENV
from mahjong_agent.engines.mortal_runtime import mortal_runtime_config_from_dict
from mahjong_agent.review.mortal_runtime_recording import (
    run_mortal_runtime_recording_review,
)
from mahjong_agent.review.review_cli import main as review_cli_main


FIXTURE = Path(__file__).parent / "fixtures" / "engines" / "mock_mortal_process.py"


def write_replay(tmp_path: Path) -> Path:
    path = tmp_path / "simple_round.jsonl"
    path.write_text(json.dumps(start_event()) + "\n", encoding="utf-8")
    return path


def start_event() -> dict:
    return {
        "type": "start_kyoku",
        "bakaze": "E",
        "kyoku": 1,
        "honba": 0,
        "kyotaku": 0,
        "oya": 0,
        "scores": [25000, 25000, 25000, 25000],
        "tehais": [
            ["4m", "5m", "1p", "2p", "3p", "5p", "5p", "1s", "2s", "3s", "E", "E", "E"],
            [],
            [],
            [],
        ],
        "dora_marker": "4m",
    }


def runtime_config():
    return mortal_runtime_config_from_dict(
        {
            "kind": "mortal_subprocess",
            "executable": sys.executable,
            "args": [str(FIXTURE), "--mode", "mortal_raw_aliases"],
            "timeout_s": 1.0,
            "startup_timeout_s": 1.0,
            "engine_name": "decision-point-cli-runtime",
        }
    )


def make_report(tmp_path: Path, monkeypatch) -> dict:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    result = run_mortal_runtime_recording_review(
        runtime_config(),
        replay_path=write_replay(tmp_path),
        recording_root=tmp_path / "recordings",
    )
    assert result.ok is True
    return result.to_dict()


def test_decision_points_cli_from_recording(tmp_path: Path, monkeypatch, capsys) -> None:
    report = make_report(tmp_path, monkeypatch)
    recording_dir = report["recording"]["path"]

    code = review_cli_main(["decision-points", recording_dir, "--pretty"])

    data = json.loads(capsys.readouterr().out)
    assert code == 0
    assert data["summary"]["usable_count"] == 1
    assert data["decision_points"][0]["recommended_action"]["tile"] == "4m"


def test_decision_points_cli_from_report_file(tmp_path: Path, monkeypatch, capsys) -> None:
    report = make_report(tmp_path, monkeypatch)
    report_path = tmp_path / "report.json"
    report_path.write_text(json.dumps(report), encoding="utf-8")

    code = review_cli_main(["decision-points-report", str(report_path), "--pretty"])

    data = json.loads(capsys.readouterr().out)
    assert code == 0
    assert data["schema"] == "decision_point_index_v0"
    assert data["decision_points"][0]["validation_status"] == "valid"
