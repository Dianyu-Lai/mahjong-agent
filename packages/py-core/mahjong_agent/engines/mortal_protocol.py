from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from mahjong_agent.engines.base import DecisionCandidate, EngineDecision
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.state.table_state import TableState


PROTOCOL_VERSION = "mahjong-agent.mortal.v0"
SUPPORTED_ACTION_TYPES = {
    "dahai",
    "reach",
    "chi",
    "pon",
    "kan",
    "ankan",
    "kakan",
    "hora",
    "pass",
}


class MortalProtocolError(ValueError):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        raw: dict[str, Any] | None = None,
    ):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.raw = raw

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "raw": self.raw,
        }


@dataclass(frozen=True, slots=True)
class MortalRequest:
    actor: int
    observation: dict[str, Any]
    events: list[dict[str, Any]]
    protocol: str = PROTOCOL_VERSION

    def to_payload(self) -> dict[str, Any]:
        return {
            "protocol": self.protocol,
            "actor": self.actor,
            "observation": self.observation,
            "events": self.events,
        }


@dataclass(frozen=True, slots=True)
class MortalAction:
    action_type: str
    tile: str | None = None
    rank: int | None = None
    score: float | None = None
    raw: dict[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class MortalResponse:
    actions: list[MortalAction]
    actor: int | None = None
    raw: dict[str, Any] | None = None


def build_mortal_request(
    table: TableState,
    actor: int,
    *,
    event_history: Iterable[MjaiEvent] | None = None,
) -> MortalRequest:
    if not 0 <= actor < len(table.players):
        raise ValueError(f"actor must be a valid player seat, got {actor}.")

    events = [
        dict(event.raw) if event.raw else {"type": event.type}
        for event in event_history or []
    ]
    return MortalRequest(
        actor=actor,
        observation=_table_observation(table, actor),
        events=events,
    )


def parse_mortal_response(payload: dict[str, Any]) -> MortalResponse:
    if not isinstance(payload, dict):
        raise MortalProtocolError(
            "invalid_response",
            "Mortal response must be a JSON object.",
        )

    raw_actions = _raw_actions(payload)
    actions = [
        _parse_action(raw_action, index)
        for index, raw_action in enumerate(raw_actions, start=1)
    ]
    actor = payload.get("actor")
    if actor is not None and not isinstance(actor, int):
        raise MortalProtocolError(
            "invalid_actor",
            "Mortal response 'actor' must be an integer when present.",
            raw=payload,
        )
    return MortalResponse(actions=actions, actor=actor, raw=dict(payload))


def mortal_response_to_engine_decision(
    response: MortalResponse,
    *,
    actor: int,
) -> EngineDecision:
    if response.actor is not None and response.actor != actor:
        raise MortalProtocolError(
            "actor_mismatch",
            f"Mortal response actor {response.actor} did not match requested actor {actor}.",
            raw=response.raw,
        )

    candidates = [
        DecisionCandidate(
            action_type=action.action_type,
            tile=action.tile,
            tile_kind=_tile_kind(action.tile),
            rank=action.rank or index,
            score=action.score,
            source="mortal",
            raw=action.raw,
        )
        for index, action in enumerate(response.actions, start=1)
    ]
    return EngineDecision(actor=actor, candidates=candidates, raw=response.raw)


def parse_engine_decision(payload: dict[str, Any], *, actor: int) -> EngineDecision:
    return mortal_response_to_engine_decision(
        parse_mortal_response(payload),
        actor=actor,
    )


def _table_observation(table: TableState, actor: int) -> dict[str, Any]:
    return {
        "hand": [tile.to_mjai() for tile in table.players[actor].hand],
        "discards": [
            [discard.tile.to_mjai() for discard in player.discards]
            for player in table.players
        ],
        "melds": [
            [
                {
                    "type": meld.type,
                    "actor": meld.actor,
                    "target": meld.target,
                    "tiles": [tile.to_mjai() for tile in meld.tiles],
                }
                for meld in player.melds
            ]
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


def _raw_actions(payload: dict[str, Any]) -> list[Any]:
    raw_actions = payload.get("actions")
    if raw_actions is None:
        raw_actions = payload.get("candidates")
    if not isinstance(raw_actions, list):
        raise MortalProtocolError(
            "invalid_actions",
            "Mortal response must contain an 'actions' list.",
            raw=payload,
        )
    return raw_actions


def _parse_action(raw_action: Any, rank: int) -> MortalAction:
    if not isinstance(raw_action, dict):
        raise MortalProtocolError(
            "invalid_action",
            "Each Mortal action must be an object.",
        )

    action_type = raw_action.get("type", raw_action.get("action_type"))
    if not isinstance(action_type, str) or not action_type:
        raise MortalProtocolError(
            "missing_action",
            "Each Mortal action must include a non-empty 'type' or 'action_type'.",
            raw=raw_action,
        )
    if action_type not in SUPPORTED_ACTION_TYPES:
        raise MortalProtocolError(
            "unsupported_action",
            f"Unsupported Mortal action type: {action_type}",
            raw=raw_action,
        )

    tile = raw_action.get("tile")
    if tile is not None and not isinstance(tile, str):
        raise MortalProtocolError(
            "invalid_tile",
            "Mortal action 'tile' must be a string or null.",
            raw=raw_action,
        )

    return MortalAction(
        action_type=action_type,
        tile=tile,
        rank=_parse_rank(raw_action.get("rank"), rank, raw_action),
        score=_parse_optional_score(raw_action.get("score"), raw_action),
        raw=dict(raw_action),
    )


def _parse_rank(value: Any, default: int, raw: dict[str, Any]) -> int:
    if value is None:
        return default
    if isinstance(value, bool):
        raise MortalProtocolError(
            "invalid_rank",
            "Mortal action 'rank' must be an integer.",
            raw=raw,
        )
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise MortalProtocolError(
            "invalid_rank",
            "Mortal action 'rank' must be an integer.",
            raw=raw,
        ) from exc


def _parse_optional_score(value: Any, raw: dict[str, Any]) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool):
        raise MortalProtocolError(
            "invalid_score",
            "Mortal action 'score' must be numeric when present.",
            raw=raw,
        )
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise MortalProtocolError(
            "invalid_score",
            "Mortal action 'score' must be numeric when present.",
            raw=raw,
        ) from exc


def _tile_kind(tile: str | None) -> int | None:
    if tile is None:
        return None
    try:
        return Tile.from_mjai(tile).kind_index()
    except ValueError:
        return None
