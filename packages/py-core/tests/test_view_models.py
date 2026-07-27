import json

from fastapi.testclient import TestClient

from mahjong_agent.api.app import create_app
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.services.session_service import MahjongSession
from mahjong_agent.state.table_state import TableState
from mahjong_agent.view.session_view import session_step_result_to_view
from mahjong_agent.view.table_view import table_state_to_view


def start_kyoku_event() -> MjaiEvent:
    return MjaiEvent.from_dict(
        {
            "type": "start_kyoku",
            "bakaze": "E",
            "kyoku": 1,
            "honba": 0,
            "kyotaku": 0,
            "oya": 0,
            "scores": [25000, 25000, 25000, 25000],
            "tehais": [
                [
                    "1m",
                    "2m",
                    "3m",
                    "4p",
                    "5p",
                    "6p",
                    "7s",
                    "8s",
                    "9s",
                    "E",
                    "E",
                    "P",
                    "P",
                ],
                ["E", "E", "5m"],
                ["1s", "1s", "1s", "1s"],
                [],
            ],
            "dora_marker": "4m",
        }
    )


def tenpai_start_kyoku_event() -> MjaiEvent:
    raw = dict(start_kyoku_event().raw)
    raw["tehais"] = [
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
    ]
    return MjaiEvent.from_dict(raw)


def table_with_events() -> TableState:
    table = TableState()
    table.update(start_kyoku_event())
    table.update(MjaiEvent.from_dict({"type": "tsumo", "actor": 0, "pai": "5m"}))
    table.update(
        MjaiEvent.from_dict(
            {"type": "dahai", "actor": 0, "pai": "1m", "tsumogiri": False}
        )
    )
    table.update(
        MjaiEvent.from_dict(
            {
                "type": "pon",
                "actor": 1,
                "target": 2,
                "pai": "E",
                "consumed": ["E", "E"],
            }
        )
    )
    return table


def test_table_state_to_view_returns_json_serializable_dict() -> None:
    view = table_state_to_view(table_with_events(), actor=0)

    json.dumps(view)


def test_table_view_includes_four_players() -> None:
    view = table_state_to_view(table_with_events(), actor=0)

    assert len(view["players"]) == 4


def test_table_view_shows_player_hand_as_tile_strings() -> None:
    view = table_state_to_view(table_with_events(), actor=0)

    assert "2m" in view["players"][0]["hand"]
    assert all(isinstance(tile, str) for tile in view["players"][0]["hand"])


def test_table_view_shows_discards_as_tile_strings() -> None:
    view = table_state_to_view(table_with_events(), actor=0)

    assert view["players"][0]["discards"] == [
        {"tile": "1m", "tsumogiri": False, "riichi_declaration": False}
    ]


def test_table_view_shows_melds_in_readable_form() -> None:
    view = table_state_to_view(table_with_events(), actor=0)

    assert view["players"][1]["melds"] == [
        {"type": "pon", "tiles": ["E", "E", "E"], "actor": 1, "target": 2}
    ]


def test_table_view_shows_dora_indicators() -> None:
    view = table_state_to_view(table_with_events(), actor=0)

    assert view["dora_indicators"] == ["4m"]


def test_session_step_result_to_view_includes_summary() -> None:
    session = MahjongSession(actor=0)
    result = session.apply_event(start_kyoku_event())

    view = session_step_result_to_view(result, table=session.table)

    assert view["summary"].startswith("event=start_kyoku actor=0")
    assert view["table"]["players"][0]["hand_count"] == 13


def test_draw_step_view_exposes_discard_options_instead_of_waits() -> None:
    session = MahjongSession(actor=0)
    session.apply_event(start_kyoku_event())

    result = session.apply_event(
        MjaiEvent.from_dict({"type": "tsumo", "actor": 0, "pai": "5m"})
    )
    view = session_step_result_to_view(result, table=session.table)

    assert view["agent_analysis"]["waits"] == []
    assert view["agent_analysis"]["discard_options"]
    assert view["agent_analysis"]["rule_analysis"]["discard_safety"]
    assert view["agent_analysis"]["discard_advice"]["candidates"]


def test_tenpai_view_exposes_wait_value_scenarios() -> None:
    session = MahjongSession(actor=0)
    result = session.apply_event(tenpai_start_kyoku_event())

    view = session_step_result_to_view(result, table=session.table)

    scenarios = view["agent_analysis"]["wait_value_scenarios"]
    assert [scenario["name"] for scenario in scenarios] == [
        "current",
        "riichi_hypothetical",
    ]
    assert scenarios == view["agent_analysis"]["rule_analysis"][
        "wait_value_scenarios"
    ]
    assert scenarios[0]["estimates"][0]["ron"]["coverage"] == (
        "common_yaku_lower_bound_v0"
    )


def test_api_event_response_includes_view() -> None:
    api = TestClient(create_app())
    session_id = api.post("/sessions", json={"actor": 0, "engine": "mock"}).json()[
        "session_id"
    ]

    response = api.post(
        f"/sessions/{session_id}/events",
        json={"event": start_kyoku_event().raw},
    )

    data = response.json()
    assert response.status_code == 200
    assert data["view"]["summary"].startswith("event=start_kyoku actor=0")
    assert data["view"]["table"]["players"][0]["hand_count"] == 13


def test_api_event_response_keeps_existing_fields() -> None:
    api = TestClient(create_app())
    session_id = api.post("/sessions", json={"actor": 0, "engine": "mock"}).json()[
        "session_id"
    ]

    response = api.post(
        f"/sessions/{session_id}/events",
        json={"event": start_kyoku_event().raw},
    )

    data = response.json()
    assert data["event_index"] == 0
    assert data["event_type"] == "start_kyoku"
    assert "validation_issues" in data
    assert "agent_analysis" in data


def test_api_session_snapshot_includes_table_view() -> None:
    api = TestClient(create_app())
    session_id = api.post("/sessions", json={"actor": 0, "engine": "mock"}).json()[
        "session_id"
    ]

    response = api.get(f"/sessions/{session_id}")

    assert response.status_code == 200
    assert response.json()["view"]["table"]["actor"] == 0
