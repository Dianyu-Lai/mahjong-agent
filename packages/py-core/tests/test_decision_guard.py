import json

from mahjong_agent.agent.realtime_agent import RealtimeAgent, agent_analysis_to_dict
from mahjong_agent.engines.base import DecisionCandidate, EngineDecision
from mahjong_agent.engines.decision_guard import validate_engine_decision
from mahjong_agent.engines.mjai_process import MjaiProcessError
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.state.table_state import TableState


def tiles(tile_texts: list[str]) -> list[Tile]:
    return [Tile.from_mjai(tile_text) for tile_text in tile_texts]


def table_with_hand(hand: list[str]) -> TableState:
    table = TableState()
    table.update(
        MjaiEvent.from_dict(
            {
                "type": "start_kyoku",
                "bakaze": "E",
                "kyoku": 1,
                "oya": 0,
                "tehais": [[], [], [], []],
            }
        )
    )
    table.players[0].hand = tiles(hand)
    return table


def decision(action_type: str, tile: str | None = None) -> EngineDecision:
    tile_kind = (
        Tile.from_mjai(tile).kind_index()
        if tile in {"1m", "5m"}
        else None
    )
    return EngineDecision(
        actor=0,
        candidates=[
            DecisionCandidate(
                action_type=action_type,
                tile=tile,
                tile_kind=tile_kind,
                rank=1,
                score=None,
                source="test",
                raw={"type": action_type, "actor": 0, "pai": tile},
            )
        ],
    )


def test_valid_discard_decision_remains_usable() -> None:
    result = validate_engine_decision(
        decision("dahai", "5m"),
        table_with_hand(["5m", "1p", "E"]),
        actor=0,
    )

    assert result.status == "valid"
    assert result.is_usable is True
    assert result.selected_action is not None
    assert result.selected_action.tile == "5m"


def test_none_decision_is_not_applicable() -> None:
    result = validate_engine_decision(
        EngineDecision(actor=0, candidates=[], raw={"reaction": {"type": "none"}}),
        table_with_hand(["5m", "1p", "E"]),
        actor=0,
    )

    assert result.status == "not_applicable"
    assert result.is_usable is False


def test_illegal_discard_tile_is_rejected() -> None:
    result = validate_engine_decision(
        decision("dahai", "9m"),
        table_with_hand(["5m", "1p", "E"]),
        actor=0,
    )

    assert result.status == "illegal"
    assert result.is_usable is False
    assert result.issues[0].code == "tile_not_in_hand"


def test_red_five_equivalence_is_respected() -> None:
    result = validate_engine_decision(
        decision("dahai", "5m"),
        table_with_hand(["0m", "1p", "E"]),
        actor=0,
    )

    assert result.status == "valid"
    assert result.is_usable is True


def test_invalid_tile_format_is_rejected() -> None:
    result = validate_engine_decision(
        decision("dahai", "not-a-tile"),
        table_with_hand(["5m", "1p", "E"]),
        actor=0,
    )

    assert result.status == "illegal"
    assert result.is_usable is False
    assert result.issues[0].code == "invalid_tile"


def test_unsupported_action_is_rejected_without_crashing() -> None:
    result = validate_engine_decision(
        decision("chi", "5m"),
        table_with_hand(["5m", "1p", "E"]),
        actor=0,
    )

    assert result.status == "unsupported"
    assert result.is_usable is False
    assert result.issues[0].code == "unsupported_action"


def test_reach_like_action_with_discard_tile_is_structurally_validated() -> None:
    result = validate_engine_decision(
        decision("reach", "5m"),
        table_with_hand(["5m", "1p", "E"]),
        actor=0,
    )

    assert result.status == "valid"
    assert result.is_usable is True


def test_realtime_agent_falls_back_to_rules_when_engine_is_unavailable() -> None:
    class RaisingEngine:
        def predict(self, table, actor):
            _ = table, actor
            raise MjaiProcessError("missing_binary", "fake bot is missing")

    result = RealtimeAgent(engine=RaisingEngine()).analyze(
        table_with_hand(["5m", "1p", "E"]),
        actor=0,
    )

    assert result.rule_analysis.actor == 0
    assert result.engine_decision is None
    assert result.engine_validation is not None
    assert result.engine_validation.status == "unavailable"
    assert result.recommended_action is None
    assert "ignored" in result.explanation


def test_realtime_agent_ignores_invalid_decision_but_keeps_rule_analysis() -> None:
    class IllegalEngine:
        def predict(self, table, actor):
            _ = table, actor
            return decision("dahai", "9m")

    result = RealtimeAgent(engine=IllegalEngine()).analyze(
        table_with_hand(["5m", "1p", "E"]),
        actor=0,
    )
    data = agent_analysis_to_dict(result)

    assert result.rule_analysis.actor == 0
    assert result.engine_decision is not None
    assert result.engine_validation is not None
    assert result.engine_validation.status == "illegal"
    assert result.recommended_action is None
    assert data["engine_validation"]["issues"][0]["code"] == "tile_not_in_hand"
    json.dumps(data)
