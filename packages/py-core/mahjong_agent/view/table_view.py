from __future__ import annotations

from mahjong_agent.protocol.tiles import kind_index_to_mjai
from mahjong_agent.state.player_state import Discard, Meld, PlayerState
from mahjong_agent.state.table_state import TableState


def table_state_to_view(table: TableState, *, actor: int = 0) -> dict:
    return {
        "round": {
            "bakaze": table.bakaze,
            "kyoku": table.kyoku,
            "honba": table.honba,
            "kyotaku": table.kyotaku,
            "oya": table.oya,
            "turn": table.turn,
            "wall_remaining": table.wall_remaining,
        },
        "dora_indicators": [tile.to_mjai() for tile in table.dora_indicators],
        "players": [_player_to_view(player) for player in table.players],
        "actor": actor,
        "current_actor": table.current_actor,
        "observation": {
            "source": table.observation_source,
            "round_context": table.round_context_observed,
            "scores": table.scores_observed,
            "dora": table.dora_observed,
            "public_events": table.public_events_observed,
            "hands": sorted(table.observed_hands),
        },
        "visible_tiles": _visible_tiles_to_view(table.visible_tiles),
    }


def _player_to_view(player: PlayerState) -> dict:
    return {
        "seat": player.seat,
        "wind": player.wind,
        "score": player.score,
        "hand": [tile.to_mjai() for tile in player.hand],
        "hand_count": len(player.hand),
        "discards": [_discard_to_view(discard) for discard in player.discards],
        "melds": [_meld_to_view(meld) for meld in player.melds],
        "riichi_declared": player.riichi_declared,
        "riichi_accepted": player.riichi_accepted,
        "menzen": player.menzen,
    }


def _discard_to_view(discard: Discard) -> dict:
    return {
        "tile": discard.tile.to_mjai(),
        "tsumogiri": discard.tsumogiri,
        "riichi_declaration": discard.riichi_declaration,
    }


def _meld_to_view(meld: Meld) -> dict:
    return {
        "type": meld.type,
        "tiles": [tile.to_mjai() for tile in meld.tiles],
        "actor": meld.actor,
        "target": meld.target,
    }


def _visible_tiles_to_view(visible_tiles: dict[int, int]) -> dict:
    return {
        kind_index_to_mjai(tile_kind): count
        for tile_kind, count in sorted(visible_tiles.items())
        if 0 <= tile_kind < 34
    }
