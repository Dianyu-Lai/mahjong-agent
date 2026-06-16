import json
from pathlib import Path

import pytest

from mahjong_agent.agent.realtime_agent import RealtimeAgent
from mahjong_agent.engines.mock_engine import MockDecisionEngine
from mahjong_agent.engines.mortal_client import MortalClient, MortalClientError
from mahjong_agent.engines.mortal_protocol import (
    MortalProtocolError,
    build_mortal_request,
    parse_engine_decision,
    parse_mortal_response,
)
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.services.session_service import MahjongSession


FIXTURE_DIR = Path(__file__).parent / "fixtures" / "mortal"


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))


def start_kyoku_raw() -> dict:
    return {
        "type": "start_kyoku",
        "bakaze": "E",
        "kyoku": 1,
        "honba": 0,
        "kyotaku": 0,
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


def session_after_start_kyoku() -> MahjongSession:
    session = MahjongSession(actor=0, agent=RealtimeAgent(engine=MockDecisionEngine()))
    session.apply_raw_event(start_kyoku_raw())
    return session


def test_build_mortal_request_from_session_event_history_matches_fixture() -> None:
    session = session_after_start_kyoku()

    request = build_mortal_request(
        session.table,
        actor=0,
        event_history=session.event_history,
    )

    assert request.to_payload() == load_fixture("request_simple_round_actor0.json")


def test_parse_valid_mortal_response() -> None:
    response = parse_mortal_response(load_fixture("response_discard_5m.json"))

    assert response.actor == 0
    assert response.actions[0].action_type == "dahai"
    assert response.actions[0].tile == "5m"
    assert response.actions[0].score == 0.91


def test_map_mortal_response_to_engine_decision() -> None:
    payload = load_fixture("response_discard_5m.json")

    decision = parse_engine_decision(payload, actor=0)

    assert decision.actor == 0
    assert decision.raw == payload
    assert decision.candidates[0].action_type == "dahai"
    assert decision.candidates[0].tile == "5m"
    assert decision.candidates[0].tile_kind == 4
    assert decision.candidates[0].rank == 1
    assert decision.candidates[0].score == 0.91
    assert decision.candidates[0].source == "mortal"


def test_parse_reach_response_maps_tileless_action() -> None:
    decision = parse_engine_decision(load_fixture("response_reach.json"), actor=0)

    assert decision.candidates[0].action_type == "reach"
    assert decision.candidates[0].tile is None
    assert decision.candidates[0].tile_kind is None


def test_invalid_response_missing_action_raises_protocol_error() -> None:
    with pytest.raises(MortalProtocolError) as exc_info:
        parse_mortal_response(load_fixture("response_invalid_missing_action.json"))

    assert exc_info.value.code == "missing_action"
    assert exc_info.value.raw == {"tile": "5m", "score": 0.91}


def test_invalid_response_malformed_score_raises_protocol_error() -> None:
    with pytest.raises(MortalProtocolError) as exc_info:
        parse_mortal_response(
            {"actor": 0, "actions": [{"type": "dahai", "tile": "5m", "score": "bad"}]}
        )

    assert exc_info.value.code == "invalid_score"


def test_unsupported_action_type_raises_protocol_error() -> None:
    with pytest.raises(MortalProtocolError) as exc_info:
        parse_mortal_response(
            {"actor": 0, "actions": [{"type": "teleport", "tile": "5m"}]}
        )

    assert exc_info.value.code == "unsupported_action"


def test_mortal_client_uses_protocol_parser_for_legacy_candidate_shape() -> None:
    decision = MortalClient().parse_output(
        {"candidates": [{"action_type": "dahai", "tile": "8p", "score": 0.5}]},
        actor=2,
    )

    assert decision.actor == 2
    assert decision.candidates[0].tile == "8p"
    assert decision.candidates[0].tile_kind == 16


def test_mortal_client_missing_binary_raises_clear_error() -> None:
    session = session_after_start_kyoku()
    client = MortalClient(("definitely-not-a-real-mortal-command",))

    with pytest.raises(MortalClientError) as exc_info:
        client.predict(session.table, actor=0)

    assert exc_info.value.code == "missing_binary"


def test_protocol_error_does_not_crash_session_runtime() -> None:
    class RaisingEngine:
        def predict(self, table, actor):
            _ = table, actor
            raise MortalProtocolError("invalid_response", "bad Mortal payload")

    session = MahjongSession(actor=0, agent=RealtimeAgent(engine=RaisingEngine()))

    result = session.apply_event(MjaiEvent.from_dict(start_kyoku_raw()))

    assert result.agent_analysis is not None
    assert result.analysis_error is None
    assert result.agent_analysis.rule_analysis.actor == 0
    assert result.agent_analysis.engine_validation is not None
    assert result.agent_analysis.engine_validation.status == "engine_error"
    assert result.agent_analysis.engine_validation.issues[0].code == "invalid_response"


def test_mock_decision_engine_behavior_remains_unchanged() -> None:
    session = session_after_start_kyoku()

    decision = MockDecisionEngine().predict(session.table, actor=0)

    assert decision.candidates[0].action_type == "dahai"
    assert decision.candidates[0].tile == "4m"
    assert decision.candidates[0].source == "mock"
