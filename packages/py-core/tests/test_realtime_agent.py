import json

from mahjong_agent.agent.realtime_agent import RealtimeAgent, agent_analysis_to_dict
from mahjong_agent.engines.mock_engine import MockDecisionEngine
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
                "oya": 0,
                "tehais": [[], [], [], []],
            }
        )
    )
    table.players[0].hand = hand
    return table


def test_agent_runs_rule_analyzer() -> None:
    table = table_with_hand(
        tiles(["4m", "5m", "1p", "2p", "3p", "5p", "5p", "1s", "2s", "3s", "E", "E", "E"])
    )

    result = RealtimeAgent().analyze(table, 0)

    assert result.rule_analysis.actor == 0
    assert result.rule_analysis.shanten.best == 0


def test_agent_works_without_engine() -> None:
    table = table_with_hand(
        tiles(["4m", "5m", "1p", "2p", "3p", "5p", "5p", "1s", "2s", "3s", "E", "E", "E"])
    )

    result = RealtimeAgent(engine=None).analyze(table, 0)

    assert result.engine_decision is None
    assert result.recommended_action is None
    assert result.engine_advice_comparison is None
    assert "No engine recommendation" in result.explanation


def test_agent_works_with_mock_decision_engine() -> None:
    table = table_with_hand(tiles(["8p", "8p", "1m", "E"]))

    result = RealtimeAgent(engine=MockDecisionEngine()).analyze(table, 0)

    assert result.engine_decision is not None
    assert result.engine_decision.candidates


def test_agent_chooses_top_engine_candidate_as_recommended_action() -> None:
    table = table_with_hand(tiles(["8p", "8p", "1m", "E"]))

    result = RealtimeAgent(engine=MockDecisionEngine()).analyze(table, 0)

    assert result.recommended_action is not None
    assert result.recommended_action.rank == 1
    assert result.recommended_action.tile == "1m"


def test_agent_result_serialization_is_json_compatible() -> None:
    table = table_with_hand(tiles(["8p", "8p", "1m", "E"]))

    data = agent_analysis_to_dict(
        RealtimeAgent(engine=MockDecisionEngine()).analyze(table, 0)
    )

    assert data["actor"] == 0
    assert data["rule_analysis"]["actor"] == 0
    assert data["engine_decision"]["actor"] == 0
    assert data["recommended_action"]["tile"] == "1m"
    assert data["explanation"]
    json.dumps(data)


def test_agent_does_not_mutate_table_state() -> None:
    table = table_with_hand(tiles(["8p", "8p", "1m", "E"]))
    before = [tile.to_mjai() for tile in table.players[0].hand]

    RealtimeAgent(engine=MockDecisionEngine()).analyze(table, 0)

    assert [tile.to_mjai() for tile in table.players[0].hand] == before


def test_agent_explanation_is_non_empty() -> None:
    table = table_with_hand(tiles(["8p", "8p", "1m", "E"]))

    result = RealtimeAgent(engine=MockDecisionEngine()).analyze(table, 0)

    assert result.explanation


def test_agent_explains_draw_phase_discard_shape() -> None:
    table = table_with_hand(
        tiles(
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
                "9s",
            ]
        )
    )

    result = RealtimeAgent().analyze(table, 0)

    assert result.rule_analysis.waits == []
    assert result.rule_analysis.discard_options[0].tile.to_mjai() == "9s"
    assert "draw phase" in result.explanation
    assert "discarding 9s" in result.explanation
    assert "Defensive evidence" in result.explanation
    assert "multi-objective advice" in result.explanation
    assert "not a win or deal-in probability" in result.explanation


def test_agent_compares_engine_with_fused_advice_without_quality_label() -> None:
    table = table_with_hand(
        tiles(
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
                "9s",
            ]
        )
    )

    result = RealtimeAgent(engine=MockDecisionEngine()).analyze(table, 0)

    assert result.rule_analysis.discard_advice is not None
    comparison = result.engine_advice_comparison
    assert comparison is not None
    assert comparison["status"] in {"exact", "kind", "different"}
    assert comparison["pareto_match"] in {"exact", "kind", "none"}
    assert comparison["advice_tile"] == (
        result.rule_analysis.discard_advice.candidates[0].tile.to_mjai()
    )
    assert "better" not in json.dumps(comparison)
