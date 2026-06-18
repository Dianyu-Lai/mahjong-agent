import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from mahjong_agent.api.app import create_app
from mahjong_agent.engines import EXTERNAL_ENGINE_ENV


FIXTURE = Path(__file__).parent / "fixtures" / "engines" / "mock_mortal_process.py"


def client() -> TestClient:
    return TestClient(create_app())


def write_config(tmp_path: Path, mode: str = "ok", **overrides) -> Path:
    data = {
        "kind": "mortal_subprocess",
        "executable": sys.executable,
        "args": [str(FIXTURE), "--mode", mode],
        "timeout_s": 1.0,
        "startup_timeout_s": 1.0,
        "engine_name": "api-test-mortal-runtime",
    }
    data.update(overrides)
    config_path = tmp_path / "mortal.local.json"
    config_path.write_text(json.dumps(data), encoding="utf-8")
    return config_path


def test_mortal_runtime_preflight_api_returns_harness_json(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    config_path = write_config(tmp_path)

    response = client().post(
        "/runtime/mortal/preflight",
        json={"config_path": str(config_path)},
    )

    data = response.json()
    assert response.status_code == 200
    assert data["ok"] is True
    assert data["config"]["engine_name"] == "api-test-mortal-runtime"
    assert {check["name"] for check in data["checks"]} >= {
        "external_engine_gate",
        "executable",
        "timeout_s",
    }


def test_mortal_runtime_preflight_api_reports_external_gate(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.delenv(EXTERNAL_ENGINE_ENV, raising=False)
    config_path = write_config(tmp_path)

    response = client().post(
        "/runtime/mortal/preflight",
        json={"config_path": str(config_path)},
    )

    data = response.json()
    assert response.status_code == 200
    assert data["ok"] is False
    assert data["issues"][0]["code"] == "engine.external_not_enabled"


def test_mortal_runtime_smoke_api_returns_engine_result(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    config_path = write_config(tmp_path, mode="mortal_raw_aliases")

    response = client().post(
        "/runtime/mortal/smoke",
        json={"config_path": str(config_path)},
    )

    data = response.json()
    assert response.status_code == 200
    assert data["ok"] is True
    assert data["engine_result"]["ok"] is True
    assert data["engine_result"]["decision"]["recommended_action"]["tile"] == "4m"


def test_mortal_runtime_smoke_api_returns_structured_engine_issue(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    config_path = write_config(tmp_path, mode="malformed")

    response = client().post(
        "/runtime/mortal/smoke",
        json={"config_path": str(config_path)},
    )

    data = response.json()
    assert response.status_code == 200
    assert data["ok"] is False
    assert any(issue["code"] == "engine.malformed_json" for issue in data["issues"])


def test_mortal_runtime_api_returns_400_for_missing_config(tmp_path: Path) -> None:
    response = client().post(
        "/runtime/mortal/preflight",
        json={"config_path": str(tmp_path / "missing.json")},
    )

    assert response.status_code == 400
    assert "Failed to read Mortal runtime config" in response.json()["detail"]
