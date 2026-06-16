from __future__ import annotations

from mahjong_agent.engines.base import DecisionCandidate, EngineDecision
from mahjong_agent.protocol.tiles import kind_index_to_mjai
from mahjong_agent.state.table_state import TableState


class MockDecisionEngine:
    def predict(self, table: TableState, actor: int) -> EngineDecision:
        if not 0 <= actor < len(table.players):
            raise ValueError(f"actor must be a valid player seat, got {actor}.")

        unique_tile_kinds = sorted(
            {tile.kind_index() for tile in table.players[actor].hand}
        )
        candidates = [
            DecisionCandidate(
                action_type="dahai",
                tile=kind_index_to_mjai(tile_kind),
                tile_kind=tile_kind,
                rank=rank,
                score=None,
                source="mock",
            )
            for rank, tile_kind in enumerate(unique_tile_kinds, start=1)
        ]
        return EngineDecision(actor=actor, candidates=candidates)
