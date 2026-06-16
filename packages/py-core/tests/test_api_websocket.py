from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from mahjong_agent.api.app import create_app


def client() -> TestClient:
    return TestClient(create_app())


def create_session(api: TestClient) -> str:
    response = api.post("/sessions", json={"actor": 0, "engine": "mock"})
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


def test_websocket_connects_to_existing_session_and_receives_snapshot() -> None:
    api = client()
    session_id = create_session(api)

    with api.websocket_connect(f"/sessions/{session_id}/ws") as websocket:
        message = websocket.receive_json()

    assert message["type"] == "session_snapshot"
    assert message["session_id"] == session_id
    assert message["sequence"] == 0
    assert message["data"]["session_id"] == session_id
    assert message["data"]["snapshot"]["event_index"] == 0
    assert "view" in message["data"]


def test_websocket_missing_session_sends_error_and_closes() -> None:
    api = client()

    with api.websocket_connect("/sessions/not-a-session/ws") as websocket:
        message = websocket.receive_json()
        assert message["type"] == "error"
        assert message["session_id"] == "not-a-session"
        assert "Unknown session" in message["data"]["detail"]
        try:
            websocket.receive_json()
        except WebSocketDisconnect as exc:
            assert exc.code == 1008
        else:
            raise AssertionError("Expected missing session websocket to close.")


def test_websocket_receives_session_step_after_http_event() -> None:
    api = client()
    session_id = create_session(api)

    with api.websocket_connect(f"/sessions/{session_id}/ws") as websocket:
        websocket.receive_json()
        response = api.post(
            f"/sessions/{session_id}/events",
            json=start_kyoku_payload(),
        )
        message = websocket.receive_json()

    assert response.status_code == 200
    assert message["type"] == "session_step"
    assert message["session_id"] == session_id
    assert message["sequence"] == 1
    assert message["data"]["event_type"] == "start_kyoku"
    assert message["data"]["view"]["table"]["players"][0]["hand_count"] == 13


def test_websocket_broadcasts_to_multiple_clients_for_same_session() -> None:
    api = client()
    session_id = create_session(api)

    with (
        api.websocket_connect(f"/sessions/{session_id}/ws") as first,
        api.websocket_connect(f"/sessions/{session_id}/ws") as second,
    ):
        first.receive_json()
        second.receive_json()
        response = api.post(
            f"/sessions/{session_id}/events",
            json=start_kyoku_payload(),
        )
        first_message = first.receive_json()
        second_message = second.receive_json()

    assert response.status_code == 200
    assert first_message["type"] == "session_step"
    assert second_message["type"] == "session_step"
    assert first_message["sequence"] == second_message["sequence"] == 1


def test_websocket_sessions_are_isolated() -> None:
    api = client()
    first_session_id = create_session(api)
    second_session_id = create_session(api)

    with api.websocket_connect(f"/sessions/{first_session_id}/ws") as websocket:
        websocket.receive_json()
        other_response = api.post(
            f"/sessions/{second_session_id}/events",
            json=start_kyoku_payload(),
        )
        own_response = api.post(
            f"/sessions/{first_session_id}/events",
            json=start_kyoku_payload(),
        )
        message = websocket.receive_json()

    assert other_response.status_code == 200
    assert own_response.status_code == 200
    assert message["session_id"] == first_session_id
    assert message["type"] == "session_step"


def test_websocket_receives_session_reset() -> None:
    api = client()
    session_id = create_session(api)

    with api.websocket_connect(f"/sessions/{session_id}/ws") as websocket:
        websocket.receive_json()
        response = api.post(f"/sessions/{session_id}/reset", json={})
        message = websocket.receive_json()

    assert response.status_code == 200
    assert message["type"] == "session_reset"
    assert message["sequence"] == 1
    assert message["data"]["snapshot"]["event_count"] == 0


def test_websocket_receives_session_deleted_then_closes() -> None:
    api = client()
    session_id = create_session(api)

    with api.websocket_connect(f"/sessions/{session_id}/ws") as websocket:
        websocket.receive_json()
        response = api.delete(f"/sessions/{session_id}")
        message = websocket.receive_json()
        assert response.status_code == 200
        assert message["type"] == "session_deleted"
        assert message["data"] == {"deleted": True}
        try:
            websocket.receive_json()
        except WebSocketDisconnect as exc:
            assert exc.code == 1000
        else:
            raise AssertionError("Expected deleted session websocket to close.")


def test_websocket_receives_replay_loaded() -> None:
    api = client()
    session_id = create_session(api)

    with api.websocket_connect(f"/sessions/{session_id}/ws") as websocket:
        websocket.receive_json()
        response = api.post(
            f"/sessions/{session_id}/replay/load",
            json={"path": "examples/simple_round.jsonl"},
        )
        message = websocket.receive_json()

    assert response.status_code == 200
    assert message["type"] == "replay_loaded"
    assert message["data"]["replay"]["event_count"] == 8


def test_websocket_receives_replay_step() -> None:
    api = client()
    session_id = create_session(api)
    load_response = api.post(
        f"/sessions/{session_id}/replay/load",
        json={"path": "examples/simple_round.jsonl"},
    )
    assert load_response.status_code == 200

    with api.websocket_connect(f"/sessions/{session_id}/ws") as websocket:
        websocket.receive_json()
        response = api.post(f"/sessions/{session_id}/replay/next")
        message = websocket.receive_json()

    assert response.status_code == 200
    assert message["type"] == "session_step"
    assert message["data"]["event_type"] == "start_kyoku"
    assert message["data"]["replay"]["current_index"] == 1


def test_websocket_receives_replay_reset() -> None:
    api = client()
    session_id = create_session(api)
    api.post(
        f"/sessions/{session_id}/replay/load",
        json={"path": "examples/simple_round.jsonl"},
    )
    api.post(f"/sessions/{session_id}/replay/next")

    with api.websocket_connect(f"/sessions/{session_id}/ws") as websocket:
        websocket.receive_json()
        response = api.post(f"/sessions/{session_id}/replay/reset")
        message = websocket.receive_json()

    assert response.status_code == 200
    assert message["type"] == "replay_reset"
    assert message["data"]["replay"]["current_index"] == 0
    assert message["data"]["snapshot"]["event_count"] == 0


def test_disconnected_websocket_does_not_break_later_broadcasts() -> None:
    api = client()
    session_id = create_session(api)

    with api.websocket_connect(f"/sessions/{session_id}/ws") as websocket:
        websocket.receive_json()

    response = api.post(
        f"/sessions/{session_id}/events",
        json=start_kyoku_payload(),
    )

    assert response.status_code == 200
