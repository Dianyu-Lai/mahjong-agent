use crate::protocol::mjai::MjaiEvent;
use crate::protocol::tiles::HONORS;
use crate::protocol::Tile;
use crate::state::{Discard, Meld, PlayerState};

pub const INITIAL_WALL_REMAINING: u8 = 70;

#[derive(Clone, Debug, PartialEq)]
pub struct TableState {
    pub players: Vec<PlayerState>,
    pub bakaze: Option<String>,
    pub kyoku: Option<u8>,
    pub honba: u8,
    pub kyotaku: u8,
    pub oya: Option<usize>,
    pub turn: u32,
    pub dora_indicators: Vec<Tile>,
    pub visible_tiles: [u8; 34],
    pub wall_remaining: u8,
    pub last_event_type: Option<String>,
    pub current_actor: Option<usize>,
}

impl Default for TableState {
    fn default() -> Self {
        Self::new()
    }
}

impl TableState {
    pub fn new() -> Self {
        Self {
            players: (0..4).map(PlayerState::new).collect(),
            bakaze: None,
            kyoku: None,
            honba: 0,
            kyotaku: 0,
            oya: None,
            turn: 0,
            dora_indicators: Vec::new(),
            visible_tiles: [0; 34],
            wall_remaining: INITIAL_WALL_REMAINING,
            last_event_type: None,
            current_actor: None,
        }
    }

    pub fn update(&mut self, event: &MjaiEvent) {
        match event.event_type.as_str() {
            "start_kyoku" => self.update_start_kyoku(event),
            "tsumo" => self.update_tsumo(event),
            "dahai" => self.update_dahai(event),
            "reach" => self.update_reach(event),
            "reach_accepted" => self.update_reach_accepted(event),
            "dora" => self.update_dora(event),
            "chi" => self.add_open_meld(event, "chi"),
            "pon" => self.add_open_meld(event, "pon"),
            "daiminkan" => self.add_open_meld(event, "daiminkan"),
            "ankan" => self.update_ankan(event),
            "kakan" => self.update_kakan(event),
            _ => {}
        }
        self.last_event_type = Some(event.event_type.clone());
    }

    fn update_start_kyoku(&mut self, event: &MjaiEvent) {
        *self = TableState::new();
        self.bakaze = event.bakaze.clone();
        self.kyoku = event.kyoku;
        self.honba = event.honba.unwrap_or(0);
        self.kyotaku = event.kyotaku.unwrap_or(0);
        self.oya = event.oya;
        self.current_actor = event.oya;

        if let Some(scores) = &event.scores {
            for (seat, score) in scores.iter().take(4).enumerate() {
                self.players[seat].score = Some(*score);
            }
        }

        if let Some(oya) = event.oya {
            for player in &mut self.players {
                player.wind = Some(HONORS[(player.seat + 4 - oya) % 4].to_string());
            }
        }

        for (seat, hand) in event.tehais.iter().take(4).enumerate() {
            self.players[seat].hand = hand.clone();
        }

        if let Some(indicator) = event.dora_marker {
            self.add_dora_indicator(indicator);
        }
    }

    fn update_tsumo(&mut self, event: &MjaiEvent) {
        let (Some(actor), Some(tile)) = (event.actor, event.pai) else {
            return;
        };
        let Some(player) = self.players.get_mut(actor) else {
            return;
        };
        player.hand.push(tile);
        player.drawn_tile = Some(tile);
        self.current_actor = Some(actor);
        self.wall_remaining = self.wall_remaining.saturating_sub(1);
    }

    fn update_dahai(&mut self, event: &MjaiEvent) {
        let (Some(actor), Some(tile)) = (event.actor, event.pai) else {
            return;
        };
        let Some(player) = self.players.get_mut(actor) else {
            return;
        };
        player.remove_tile(tile, true);
        let tsumogiri = event
            .tsumogiri
            .unwrap_or_else(|| player.drawn_tile == Some(tile));
        player.discards.push(Discard {
            tile,
            tsumogiri,
            riichi_declaration: player.riichi_declared && !player.riichi_accepted,
        });
        player.drawn_tile = None;
        self.add_visible_tile(tile);
        self.current_actor = Some(actor);
        self.turn += 1;
    }

    fn update_reach(&mut self, event: &MjaiEvent) {
        let Some(actor) = event.actor else {
            return;
        };
        if let Some(player) = self.players.get_mut(actor) {
            player.riichi_declared = true;
            self.current_actor = Some(actor);
        }
    }

    fn update_reach_accepted(&mut self, event: &MjaiEvent) {
        let Some(actor) = event.actor else {
            return;
        };
        if let Some(player) = self.players.get_mut(actor) {
            player.riichi_accepted = true;
            if let Some(score) = player.score.as_mut() {
                *score -= 1000;
            }
            self.kyotaku = self.kyotaku.saturating_add(1);
            self.current_actor = Some(actor);
        }
    }

