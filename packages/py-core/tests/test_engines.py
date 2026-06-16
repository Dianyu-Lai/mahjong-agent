import json

import pytest

from mahjong_agent.engines.base import (
    DecisionCandidate,
    EngineDecision,
    decision_candidate_to_dict,
    engine_decision_to_dict,
)
from mahjong_agent.engines.mock_engine import MockDecisionEngine
from mahjong_agent.engines.mortal_client import MortalClient
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.state.table_state import TableState


def tiles(tile_texts: list[str]) -> list[Tile]:
    return [Tile.from_mjai(tile_text) for tile_text in tile_texts]


def table_with_hand(hand: list[Tile]) -> TableState:
    table = TableState()
    table.update(
        MjaiEvent.from_dict(
            {
                "type": "start_kyoku",
                "bakaze": "E",
                "kyoku": 1,
                "honba": 0,
                "kyotaku": 0,
                "oya": 0,
                "dora_marker": "3s",
                "tehais": [[], [], [], []],
            }
        )
    )
    table.players[0].hand = hand
    return table


def test_mock_decision_engine_returns_discard_candidates() -> None:
    table = table_with_hand(tiles(["8p", "8p", "1m", "E"]))

    decision = MockDecisionEngine().predict(table, 0)

    assert decision.actor == 0
    assert [
        (candidate.action_type, candidate.tile, candidate.tile_kind)
        for candidate in decision.candidates
    ] == [("dahai", "1m", 0), ("dahai", "8p", 16), ("dahai", "E", 27)]


def test_mock_candidates_are_deterministic() -> None:
    table = table_with_hand(tiles(["E", "1m", "8p", "1m"]))
    engine = MockDecisionEngine()

    first = engine.predict(table, 0)
    second = engine.predict(table, 0)

    assert [candidate.tile_kind for candidate in first.candidates] == [
        candidate.tile_kind for candidate in second.candidates
    ]
    assert [candidate.rank for candidate in first.candidates] == [1, 2, 3]


def test_mock_engine_does_not_mutate_table_state() -> None:
    table = table_with_hand(tiles(["E", "1m", "8p", "1m"]))
    before = [tile.to_mjai() for tile in table.players[0].hand]

    MockDecisionEngine().predict(table, 0)

    assert [tile.to_mjai() for tile in table.players[0].hand] == before


def test_decision_candidate_serialization_works() -> None:
    candidate = DecisionCandidate(
        action_type="dahai",
        tile="8p",
        tile_kind=16,
        rank=1,
        score=0.91,
        source="mortal",
        raw={"tile": "8p"},
    )

    data = decision_candidate_to_dict(candidate)

    assert data == {
        "action_type": "dahai",
        "tile": "8p",
        "tile_kind": 16,
        "rank": 1,
        "score": 0.91,
        "source": "mortal",
        "raw": {"tile": "8p"},
    }
    json.dumps(data)


def test_engine_decision_serialization_works() -> None:
    decision = EngineDecision(
        actor=0,
        candidates=[
            DecisionCandidate(
                action_type="dahai",
                tile="8p",
                tile_kind=16,
                rank=1,
                score=None,
                source="mock",
            )
        ],
        raw={"ok": True},
    )

    data = engine_decision_to_dict(decision)

    assert data["actor"] == 0
    assert data["candidates"][0]["tile"] == "8p"
    assert data["raw"] == {"ok": True}
    json.dumps(data)


def test_mortal_client_build_input_returns_json_serializable_data() -> None:
    table = table_with_hand(tiles(["1m", "0m", "E", "8p"]))
    table.update(MjaiEvent.from_dict({"type": "dahai", "actor": 0, "pai": "8p"}))

    data = MortalClient(()).build_input(table, actor=0)

    assert data["actor"] == 0
    assert data["hand"] == ["1m", "0m", "E"]
    assert data["discards"][0] == ["8p"]
    assert data["dora_indicators"] == ["3s"]
    assert data["round"]["kyoku"] == 1
    json.dumps(data)


def test_mortal_client_parse_output_converts_payload_to_engine_decision() -> None:
    payload = {
        "candidates": [
            {"action_type": "dahai", "tile": "8p", "score": 0.91},
            {"action_type": "reach", "score": 0.2},
        ]
    }

    decision = MortalClient(()).parse_output(payload, actor=2)

    assert decision.actor == 2
    assert decision.raw == payload
    assert decision.candidates[0].tile == "8p"
    assert decision.candidates[0].tile_kind == 16
    assert decision.candidates[0].rank == 1
    assert decision.candidates[0].score == 0.91
    assert decision.candidates[0].source == "mortal"
    assert decision.candidates[1].tile is None
    assert decision.candidates[1].tile_kind is None


def test_mortal_client_predict_is_explicit_without_command() -> None:
    table = table_with_hand(tiles(["1m", "0m", "E"]))

    with pytest.raises(NotImplementedError, match="external command"):
        MortalClient(()).predict(table, actor=0)
