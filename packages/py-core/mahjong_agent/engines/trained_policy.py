from __future__ import annotations

from pathlib import Path

from mahjong_agent.engines.base import DecisionCandidate, EngineDecision
from mahjong_agent.state.table_state import TableState
from mahjong_agent.training.predict import load_policy_checkpoint
from mahjong_agent.training.schema import (
    ACTION_SIZE,
    action_index_to_tile,
    encode_feature_planes,
    legal_discard_actions,
    table_to_policy_features,
)


class TrainedPolicyEngine:
    """Optional local T1 checkpoint adapter over the DecisionEngine boundary."""

    name = "trained_policy"

    def __init__(
        self,
        checkpoint_path: str | Path,
        *,
        device: str = "auto",
        top_k: int = 8,
    ) -> None:
        if top_k <= 0:
            raise ValueError("top_k must be positive.")
        self.checkpoint_path = Path(checkpoint_path).expanduser().resolve()
        self.top_k = top_k
        (
            self.model,
            self.device,
            self.checkpoint,
        ) = load_policy_checkpoint(
            self.checkpoint_path,
            device=device,
        )

    def predict(self, table: TableState, actor: int) -> EngineDecision:
        if not 0 <= actor < len(table.players):
            raise ValueError(f"actor must be a valid player seat, got {actor}.")
        player = table.players[actor]
        effective_count = len(player.hand) + 3 * len(player.melds)
        if effective_count % 3 != 2:
            return EngineDecision(
                actor=actor,
                candidates=[],
                engine_name=self.name,
                engine_version=self.checkpoint.get("format"),
                diagnostics={"status": "not_draw_phase"},
            )

        torch = __import__("torch")
        legal_actions = legal_discard_actions(player.hand)
        if not legal_actions:
            return EngineDecision(
                actor=actor,
                candidates=[],
                engine_name=self.name,
                engine_version=self.checkpoint.get("format"),
                diagnostics={"status": "no_legal_discards"},
            )
        features = torch.tensor(
            [encode_feature_planes(table_to_policy_features(table, actor))],
            dtype=torch.float32,
            device=self.device,
        )
        legal_mask = torch.zeros(
            (1, ACTION_SIZE),
            dtype=torch.bool,
            device=self.device,
        )
        legal_mask[0, legal_actions] = True
        with torch.inference_mode():
            probabilities = torch.softmax(
                self.model(features, legal_mask),
                dim=1,
            )
        count = min(self.top_k, len(legal_actions))
        values, indices = probabilities.topk(count, dim=1)
        candidates = [
            DecisionCandidate(
                action_type="dahai",
                tile=action_index_to_tile(int(action)).to_mjai(),
                tile_kind=action_index_to_tile(int(action)).kind_index(),
                rank=rank,
                score=float(probability),
                source=self.name,
                raw={
                    "action_index": int(action),
                    "probability": float(probability),
                },
            )
            for rank, (action, probability) in enumerate(
                zip(indices[0].tolist(), values[0].tolist(), strict=True),
                start=1,
            )
        ]
        return EngineDecision(
            actor=actor,
            candidates=candidates,
            recommended_action=candidates[0],
            engine_name=self.name,
            engine_version=self.checkpoint.get("format"),
            confidence=candidates[0].score,
            diagnostics={
                "status": "ok",
                "device": str(self.device),
                "checkpoint_epoch": self.checkpoint.get("epoch"),
            },
        )