    fn update_dora(&mut self, event: &MjaiEvent) {
        if let Some(tile) = event.dora_marker.or(event.pai) {
            self.add_dora_indicator(tile);
        }
    }

    fn update_ankan(&mut self, event: &MjaiEvent) {
        let Some(actor) = event.actor else {
            return;
        };
        let Some(player) = self.players.get_mut(actor) else {
            return;
        };
        let tiles = event_meld_tiles(event, None);
        let removed_tiles = remove_tiles(
            player,
            if tiles.is_empty() {
                &event.consumed
            } else {
                &tiles
            },
        );
        let meld_tiles = if !removed_tiles.is_empty() {
            removed_tiles
        } else if !tiles.is_empty() {
            tiles
        } else {
            event.pai.into_iter().collect()
        };
        player.melds.push(Meld {
            meld_type: "ankan".to_string(),
            tiles: meld_tiles.clone(),
            actor,
            target: event.target,
        });
        for tile in meld_tiles {
            self.add_visible_tile(tile);
        }
        self.current_actor = Some(actor);
    }

    fn update_kakan(&mut self, event: &MjaiEvent) {
        let Some(actor) = event.actor else {
            return;
        };
        let Some(player) = self.players.get_mut(actor) else {
            return;
        };
        let added_tile = event.pai.or_else(|| event.consumed.first().copied());
        let visible_tile =
            added_tile.and_then(|tile| player.remove_tile(tile, true).or(Some(tile)));

        let mut upgraded = false;
        if let Some(tile) = visible_tile {
            for meld in &mut player.melds {
                if meld.meld_type == "pon"
                    && meld.tiles.iter().any(|candidate| candidate.same_kind(tile))
                {
                    meld.meld_type = "kakan".to_string();
                    meld.tiles.push(tile);
                    upgraded = true;
                    break;
                }
            }
            if !upgraded {
                player.melds.push(Meld {
                    meld_type: "kakan".to_string(),
                    tiles: vec![tile],
                    actor,
                    target: event.target,
                });
            }
            self.add_visible_tile(tile);
        }
        self.current_actor = Some(actor);
    }

    fn add_open_meld(&mut self, event: &MjaiEvent, meld_type: &str) {
        let Some(actor) = event.actor else {
            return;
        };
        let Some(player) = self.players.get_mut(actor) else {
            return;
        };
        let removed_tiles = remove_tiles(player, &event.consumed);
        let tiles = event_meld_tiles(event, Some(&removed_tiles));
        player.melds.push(Meld {
            meld_type: meld_type.to_string(),
            tiles,
            actor,
            target: event.target,
        });
        player.menzen = false;
        for tile in removed_tiles {
            self.add_visible_tile(tile);
        }
        self.current_actor = Some(actor);
    }

    fn add_dora_indicator(&mut self, tile: Tile) {
        self.dora_indicators.push(tile);
        self.add_visible_tile(tile);
    }

    fn add_visible_tile(&mut self, tile: Tile) {
        let index = tile.kind_index();
        self.visible_tiles[index] = self.visible_tiles[index].saturating_add(1);
    }
}

fn remove_tiles(player: &mut PlayerState, tiles: &[Tile]) -> Vec<Tile> {
    let mut removed = Vec::new();
    for tile in tiles {
        if let Some(tile) = player.remove_tile(*tile, true) {
            removed.push(tile);
        }
    }
    removed
}

fn event_meld_tiles(event: &MjaiEvent, removed_tiles: Option<&[Tile]>) -> Vec<Tile> {
    let mut tiles = Vec::new();
    if let Some(tile) = event.pai {
        tiles.push(tile);
    }
    tiles.extend_from_slice(removed_tiles.unwrap_or(&event.consumed));
    tiles
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::protocol::MjaiEvent;
    use serde_json::json;

    #[test]
    fn start_tsumo_and_dahai_update_state() {
        let mut table = TableState::new();
        table.update(
            &MjaiEvent::from_value(json!({
                "type": "start_kyoku",
                "oya": 0,
                "tehais": [["1m","2m","3m"], [], [], []],
                "scores": [25000,25000,25000,25000],
                "dora_marker": "E"
            }))
            .unwrap(),
        );
        assert_eq!(table.players[0].wind.as_deref(), Some("E"));
        assert_eq!(table.players[0].hand.len(), 3);
        assert_eq!(table.visible_tiles[27], 1);

        table.update(
            &MjaiEvent::from_value(json!({"type": "tsumo", "actor": 0, "pai": "4m"})).unwrap(),
        );
        assert_eq!(table.wall_remaining, 69);
        assert_eq!(table.players[0].hand.len(), 4);

        table.update(
            &MjaiEvent::from_value(json!({"type": "dahai", "actor": 0, "pai": "4m"})).unwrap(),
        );
        assert_eq!(table.turn, 1);
        assert_eq!(table.players[0].hand.len(), 3);
        assert_eq!(table.players[0].discards[0].tile.to_mjai(), "4m");
    }
}
