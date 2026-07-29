from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mahjong_agent.protocol.tiles import HONORS, Tile
from mahjong_agent.state.player_state import Discard, Meld
from mahjong_agent.state.table_state import TableState


OBSERVATION_SCHEMA = "passive_table_observation_v1"
COVERAGE_KEYS = {
    "round_context",
    "scores",
    "dora",
    "public_events",
}
COVERAGE_KEYS = {
    "round_context",
    "scores",
    "dora",
    "public_events",
}


def load_table_observation(path: str | Path) -> dict:
    resolved = Path(path).expanduser().resolve()
    value = json.loads(resolved.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("Table observation JSON must be an object.")
    return value


def observed_table_from_dict(
    value: dict[str, Any],
    *,
    hand: list[Tile],
    actor: int,
) -> TableState:
    if value.get("schema") != OBSERVATION_SCHEMA:
        raise ValueError(f"Table observation schema must be {OBSERVATION_SCHEMA}.")
    if not 0 <= actor < 4:
        raise ValueError("actor must be in [0, 4).")
    coverage = value.get("coverage")
    if not isinstance(coverage, dict):
        raise ValueError("Table observation requires explicit coverage.")
    unknown_coverage = set(coverage) - COVERAGE_KEYS
    if unknown_coverage:
        raise ValueError(
            "Table observation contains unknown coverage keys: "
            + ", ".join(sorted(unknown_coverage))
        )
    if any(
        not isinstance(coverage.get(key, False), bool)
        for key in COVERAGE_KEYS
    ):
        raise ValueError("Table observation coverage values must be booleans.")
    unknown_coverage = set(coverage) - COVERAGE_KEYS
    if unknown_coverage:
        raise ValueError(
            "Table observation contains unknown coverage keys: "
            + ", ".join(sorted(unknown_coverage))
        )
    if any(
        not isinstance(coverage.get(key, False), bool)
        for key in COVERAGE_KEYS
    ):
        raise ValueError("Table observation coverage values must be booleans.")

    table = TableState()
    table.observation_source = "passive_screen_with_context"
    table.players[actor].hand = list(hand)
    table.observed_hands = {actor}

    round_data = value.get("round")
    if coverage.get("round_context"):
        required = ("bakaze", "kyoku", "honba", "kyotaku", "oya")
        if not isinstance(round_data, dict) or any(
            key not in round_data for key in required
        ):
            raise ValueError("Observed round context is incomplete.")
        table.bakaze = round_data["bakaze"]
        table.kyoku = int(round_data["kyoku"])
        table.honba = int(round_data["honba"])
        table.kyotaku = int(round_data["kyotaku"])
        table.oya = int(round_data["oya"])
        table.wall_remaining = int(round_data.get("wall_remaining", 70))
        table.round_context_observed = (
            table.bakaze in HONORS[:4] and 0 <= table.oya < 4
        )
        if table.round_context_observed:
            for player in table.players:
                player.wind = HONORS[(player.seat - table.oya) % 4]

    scores = value.get("scores")
    if coverage.get("scores"):
        if (
            not isinstance(scores, list)
            or len(scores) != 4
            or any(isinstance(score, bool) or not isinstance(score, int) for score in scores)
        ):
            raise ValueError("Observed scores must contain four integers.")
        for seat, score in enumerate(scores):
            table.players[seat].score = score
        table.scores_observed = True

    dora = value.get("dora_indicators")
    if coverage.get("dora"):
        if not isinstance(dora, list) or not dora:
            raise ValueError("Observed dora indicators must be a non-empty list.")
        for tile_text in dora:
            table._add_dora_indicator(Tile.from_mjai(tile_text))
        table.dora_observed = True

    players = value.get("players")
    if coverage.get("public_events"):
        if not isinstance(players, list) or len(players) != 4:
            raise ValueError("Observed public events require all four players.")
        by_seat = {item.get("seat"): item for item in players if isinstance(item, dict)}
        if set(by_seat) != {0, 1, 2, 3}:
            raise ValueError("Observed players must contain seats 0-3.")
        for seat, item in by_seat.items():
            if any(key not in item for key in ("discards", "melds", "riichi")):
                raise ValueError(
                    "Each observed player requires discards, melds, and riichi."
                )
            player = table.players[seat]
            player.discards = [
                Discard(tile=Tile.from_mjai(tile_text))
                for tile_text in item["discards"]
            ]
            player.melds = [
                Meld(
                    type=meld["type"],
                    tiles=[Tile.from_mjai(tile) for tile in meld["tiles"]],
                    actor=seat,
                    target=meld.get("target"),
                )
                for meld in item["melds"]
            ]
            player.menzen = not any(
                meld.type != "ankan" for meld in player.melds
            )
            player.riichi_declared = bool(item["riichi"])
            player.riichi_accepted = bool(item["riichi"])
            for discard in player.discards:
                table._add_visible_tile(discard.tile)
            for meld in player.melds:
                for tile in meld.tiles:
                    table._add_visible_tile(tile)
        table.public_events_observed = True
    return table
