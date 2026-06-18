import json
import sys
from pathlib import Path

from mahjong_agent.engines import EXTERNAL_ENGINE_ENV
from mahjong_agent.engines.mortal_runtime import (
    load_mortal_runtime_config,
    mortal_runtime_config_from_dict,
    run_mortal_runtime_preflight,
    run_mortal_runtime_smoke,
)


FIXTURE = Path(__file__).parent / "fixtures" / "engines" / "mock_mortal_process.py"


def command(mode: str, *extra: str) -> list[str]:
    return [sys.executable, str(FIXTURE), "--mode", mode, *extra]


def runtime_config(mode: str = "ok", **overrides):
    data = {
        "kind": "mortal_subprocess",
        "executable": sys.executable,
        "args": [str(FIXTURE), "--mode", mode],
        "timeout_s": 1.0,
        "startup_timeout_s": 1.0,
        "engine_name": "test-mortal-runtime",
    }
    data.update(overrides)
    return mortal_runtime_config_from_dict(data)


def test_load_runtime_config_from_json(tmp_path: Path) -> None:
    weights = tmp_path / "model.pt"
    weights.write_text("fixture", encoding="utf-8")
    config_path = tmp_path / "mortal.local.json"
    config_path.write_text(
        json.dumps(
            {
                "kind": "mortal_subprocess",
                "command": command("ok"),
                "weights_path": str(weights),
                "timeout_s": 2.5,
                "env": {"EXTRA": "1"},
            }
        ),
        encoding="utf-8",
    )

    config = load_mortal_runtime_config(config_path)

    assert config.executable == sys.executable
    assert config.args == (str(FIXTURE), "--mode", "ok")
    assert config.timeout_s == 2.5
    assert config.env["MORTAL_MODEL_PATH"] == str(weights)
    assert config.env["EXTRA"] == "1"


def test_preflight_success(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    weights = tmp_path / "weights.pt"
    weights.write_text("fixture", encoding="utf-8")
    config = runtime_config(weights_path=str(weights), cwd=str(tmp_path))

    result = run_mortal_runtime_preflight(config)

    data = result.to_dict()
    assert result.ok is True
    assert data["issue_count"] == 0
    assert {check["name"] for check in data["checks"]} >= {
        "external_engine_gate",
        "executable",
        "cwd",
        "timeout_s",
        "weights_path",
    }


def test_preflight_reports_external_gate_issue(monkeypatch) -> None:
    monkeypatch.delenv(EXTERNAL_ENGINE_ENV, raising=False)
    result = run_mortal_runtime_preflight(runtime_config())

    data = result.to_dict()
    assert result.ok is False
    assert data["issues"][0]["code"] == "engine.external_not_enabled"


def test_preflight_reports_missing_executable(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    config = runtime_config(executable=str(tmp_path / "missing.exe"))

    result = run_mortal_runtime_preflight(config)

    assert result.ok is False
    assert any(issue.code == "engine.executable_missing" for issue in result.issues)


def test_preflight_reports_executable_directory(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    config = runtime_config(executable=str(tmp_path))

    result = run_mortal_runtime_preflight(config)

    assert result.ok is False
    assert any(issue.code == "engine.executable_not_file" for issue in result.issues)


def test_preflight_reports_missing_cwd(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    config = runtime_config(cwd=str(tmp_path / "missing"))

    result = run_mortal_runtime_preflight(config)

    assert result.ok is False
    assert any(issue.code == "engine.cwd_missing" for issue in result.issues)


def test_preflight_reports_missing_required_weights(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    config = runtime_config(
        weights_path=str(tmp_path / "missing.pt"),
        require_weights=True,
    )

    result = run_mortal_runtime_preflight(config)

    assert result.ok is False
    assert any(issue.code == "engine.weights_missing" for issue in result.issues)


def test_preflight_reports_invalid_timeout(monkeypatch) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    config = mortal_runtime_config_from_dict(
        {
            "kind": "mortal_subprocess",
            "executable": sys.executable,
            "args": [str(FIXTURE), "--mode", "ok"],
            "timeout_s": "not-a-number",
        }
    )

    result = run_mortal_runtime_preflight(config)

    assert result.ok is False
    assert any(issue.code == "engine.invalid_timeout" for issue in result.issues)


def test_smoke_success_with_simplified_fixture(monkeypatch) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")

    result = run_mortal_runtime_smoke(runtime_config("ok"))

    data = result.to_dict()
    assert result.ok is True
    assert data["engine_result"]["ok"] is True
    assert data["engine_result"]["decision"]["recommended_action"]["tile"] == "4m"
    assert data["issue_count"] == 0


def test_smoke_success_with_mortal_raw_fixture(monkeypatch) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")

    result = run_mortal_runtime_smoke(runtime_config("mortal_raw_ok"))

    data = result.to_dict()
    assert result.ok is True
    assert data["engine_result"]["decision"]["engine_name"] == "test-mortal-runtime"
    assert data["engine_result"]["decision"]["recommended_action"]["tile"] == "4m"


def test_smoke_malformed_json_returns_structured_issue(monkeypatch) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")

    result = run_mortal_runtime_smoke(runtime_config("malformed"))

    data = result.to_dict()
    assert result.ok is False
    assert data["engine_result"]["diagnostics"]["status"] == "engine_error"
    assert any(issue["code"] == "engine.malformed_json" for issue in data["issues"])


def test_smoke_timeout_returns_structured_issue(monkeypatch) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    config = runtime_config("sleep", args=[str(FIXTURE), "--mode", "sleep", "--sleep-seconds", "2.0"], timeout_s=0.1)

    result = run_mortal_runtime_smoke(config)

    data = result.to_dict()
    assert result.ok is False
    assert data["engine_result"]["diagnostics"]["status"] == "timeout"
    assert any(issue["code"] == "engine.timeout" for issue in data["issues"])


def test_smoke_exit_returns_structured_issue(monkeypatch) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")

    result = run_mortal_runtime_smoke(runtime_config("exit"))

    data = result.to_dict()
    assert result.ok is False
    assert data["engine_result"]["diagnostics"]["status"] == "engine_error"
    assert any(issue["code"] == "engine.process_exit" for issue in data["issues"])


def test_smoke_does_not_start_when_preflight_fails(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")

    result = run_mortal_runtime_smoke(runtime_config(executable=str(tmp_path / "missing.exe")))

    data = result.to_dict()
    assert result.ok is False
    assert data["engine_result"] is None
    assert any(issue["code"] == "engine.executable_missing" for issue in data["issues"])
