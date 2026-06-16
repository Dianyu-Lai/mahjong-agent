from fastapi.testclient import TestClient

from mahjong_agent.api.app import create_app


def client() -> TestClient:
    return TestClient(create_app())


def create_session(api: TestClient) -> str:
    response = api.post("/sessions", json={"actor": 0, "engine": "mock"})
    assert response.status_code == 200
    return response.json()["session_id"]


def load_replay(api: TestClient, session_id: str):
    return api.post(
        f"/sessions/{session_id}/replay/load",
        json={"path": "examples/simple_round.jsonl"},
    )


def test_api_can_load_replay_into_session() -> None:
    api = client()
    session_id = create_session(api)

    response = load_replay(api, session_id)

    data = response.json()
    assert response.status_code == 200
    assert data["replay"]["event_count"] == 8
    assert data["replay"]["current_index"] == 0


def test_api_can_step_next_replay_event() -> None:
    api = client()
    session_id = create_session(api)
    load_replay(api, session_id)

    response = api.post(f"/sessions/{session_id}/replay/next")

    data = response.json()
    assert response.status_code == 200
    assert data["event_index"] == 0
    assert data["event_type"] == "start_kyoku"
    assert data["replay"]["current_index"] == 1


def test_api_replay_next_response_includes_view() -> None:
    api = client()
    session_id = create_session(api)
    load_replay(api, session_id)

    response = api.post(f"/sessions/{session_id}/replay/next")

    data = response.json()
    assert response.status_code == 200
    assert data["view"]["summary"].startswith("event=start_kyoku actor=0")
    assert data["view"]["table"]["players"][0]["hand_count"] == 13


def test_api_replay_next_returns_done_when_exhausted() -> None:
    api = client()
    session_id = create_session(api)
    load_replay(api, session_id)

    for _ in range(8):
        api.post(f"/sessions/{session_id}/replay/next")
    response = api.post(f"/sessions/{session_id}/replay/next")

    assert response.status_code == 200
    assert response.json()["done"] is True


def test_api_replay_reset_resets_cursor_and_session() -> None:
    api = client()
    session_id = create_session(api)
    load_replay(api, session_id)
    api.post(f"/sessions/{session_id}/replay/next")

    response = api.post(f"/sessions/{session_id}/replay/reset")

    data = response.json()
    assert response.status_code == 200
    assert data["replay"]["current_index"] == 0
    assert data["snapshot"]["event_index"] == 0
    assert data["snapshot"]["event_count"] == 0
