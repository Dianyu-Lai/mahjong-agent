from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from mahjong_agent.api.app import create_app


def client() -> TestClient:
    return TestClient(create_app())


def create_session(
    api: TestClient,
    *,
    recording_dir: Path | None = None,
) -> str:
    payload: dict = {"actor": 0, "engine": "mock"}
    if recording_dir is not None:
        payload["recording"] = {"enabled": True, "directory": str(recording_dir)}
    response = api.post("/sessions", json=payload)
    assert response.status_code == 200
    return response.json()["session_id"]


def start_kyoku_event() -> dict:
    return {
        "type": "start_kyoku",
        "bakaze": "E",
        "kyoku": 1,
        "oya": 0,
        "scores": [25000, 25000, 25000, 25000],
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
        "dora_marker": "4m",
    }


def tsumo_event() -> dict:
    return {"type": "tsumo", "actor": 0, "pai": "3m"}


def test_live_source_can_push_single_mjai_event() -> None:
    api = client()
    session_id = create_session(api)

    response = api.post(
        f"/sessions/{session_id}/live/events",
        json={"event": start_kyoku_event()},
    )

    data = response.json()
    assert response.status_code == 200
    assert data["source"] == "live"
    assert data["event_count"] == 1
    assert data["results"][0]["event_type"] == "start_kyoku"
    assert data["results"][0]["agent_analysis"]["actor"] == 0
    assert data["last_result"]["view"]["table"]["players"][0]["hand_count"] == 13


def test_live_source_can_push_batch_mjai_events() -> None:
    api = client()
    session_id = create_session(api)

    response = api.post(
        f"/sessions/{session_id}/live/events",
        json={"events": [start_kyoku_event(), tsumo_event()]},
    )

    data = response.json()
    assert response.status_code == 200
    assert data["event_count"] == 2
    assert [result["event_type"] for result in data["results"]] == [
        "start_kyoku",
        "tsumo",
    ]
    assert data["last_result"]["event_index"] == 1
    assert data["last_result"]["view"]["table"]["players"][0]["hand_count"] == 14


def test_live_source_broadcasts_each_event_to_session_websocket() -> None:
    api = client()
    session_id = create_session(api)

    with api.websocket_connect(f"/sessions/{session_id}/ws") as websocket:
        websocket.receive_json()
        response = api.post(
            f"/sessions/{session_id}/live/events",
            json={"events": [start_kyoku_event(), tsumo_event()]},
        )
        first = websocket.receive_json()
        second = websocket.receive_json()

    assert response.status_code == 200
    assert first["type"] == "session_step"
    assert second["type"] == "session_step"
    assert first["sequence"] == 1
    assert second["sequence"] == 2
    assert first["data"]["event_type"] == "start_kyoku"
    assert second["data"]["event_type"] == "tsumo"


def test_live_source_works_with_recording(tmp_path: Path) -> None:
    api = client()
    session_id = create_session(api, recording_dir=tmp_path)

    response = api.post(
        f"/sessions/{session_id}/live/events",
        json={"events": [start_kyoku_event(), tsumo_event()]},
    )
    events_response = api.get(f"/sessions/{session_id}/recording/events")

    assert response.status_code == 200
    assert events_response.status_code == 200
    assert len(events_response.text.splitlines()) == 2
    assert response.json()["last_result"]["recording"]["event_count"] == 2


def test_live_source_rejects_empty_payload() -> None:
    api = client()
    session_id = create_session(api)

    response = api.post(f"/sessions/{session_id}/live/events", json={})

    assert response.status_code == 400
    assert "No live mjai events" in response.json()["detail"]
