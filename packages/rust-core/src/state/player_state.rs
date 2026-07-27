use crate::protocol::Tile;

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Discard {
    pub tile: Tile,
    pub tsumogiri: bool,
    pub riichi_declaration: bool,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Meld {
    pub meld_type: String,
    pub tiles: Vec<Tile>,
    pub actor: usize,
    pub target: Option<usize>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct PlayerState {
    pub seat: usize,
    pub hand: Vec<Tile>,
    pub discards: Vec<Discard>,
    pub melds: Vec<Meld>,
    pub riichi_declared: bool,
    pub riichi_accepted: bool,
    pub menzen: bool,
    pub score: Option<i32>,
    pub wind: Option<String>,
    pub drawn_tile: Option<Tile>,
}

impl PlayerState {
    pub fn new(seat: usize) -> Self {
        Self {
            seat,
            hand: Vec::new(),
            discards: Vec::new(),
            melds: Vec::new(),
            riichi_declared: false,
            riichi_accepted: false,
            menzen: true,
            score: None,
            wind: None,
            drawn_tile: None,
        }
    }

    pub fn remove_tile(&mut self, tile: Tile, allow_red_equivalent: bool) -> Option<Tile> {
        if let Some(index) = self.hand.iter().position(|candidate| *candidate == tile) {
            return Some(self.hand.remove(index));
        }
        if allow_red_equivalent {
            if let Some(index) = self
                .hand
                .iter()
                .position(|candidate| candidate.same_kind(tile))
            {
                return Some(self.hand.remove(index));
            }
        }
        None
    }
}
