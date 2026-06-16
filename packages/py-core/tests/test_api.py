from fastapi.testclient import TestClient

from mahjong_agent.api.app import create_app


def client() -> TestClient:
    return TestClient(create_app())


def create_session(api: TestClient, *, engine: str = "mock") -> str:
    response = api.post("/sessions", json={"actor": 0, "engine": engine})
    assert response.status_code == 200
    return response.json()["session_id"]


def start_kyoku_payload() -> dict:
    return {
        "event": {
            "type": "start_kyoku",
            "bakaze": "E",
            "kyoku": 1,
            "oya": 0,
            "tehais": [
                [
                    "4m",
                    "5m",
                    "1p",
                    "2p",
                    "3p",
                    "5p",
                    "5p",
                    "1s",
                    "2s",
                    "3s",
                    "E",
                    "E",
                    "E",
                ],
                [],
                [],
                [],
            ],
        }
    }


def test_health_returns_ok() -> None:
    response = client().get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_local_dev_cors_preflight_does_not_fail() -> None:
    response = client().options(
        "/sessions",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"


def test_can_create_session() -> None:
    response = client().post("/sessions", json={"actor": 0, "engine": "mock"})

    data = response.json()
    assert response.status_code == 200
    assert data["session_id"]
    assert data["actor"] == 0
    assert data["engine"] == "mock"


def test_can_list_sessions() -> None:
    api = client()
    session_id = create_session(api)

    response = api.get("/sessions")

    assert response.status_code == 200
    assert response.json() == [
        {"session_id": session_id, "actor": 0, "engine": "mock"}
    ]


def test_can_get_session_snapshot() -> None:
    api = client()
    session_id = create_session(api)

    response = api.get(f"/sessions/{session_id}")

    data = response.json()
    assert response.status_code == 200
    assert data["session_id"] == session_id
    assert data["snapshot"]["event_index"] == 0


def test_can_apply_start_kyoku_event() -> None:
    api = client()
    session_id = create_session(api)

    response = api.post(
        f"/sessions/{session_id}/events",
        json=start_kyoku_payload(),
    )

    data = response.json()
    assert response.status_code == 200
    assert data["event_index"] == 0
    assert data["event_type"] == "start_kyoku"
    assert data["validation_issues"] == []
    assert data["agent_analysis"]["actor"] == 0


def test_can_apply_tsumo_event_after_start_kyoku() -> None:
    api = client()
    session_id = create_session(api)
    api.post(f"/sessions/{session_id}/events", json=start_kyoku_payload())

    response = api.post(
        f"/sessions/{session_id}/events",
        json={"event": {"type": "tsumo", "actor": 0, "pai": "3m"}},
    )

    data = response.json()
    assert response.status_code == 200
    assert data["event_index"] == 1
    assert data["event_type"] == "tsumo"


def test_apply_event_response_contains_session_step_fields() -> None:
    api = client()
    session_id = create_session(api)

    response = api.post(
        f"/sessions/{session_id}/events",
        json=start_kyoku_payload(),
    )

    data = response.json()
    assert "event_index" in data
    assert "event_type" in data
    assert "validation_issues" in data
    assert "agent_analysis" in data


def test_can_reset_session() -> None:
    api = client()
    session_id = create_session(api)
    api.post(f"/sessions/{session_id}/events", json=start_kyoku_payload())

    response = api.post(f"/sessions/{session_id}/reset", json={})

    data = response.json()
    assert response.status_code == 200
    assert data["session_id"] == session_id
    assert data["snapshot"]["event_index"] == 0
    assert data["snapshot"]["event_count"] == 0


def test_can_delete_session() -> None:
    api = client()
    session_id = create_session(api)

    response = api.delete(f"/sessions/{session_id}")

    assert response.status_code == 200
    assert response.json() == {"deleted": True}
    assert api.get(f"/sessions/{session_id}").status_code == 404


def test_unknown_session_returns_404() -> None:
    response = client().get("/sessions/not-a-session")

    assert response.status_code == 404


def test_unknown_engine_returns_400() -> None:
    response = client().post("/sessions", json={"actor": 0, "engine": "mortal"})

    assert response.status_code == 400
