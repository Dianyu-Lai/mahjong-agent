from __future__ import annotations

import json
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from mahjong_agent.engines.base import DecisionCandidate, EngineDecision
from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.state.table_state import TableState


class MortalClient:
    def __init__(self, command: Sequence[str], *, cwd: str | Path | None = None):
        self.command = tuple(command)
        self.cwd = Path(cwd) if cwd is not None else None

    def build_input(self, table: TableState, actor: int) -> dict:
        if not 0 <= actor < len(table.players):
            raise ValueError(f"actor must be a valid player seat, got {actor}.")

        return {
            "actor": actor,
            "hand": [tile.to_mjai() for tile in table.players[actor].hand],
            "discards": [
                [discard.tile.to_mjai() for discard in player.discards]
                for player in table.players
            ],
            "dora_indicators": [
                tile.to_mjai() for tile in table.dora_indicators
            ],
            "round": {
                "bakaze": table.bakaze,
                "kyoku": table.kyoku,
                "honba": table.honba,
                "kyotaku": table.kyotaku,
                "oya": table.oya,
                "turn": table.turn,
                "wall_remaining": table.wall_remaining,
                "current_actor": table.current_actor,
            },
        }

    def parse_output(self, payload: dict, actor: int) -> EngineDecision:
        raw_candidates = payload.get("candidates", [])
        if not isinstance(raw_candidates, list):
            raise ValueError("Mortal output 'candidates' must be a list.")

        candidates = []
        for index, raw_candidate in enumerate(raw_candidates, start=1):
            if not isinstance(raw_candidate, dict):
                raise ValueError("Each Mortal output candidate must be an object.")
            tile = raw_candidate.get("tile")
            if tile is not None and not isinstance(tile, str):
                raise ValueError("Candidate 'tile' must be a string or null.")

            candidates.append(
                DecisionCandidate(
                    action_type=str(raw_candidate.get("action_type", "")),
                    tile=tile,
                    tile_kind=_tile_kind(tile),
                    rank=int(raw_candidate.get("rank", index)),
                    score=_optional_float(raw_candidate.get("score")),
                    source=str(raw_candidate.get("source", "mortal")),
                    raw=dict(raw_candidate),
                )
            )

        return EngineDecision(actor=actor, candidates=candidates, raw=dict(payload))

    def predict(self, table: TableState, actor: int) -> EngineDecision:
        if not self.command:
            raise NotImplementedError(
                "MortalClient.predict requires an external command. "
                "Real Mortal protocol adaptation will be implemented later."
            )

        # TODO: Adapt this generic JSON stdin/stdout boundary to the real Mortal
        # protocol once the model command and expected wire format are selected.
        completed = subprocess.run(
            self.command,
            input=json.dumps(self.build_input(table, actor)) + "\n",
            cwd=self.cwd,
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode != 0:
            raise RuntimeError(
                "Mortal subprocess failed with exit code "
                f"{completed.returncode}: {completed.stderr.strip()}"
            )

        output = completed.stdout.strip()
        if not output:
            raise RuntimeError("Mortal subprocess produced no output.")
        try:
            payload: dict[str, Any] = json.loads(output)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Mortal subprocess output was not valid JSON: {exc}") from exc
        if not isinstance(payload, dict):
            raise ValueError("Mortal subprocess output must be a JSON object.")
        return self.parse_output(payload, actor)


def _tile_kind(tile: str | None) -> int | None:
    if tile is None:
        return None
    return Tile.from_mjai(tile).kind_index()


def _optional_float(value: object) -> float | None:
    if value is None:
        return None
    return float(value)
