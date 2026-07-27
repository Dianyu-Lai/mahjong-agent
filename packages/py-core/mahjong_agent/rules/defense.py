from __future__ import annotations

from dataclasses import dataclass

from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.state.player_state import PlayerState
from mahjong_agent.state.table_state import TableState


SAFETY_ORDER = {
    "no_evidence": 0,
    "weak_evidence": 1,
    "strong_evidence": 2,
    "confirmed_safe": 3,
}


@dataclass(frozen=True, slots=True)
class OpponentSafety:
    opponent: int
    threat: str
    safety: str
    evidence: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class DiscardSafety:
    tile: Tile
    priority_safety: str
    priority_opponents: tuple[int, ...]
    opponents: tuple[OpponentSafety, ...]


def analyze_discard_safety(
    table: TableState,
    actor: int,
    discard_tiles: list[Tile],
) -> list[DiscardSafety]:
    """Return deterministic defensive evidence for each physical discard.

    This is deliberately not a deal-in probability model. It reports only
    evidence available from the reconstructed table: genbutsu, simple suji,
    honor visibility, and whether an opponent has declared riichi or opened
    their hand.
    """

    if not 0 <= actor < len(table.players):
        raise ValueError(f"actor must be a valid player seat, got {actor}.")

    opponents = [player for player in table.players if player.seat != actor]
    priority_opponents = [
        player
        for player in opponents
        if _threat_label(player) in {"riichi", "open"}
    ]
    if not priority_opponents:
        priority_opponents = opponents
    priority_seats = tuple(player.seat for player in priority_opponents)

    results = []
    for tile in discard_tiles:
        per_opponent = tuple(
            _safety_against(table, opponent, tile) for opponent in opponents
        )
        priority_evidence = [
            item for item in per_opponent if item.opponent in priority_seats
        ]
        priority_safety = min(
            (item.safety for item in priority_evidence),
            key=SAFETY_ORDER.__getitem__,
            default="no_evidence",
        )
        results.append(
            DiscardSafety(
                tile=tile,
                priority_safety=priority_safety,
                priority_opponents=priority_seats,
                opponents=per_opponent,
            )
        )
    return results


def discard_safety_to_dict(result: DiscardSafety) -> dict:
    return {
        "tile": result.tile.to_mjai(),
        "tile_kind": result.tile.kind_index(),
        "priority_safety": result.priority_safety,
        "priority_opponents": list(result.priority_opponents),
        "opponents": [
            {
                "opponent": item.opponent,
                "threat": item.threat,
                "safety": item.safety,
                "evidence": list(item.evidence),
            }
            for item in result.opponents
        ],
    }


def _safety_against(
    table: TableState,
    opponent: PlayerState,
    tile: Tile,
) -> OpponentSafety:
    evidence: list[str] = []
    public_visible = table.visible_tiles.get(tile.kind_index(), 0)
    discarded_kinds = {discard.tile.kind_index() for discard in opponent.discards}

    if tile.kind_index() in discarded_kinds:
        return OpponentSafety(
            opponent=opponent.seat,
            threat=_threat_label(opponent),
            safety="confirmed_safe",
            evidence=("genbutsu",),
        )

    if public_visible >= 3:
        return OpponentSafety(
            opponent=opponent.seat,
            threat=_threat_label(opponent),
            safety="confirmed_safe",
            evidence=("fourth_copy",),
        )

    if tile.is_honor():
        if public_visible == 2:
            evidence.append("honor_three_copies_accounted")
            safety = "strong_evidence"
        elif public_visible == 1:
            evidence.append("honor_two_copies_accounted")
            safety = "weak_evidence"
        else:
            safety = "no_evidence"
    else:
        suji = _suji_evidence(tile, discarded_kinds)
        evidence.extend(suji)
        if "double_suji" in suji:
            safety = "strong_evidence"
        elif "suji" in suji:
            safety = "weak_evidence"
        else:
            safety = "no_evidence"

    return OpponentSafety(
        opponent=opponent.seat,
        threat=_threat_label(opponent),
        safety=safety,
        evidence=tuple(evidence),
    )


def _threat_label(player: PlayerState) -> str:
    if player.riichi_declared or player.riichi_accepted:
        return "riichi"
    if not player.menzen or any(meld.type != "ankan" for meld in player.melds):
        return "open"
    return "none"


def _suji_evidence(tile: Tile, discarded_kinds: set[int]) -> list[str]:
    if tile.is_honor() or tile.rank is None:
        return []

    suit_offset = {"m": 0, "p": 9, "s": 18}[tile.suit]
    anchor_ranks = {
        1: (4,),
        2: (5,),
        3: (6,),
        4: (1, 7),
        5: (2, 8),
        6: (3, 9),
        7: (4,),
        8: (5,),
        9: (6,),
    }[tile.rank]
    matches = sum(
        suit_offset + anchor_rank - 1 in discarded_kinds
        for anchor_rank in anchor_ranks
    )
    if len(anchor_ranks) == 2 and matches == 2:
        return ["double_suji"]
    if matches:
        return ["suji"]
    return []
