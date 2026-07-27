use crate::error::{CoreError, Result};
use serde::{Deserialize, Serialize};
use std::str::FromStr;

pub const HONORS: [&str; 7] = ["E", "S", "W", "N", "P", "F", "C"];

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub struct Tile {
    kind: u8,
    red: bool,
}

impl Tile {
    pub fn from_kind(kind: u8) -> Result<Self> {
        if kind < 34 {
            Ok(Self { kind, red: false })
        } else {
            Err(CoreError::new(format!(
                "tile kind must be 0-33, got {kind}"
            )))
        }
    }

    pub fn suited(suit: char, rank: u8, red: bool) -> Result<Self> {
        if !(1..=9).contains(&rank) {
            return Err(CoreError::new(format!("rank must be 1-9, got {rank}")));
        }
        if red && rank != 5 {
            return Err(CoreError::new("only fives can be red tiles"));
        }

        let base = match suit {
            'm' => 0,
            'p' => 9,
            's' => 18,
            _ => return Err(CoreError::new(format!("unknown suit: {suit}"))),
        };
        Ok(Self {
            kind: base + rank - 1,
            red,
        })
    }

    pub fn honor(value: &str) -> Result<Self> {
        let index = HONORS
            .iter()
            .position(|honor| *honor == value)
            .ok_or_else(|| CoreError::new(format!("unknown honor: {value}")))?;
        Ok(Self {
            kind: 27 + index as u8,
            red: false,
        })
    }

    pub fn kind_index(self) -> usize {
        self.kind as usize
    }

    pub fn is_red(self) -> bool {
        self.red
    }

    pub fn same_kind(self, other: Tile) -> bool {
        self.kind == other.kind
    }

    pub fn is_honor(self) -> bool {
        self.kind >= 27
    }

    pub fn is_terminal(self) -> bool {
        self.kind < 27 && matches!(self.kind % 9, 0 | 8)
    }

    pub fn is_yaochu(self) -> bool {
        self.is_honor() || self.is_terminal()
    }

    pub fn to_mjai(self) -> String {
        if self.kind >= 27 {
            return HONORS[(self.kind - 27) as usize].to_string();
        }

        let suit = match self.kind / 9 {
            0 => 'm',
            1 => 'p',
            _ => 's',
        };
        let rank = self.kind % 9 + 1;
        let rank_text = if self.red {
            "0".to_string()
        } else {
            rank.to_string()
        };
        format!("{rank_text}{suit}")
    }
}

impl FromStr for Tile {
    type Err = CoreError;

    fn from_str(value: &str) -> Result<Self> {
        if HONORS.contains(&value) {
            return Tile::honor(value);
        }

        let red_suffix = value.ends_with('r');
        let base = if red_suffix {
            &value[..value.len() - 1]
        } else {
            value
        };
        if base.len() != 2 {
            return Err(CoreError::new(format!("invalid mjai tile: {value}")));
        }

        let bytes = base.as_bytes();
        let rank_char = bytes[0] as char;
        let suit = bytes[1] as char;
        let mut red = red_suffix;
        let mut rank = rank_char
            .to_digit(10)
            .ok_or_else(|| CoreError::new(format!("invalid tile rank: {value}")))?
            as u8;
        if rank == 0 {
            rank = 5;
            red = true;
        }
        Tile::suited(suit, rank, red)
    }
}

pub fn kind_index_to_mjai(kind: usize) -> Result<String> {
    if kind > 33 {
        return Err(CoreError::new(format!("kind must be 0-33, got {kind}")));
    }
    Ok(Tile::from_kind(kind as u8)?.to_mjai())
}

pub fn counts34_to_mjai_list(counts34: &[u8; 34]) -> Vec<String> {
    let mut tiles = Vec::new();
    for (kind, count) in counts34.iter().enumerate() {
        for _ in 0..*count {
            tiles.push(
                Tile {
                    kind: kind as u8,
                    red: false,
                }
                .to_mjai(),
            );
        }
    }
    tiles
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_regular_red_and_honor_tiles() {
        assert_eq!("5m".parse::<Tile>().unwrap().kind_index(), 4);
        assert_eq!("0p".parse::<Tile>().unwrap().to_mjai(), "0p");
        assert_eq!("5sr".parse::<Tile>().unwrap().to_mjai(), "0s");
        assert_eq!("E".parse::<Tile>().unwrap().kind_index(), 27);
    }
}
