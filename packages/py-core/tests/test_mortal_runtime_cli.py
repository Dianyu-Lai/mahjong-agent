import json
import sys
from pathlib import Path

from mahjong_agent.engines import EXTERNAL_ENGINE_ENV
from mahjong_agent.review.review_cli import main as review_cli_main


FIXTURE = Path(__file__).parent / "fixtures" / "engines" / "mock_mortal_process.py"


def write_config(tmp_path: Path, mode: str = "ok", **overrides) -> Path:
    data = {
        "kind": "mortal_subprocess",
        "executable": sys.executable,
        "args": [str(FIXTURE), "--mode", mode],
        "timeout_s": 1.0,
        "startup_timeout_s": 1.0,
        "engine_name": "cli-test-mortal-runtime",
    }
    data.update(overrides)
    path = tmp_path / "mortal.local.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_mortal_preflight_cli_prints_json(
    tmp_path: Path,
    monkeypatch,
    capsys,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    config_path = write_config(tmp_path)

    code = review_cli_main(["mortal-preflight", "--config", str(config_path), "--pretty"])

    data = json.loads(capsys.readouterr().out)
    assert code == 0
    assert data["ok"] is True
    assert data["config"]["engine_name"] == "cli-test-mortal-runtime"


def test_mortal_preflight_cli_returns_nonzero_for_failed_check(
    tmp_path: Path,
    monkeypatch,
    capsys,
) -> None:
    monkeypatch.delenv(EXTERNAL_ENGINE_ENV, raising=False)
    config_path = write_config(tmp_path)

    code = review_cli_main(["mortal-preflight", "--config", str(config_path)])

    data = json.loads(capsys.readouterr().out)
    assert code == 1
    assert data["issues"][0]["code"] == "engine.external_not_enabled"


def test_mortal_smoke_cli_prints_json(
    tmp_path: Path,
    monkeypatch,
    capsys,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    config_path = write_config(tmp_path, mode="mortal_raw_aliases")

    code = review_cli_main(["mortal-smoke", "--config", str(config_path), "--pretty"])

    data = json.loads(capsys.readouterr().out)
    assert code == 0
    assert data["ok"] is True
    assert data["engine_result"]["ok"] is True
    assert data["engine_result"]["decision"]["recommended_action"]["tile"] == "4m"


def test_mortal_smoke_cli_returns_nonzero_for_engine_failure(
    tmp_path: Path,
    monkeypatch,
    capsys,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    config_path = write_config(tmp_path, mode="malformed")

    code = review_cli_main(["mortal-smoke", "--config", str(config_path)])

    data = json.loads(capsys.readouterr().out)
    assert code == 1
    assert data["ok"] is False
    assert any(issue["code"] == "engine.malformed_json" for issue in data["issues"])
