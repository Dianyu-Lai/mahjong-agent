import json
import os
import sys
from pathlib import Path

import pytest

from mahjong_agent.engines import EXTERNAL_ENGINE_ENV
from mahjong_agent.engines.mortal_runtime import (
    MORTAL_RUNTIME_CONFIG_ENV,
    load_mortal_runtime_config_from_env,
    mortal_runtime_config_from_dict,
)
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


def runtime_config(mode: str = "mortal_raw_aliases", **overrides):
    data = {
        "kind": "mortal_subprocess",
        "executable": sys.executable,
        "args": [str(FIXTURE), "--mode", mode],
        "timeout_s": 1.0,
        "startup_timeout_s": 1.0,
        "engine_name": "recording-test-mortal-runtime",
        "env": {"API_TOKEN": "secret"},
    }
    data.update(overrides)
    return mortal_runtime_config_from_dict(data)


def write_config(tmp_path: Path, mode: str = "mortal_raw_aliases", **overrides) -> Path:
    data = {
        "kind": "mortal_subprocess",
        "executable": sys.executable,
        "args": [str(FIXTURE), "--mode", mode],
        "timeout_s": 1.0,
        "startup_timeout_s": 1.0,
        "engine_name": "recording-cli-mortal-runtime",
        "env": {"API_TOKEN": "secret"},
    }
    data.update(overrides)
    path = tmp_path / "mortal.local.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_runtime_recording_review_success(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    replay = write_replay(tmp_path)

    result = run_mortal_runtime_recording_review(
        runtime_config(),
        replay_path=replay,
        recording_root=tmp_path / "recordings",
    )

    data = result.to_dict()
    recording_path = Path(data["recording"]["path"])
    assert result.ok is True
    assert data["events_applied"] == 1
    assert data["review"]["event_count"] == 1
    assert data["review"]["engine_decisions"]["usable_count"] == 1
    assert data["regression"]["passed"] is True
    assert data["engine_snapshots"]["summary"]["engine_result_count"] == 1
    assert data["self_diff"]["ok"] is True
    assert data["self_diff"]["changed"] is False
    assert data["issues_summary"]["ok"] is True
    assert (recording_path / "manifest.json").exists()
    assert (recording_path / "events.jsonl").exists()
    assert (recording_path / "steps.jsonl").exists()


def test_runtime_recording_review_preflight_failure_does_not_create_recording(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.delenv(EXTERNAL_ENGINE_ENV, raising=False)
    replay = write_replay(tmp_path)
    recording_root = tmp_path / "recordings"

    result = run_mortal_runtime_recording_review(
        runtime_config(),
        replay_path=replay,
        recording_root=recording_root,
    )

    data = result.to_dict()
    assert result.ok is False
    assert data["recording"] is None
    assert data["events_applied"] == 0
    assert not recording_root.exists()
    assert data["issues"][0]["code"] == "engine.external_not_enabled"


def test_runtime_recording_review_cli_redacts_and_saves_report(
    tmp_path: Path,
    monkeypatch,
    capsys,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    replay = write_replay(tmp_path)
    config_path = write_config(tmp_path)
    output_path = tmp_path / "reports" / "runtime-recording.json"

    code = review_cli_main(
        [
            "mortal-recording-review",
            "--config",
            str(config_path),
            "--replay",
            str(replay),
            "--recording-root",
            str(tmp_path / "recordings"),
            "--redact",
            "--output",
            str(output_path),
            "--pretty",
        ]
    )

    data = json.loads(capsys.readouterr().out)
    saved = json.loads(output_path.read_text(encoding="utf-8"))
    serialized = json.dumps(data, sort_keys=True)
    assert code == 0
    assert saved == data
    assert data["ok"] is True
    assert str(tmp_path).replace("\\", "/") not in serialized
    assert sys.executable.replace("\\", "/") not in serialized
    assert data["preflight"]["config"]["env"]["API_TOKEN"] == "<redacted>"


def test_runtime_recording_review_cli_supports_env_config(
    tmp_path: Path,
    monkeypatch,
    capsys,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    replay = write_replay(tmp_path)
    config_path = write_config(tmp_path, mode="ok")
    monkeypatch.setenv(MORTAL_RUNTIME_CONFIG_ENV, str(config_path))

    code = review_cli_main(
        [
            "mortal-recording-review",
            "--replay",
            str(replay),
            "--recording-root",
            str(tmp_path / "recordings"),
        ]
    )

    data = json.loads(capsys.readouterr().out)
    assert code == 0
    assert data["ok"] is True
    assert data["review"]["engine_decisions"]["usable_count"] == 1


@pytest.mark.mortal_runtime_recording_manual
def test_optional_manual_mortal_runtime_recording_review_from_env(tmp_path: Path) -> None:
    if not os.environ.get(MORTAL_RUNTIME_CONFIG_ENV):
        pytest.skip(f"Set {MORTAL_RUNTIME_CONFIG_ENV} to run manual runtime recording review.")
    if os.environ.get(EXTERNAL_ENGINE_ENV) != "1":
        pytest.skip(f"Set {EXTERNAL_ENGINE_ENV}=1 to run manual runtime recording review.")

    config = load_mortal_runtime_config_from_env()
    assert config is not None
    replay = write_replay(tmp_path)
    result = run_mortal_runtime_recording_review(
        config,
        replay_path=replay,
        recording_root=tmp_path / "recordings",
    )

    assert isinstance(result.to_dict()["ok"], bool)
