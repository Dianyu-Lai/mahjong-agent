from __future__ import annotations

from dataclasses import dataclass, field

from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.protocol.tiles import HONORS, Tile
from mahjong_agent.state.player_state import Discard, Meld, PlayerState


INITIAL_WALL_REMAINING = 70


@dataclass(slots=True)
class TableState:
    players: list[PlayerState] = field(
        default_factory=lambda: [PlayerState(seat=i) for i in range(4)]
    )
    bakaze: str | None = None
    kyoku: int | None = None
    honba: int = 0
    kyotaku: int = 0
    oya: int | None = None
    turn: int = 0
    dora_indicators: list[Tile] = field(default_factory=list)
    visible_tiles: dict[int, int] = field(default_factory=dict)
    wall_remaining: int = INITIAL_WALL_REMAINING
    last_event: MjaiEvent | None = None
    current_actor: int | None = None
    observation_source: str = "unknown"
    round_context_observed: bool = False
    scores_observed: bool = False
    dora_observed: bool = False
    public_events_observed: bool = False
    observed_hands: set[int] = field(default_factory=set)

    def update(self, event: MjaiEvent) -> None:
        handler = getattr(self, f"_update_{event.type}", None)
        if handler is not None:
            handler(event)
        else:
            # TODO: Support remaining mjai events as the state model grows.
            pass
        self.last_event = event

    def _update_start_kyoku(self, event: MjaiEvent) -> None:
        self.players = [PlayerState(seat=i) for i in range(4)]
        self.bakaze = event.bakaze
        self.kyoku = event.kyoku
        self.honba = event.honba or 0
        self.kyotaku = event.kyotaku or 0
        self.oya = event.oya
        self.turn = 0
        self.current_actor = event.oya
        self.dora_indicators = []
        self.visible_tiles = {}
        self.wall_remaining = INITIAL_WALL_REMAINING
        self.observation_source = "authoritative_mjai"
        self.round_context_observed = all(
            key in event.raw
            for key in ("bakaze", "kyoku", "honba", "kyotaku", "oya")
        )
        self.scores_observed = (
            "scores" in event.raw
            and isinstance(event.raw["scores"], list)
            and len(event.raw["scores"]) >= 4
        )
        self.dora_observed = (
            "dora_marker" in event.raw and event.dora_marker is not None
        )
        self.public_events_observed = True
        self.observed_hands = {
            seat
            for seat, hand in enumerate(event.tehais[:4])
            if hand
        }

        if event.scores is not None:
            for seat, score in enumerate(event.scores[:4]):
                self.players[seat].score = score

        if event.oya is not None:
            for player in self.players:
                player.wind = HONORS[(player.seat - event.oya) % 4]

        for seat, hand in enumerate(event.tehais[:4]):
            self.players[seat].hand = list(hand)

        if event.dora_marker is not None:
            self._add_dora_indicator(event.dora_marker)

    def _update_tsumo(self, event: MjaiEvent) -> None:
        if event.actor is None or event.pai is None:
            return
        if (player := self._player_for_actor(event.actor)) is None:
            return
        player.hand.append(event.pai)
        player.drawn_tile = event.pai
        self.current_actor = event.actor
        if self.wall_remaining > 0:
            self.wall_remaining -= 1

    def _update_dahai(self, event: MjaiEvent) -> None:
        if event.actor is None or event.pai is None:
            return
        if (player := self._player_for_actor(event.actor)) is None:
            return
        player.remove_tile(event.pai)

        tsumogiri = event.tsumogiri
        if tsumogiri is None:
            tsumogiri = player.drawn_tile is not None and player.drawn_tile == event.pai

        player.discards.append(
            Discard(
                tile=event.pai,
                tsumogiri=bool(tsumogiri),
                riichi_declaration=player.riichi_declared
                and not player.riichi_accepted,
            )
        )
        player.drawn_tile = None
        self._add_visible_tile(event.pai)
        self.current_actor = event.actor
        self.turn += 1

    def _update_reach(self, event: MjaiEvent) -> None:
        if event.actor is None:
            return
        if (player := self._player_for_actor(event.actor)) is None:
            return
        player.riichi_declared = True
        self.current_actor = event.actor

    def _update_reach_accepted(self, event: MjaiEvent) -> None:
        if event.actor is None:
            return
        if (player := self._player_for_actor(event.actor)) is None:
            return
        player.riichi_accepted = True
        if player.score is not None:
            player.score -= 1000
        self.kyotaku += 1
        self.current_actor = event.actor

    def _update_dora(self, event: MjaiEvent) -> None:
        indicator = event.dora_marker or event.pai
        if indicator is not None:
            self._add_dora_indicator(indicator)
            self.dora_observed = True

    def _update_chi(self, event: MjaiEvent) -> None:
        self._add_open_meld(event, "chi")

    def _update_pon(self, event: MjaiEvent) -> None:
        self._add_open_meld(event, "pon")

    def _update_daiminkan(self, event: MjaiEvent) -> None:
        self._add_open_meld(event, "daiminkan")

    def _update_ankan(self, event: MjaiEvent) -> None:
        if event.actor is None:
            return
        if (player := self._player_for_actor(event.actor)) is None:
            return

        tiles = self._event_meld_tiles(event)
        removed_tiles = self._remove_tiles(player, tiles or event.consumed)
        meld_tiles = removed_tiles or tiles
        if not meld_tiles and event.pai is not None:
            meld_tiles = [event.pai]

        player.melds.append(
            Meld(type="ankan", tiles=meld_tiles, actor=event.actor, target=event.target)
        )
        for tile in meld_tiles:
            self._add_visible_tile(tile)
        self.current_actor = event.actor

    def _update_kakan(self, event: MjaiEvent) -> None:
        if event.actor is None:
            return
        if (player := self._player_for_actor(event.actor)) is None:
            return

        added_tile = event.pai or (event.consumed[0] if event.consumed else None)
        removed_tile = player.remove_tile(added_tile) if added_tile is not None else None
        visible_tile = removed_tile or added_tile

        upgraded = False
        if visible_tile is not None:
            for meld in player.melds:
                if meld.type == "pon" and any(tile.same_kind(visible_tile) for tile in meld.tiles):
                    meld.type = "kakan"
                    meld.tiles.append(visible_tile)
                    upgraded = True
                    break

        if not upgraded:
            # TODO: Some logs may omit the original pon context. Keep replay moving.
            tiles = [tile for tile in [visible_tile] if tile is not None]
            player.melds.append(
                Meld(type="kakan", tiles=tiles, actor=event.actor, target=event.target)
            )

        if visible_tile is not None:
            self._add_visible_tile(visible_tile)
        self.current_actor = event.actor

    def _add_dora_indicator(self, tile: Tile) -> None:
        self.dora_indicators.append(tile)
        self._add_visible_tile(tile)

    def _add_visible_tile(self, tile: Tile) -> None:
        index = tile.kind_index()
        self.visible_tiles[index] = self.visible_tiles.get(index, 0) + 1

    def _add_open_meld(self, event: MjaiEvent, meld_type: str) -> None:
        if event.actor is None:
            return
        if (player := self._player_for_actor(event.actor)) is None:
            return

        removed_tiles = self._remove_tiles(player, event.consumed)
        tiles = self._event_meld_tiles(event, removed_tiles=removed_tiles)
        player.melds.append(
            Meld(type=meld_type, tiles=tiles, actor=event.actor, target=event.target)
        )
        player.menzen = False
        for tile in removed_tiles:
            self._add_visible_tile(tile)
        self.current_actor = event.actor

    @staticmethod
    def _remove_tiles(player: PlayerState, tiles: list[Tile]) -> list[Tile]:
        removed = []
        for tile in tiles:
            if (removed_tile := player.remove_tile(tile)) is not None:
                removed.append(removed_tile)
        return removed

    @staticmethod
    def _event_meld_tiles(
        event: MjaiEvent, *, removed_tiles: list[Tile] | None = None
    ) -> list[Tile]:
        tiles = []
        if event.pai is not None:
            tiles.append(event.pai)
        tiles.extend(removed_tiles if removed_tiles is not None else event.consumed)
        return tiles

    def _player_for_actor(self, actor: int) -> PlayerState | None:
        if 0 <= actor < len(self.players):
            return self.players[actor]
        return None
