import json
import os
import sys
from pathlib import Path

import pytest

from mahjong_agent.engines import EXTERNAL_ENGINE_ENV
from mahjong_agent.engines.mortal_runtime import (
    MORTAL_RUNTIME_CONFIG_ENV,
    build_mortal_runtime_profile,
    load_mortal_runtime_config_from_env,
    mortal_runtime_config_from_dict,
    redact_mortal_runtime_report,
    run_mortal_runtime_smoke,
    save_mortal_runtime_report,
)
from mahjong_agent.review.review_cli import main as review_cli_main


FIXTURE = Path(__file__).parent / "fixtures" / "engines" / "mock_mortal_process.py"


def write_config(tmp_path: Path, mode: str = "ok", **overrides) -> Path:
    weights = tmp_path / "mortal-model.pt"
    weights.write_text("fixture", encoding="utf-8")
    data = {
        "kind": "mortal_subprocess",
        "executable": sys.executable,
        "args": [str(FIXTURE), "--mode", mode],
        "cwd": str(tmp_path),
        "env": {
            "MORTAL_MODEL_PATH": str(weights),
            "API_TOKEN": "super-secret",
            "PLAIN_FLAG": "enabled",
        },
        "weights_path": str(weights),
        "timeout_s": 1.0,
        "startup_timeout_s": 1.0,
        "engine_name": "profile-test-mortal-runtime",
    }
    data.update(overrides)
    path = tmp_path / "mortal.local.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_runtime_profile_redacts_paths_and_env_values(tmp_path: Path) -> None:
    config_path = write_config(tmp_path)
    config = mortal_runtime_config_from_dict(json.loads(config_path.read_text(encoding="utf-8")))

    profile = build_mortal_runtime_profile(config, config_path=config_path)
    serialized = json.dumps(profile, sort_keys=True)

    assert profile["ok"] is True
    assert profile["config"]["env"]["API_TOKEN"] == "<redacted>"
    assert profile["config"]["env"]["PLAIN_FLAG"] == "<set>"
    assert "mortal.local.json" not in serialized
    assert str(tmp_path).replace("\\", "/") not in serialized
    assert "super-secret" not in serialized
    assert profile["contract"]["request"]["type"] == "engine_request"


def test_redacted_report_removes_local_paths(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    config_path = write_config(tmp_path, mode="mortal_raw_ok")
    config = mortal_runtime_config_from_dict(json.loads(config_path.read_text(encoding="utf-8")))

    report = run_mortal_runtime_smoke(config).to_dict()
    redacted = redact_mortal_runtime_report(report)
    serialized = json.dumps(redacted, sort_keys=True)

    assert redacted["ok"] is True
    assert str(tmp_path).replace("\\", "/") not in serialized
    assert sys.executable.replace("\\", "/") not in serialized
    assert redacted["config"]["env"]["API_TOKEN"] == "<redacted>"


def test_save_runtime_report_writes_deterministic_json(tmp_path: Path) -> None:
    path = tmp_path / "reports" / "profile.json"
    data = {"z": 1, "a": {"b": True}}

    save_mortal_runtime_report(data, path, pretty=True)

    assert path.exists()
    loaded = json.loads(path.read_text(encoding="utf-8"))
    assert loaded == data
    assert path.read_text(encoding="utf-8").endswith("\n")


def test_load_runtime_config_from_env(tmp_path: Path, monkeypatch) -> None:
    config_path = write_config(tmp_path)
    monkeypatch.setenv(MORTAL_RUNTIME_CONFIG_ENV, str(config_path))

    config = load_mortal_runtime_config_from_env()

    assert config is not None
    assert config.engine_name == "profile-test-mortal-runtime"


def test_mortal_profile_cli_supports_env_fallback_and_output(
    tmp_path: Path,
    monkeypatch,
    capsys,
) -> None:
    config_path = write_config(tmp_path)
    output_path = tmp_path / "reports" / "profile.json"
    monkeypatch.setenv(MORTAL_RUNTIME_CONFIG_ENV, str(config_path))

    code = review_cli_main(["mortal-profile", "--pretty", "--output", str(output_path)])

    stdout_data = json.loads(capsys.readouterr().out)
    saved_data = json.loads(output_path.read_text(encoding="utf-8"))
    assert code == 0
    assert stdout_data == saved_data
    assert stdout_data["config"]["env"]["API_TOKEN"] == "<redacted>"


def test_mortal_smoke_cli_redacts_and_saves_report(
    tmp_path: Path,
    monkeypatch,
    capsys,
) -> None:
    config_path = write_config(tmp_path, mode="mortal_raw_aliases")
    output_path = tmp_path / "reports" / "smoke.json"
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")

    code = review_cli_main(
        [
            "mortal-smoke",
            "--config",
            str(config_path),
            "--redact",
            "--output",
            str(output_path),
        ]
    )

    data = json.loads(capsys.readouterr().out)
    serialized = json.dumps(data, sort_keys=True)
    assert code == 0
    assert output_path.exists()
    assert str(tmp_path).replace("\\", "/") not in serialized
    assert data["engine_result"]["ok"] is True


@pytest.mark.mortal_runtime_manual
def test_optional_manual_mortal_runtime_smoke_from_env() -> None:
    if not os.environ.get(MORTAL_RUNTIME_CONFIG_ENV):
        pytest.skip(f"Set {MORTAL_RUNTIME_CONFIG_ENV} to run manual Mortal runtime smoke.")
    if os.environ.get(EXTERNAL_ENGINE_ENV) != "1":
        pytest.skip(f"Set {EXTERNAL_ENGINE_ENV}=1 to run manual Mortal runtime smoke.")

    config = load_mortal_runtime_config_from_env()
    assert config is not None
    result = run_mortal_runtime_smoke(config)

    assert isinstance(result.to_dict()["ok"], bool)
