use crate::error::Result;
use crate::protocol::Tile;
use crate::rules::shanten::{calculate_shanten_with_fixed_melds, tiles_to_counts34};

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Wait {
    pub tile_kind: usize,
    pub remaining: u8,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Ukeire {
    pub tile_kind: usize,
    pub remaining: u8,
    pub resulting_shanten: i32,
}

pub fn find_waits(tiles: &[Tile], visible_counts34: Option<&[u8; 34]>) -> Result<Vec<Wait>> {
    find_waits_with_fixed_melds(tiles, visible_counts34, 0)
}

pub fn find_waits_with_fixed_melds(
    tiles: &[Tile],
    visible_counts34: Option<&[u8; 34]>,
    fixed_melds: usize,
) -> Result<Vec<Wait>> {
    let own_counts = tiles_to_counts34(tiles, true)?;
    let visible_counts = visible_counts34.copied().unwrap_or([0; 34]);
    let mut waits = Vec::new();

    for tile_kind in 0..34 {
        let remaining = remaining_count(tile_kind, &own_counts, &visible_counts);
        if remaining == 0 {
            continue;
        }
        let mut candidate = tiles.to_vec();
        candidate.push(Tile::from_kind(tile_kind as u8)?);
        if calculate_shanten_with_fixed_melds(&candidate, fixed_melds)?.best == -1 {
            waits.push(Wait {
                tile_kind,
                remaining,
            });
        }
    }

    waits.sort_by_key(|wait| wait.tile_kind);
    Ok(waits)
}

pub fn calculate_ukeire(
    tiles: &[Tile],
    visible_counts34: Option<&[u8; 34]>,
) -> Result<Vec<Ukeire>> {
    calculate_ukeire_with_fixed_melds(tiles, visible_counts34, 0)
}

pub fn calculate_ukeire_with_fixed_melds(
    tiles: &[Tile],
    visible_counts34: Option<&[u8; 34]>,
    fixed_melds: usize,
) -> Result<Vec<Ukeire>> {
    let current_shanten = calculate_shanten_with_fixed_melds(tiles, fixed_melds)?.best;
    let own_counts = tiles_to_counts34(tiles, true)?;
    let visible_counts = visible_counts34.copied().unwrap_or([0; 34]);
    let mut ukeire = Vec::new();

    for tile_kind in 0..34 {
        let remaining = remaining_count(tile_kind, &own_counts, &visible_counts);
        if remaining == 0 {
            continue;
        }
        let mut candidate = tiles.to_vec();
        candidate.push(Tile::from_kind(tile_kind as u8)?);
        let resulting_shanten = calculate_shanten_with_fixed_melds(&candidate, fixed_melds)?.best;
        if resulting_shanten < current_shanten {
            ukeire.push(Ukeire {
                tile_kind,
                remaining,
                resulting_shanten,
            });
        }
    }

    ukeire.sort_by_key(|item| (item.resulting_shanten, item.tile_kind));
    Ok(ukeire)
}

pub fn total_ukeire_tiles(ukeire: &[Ukeire]) -> u32 {
    ukeire.iter().map(|item| item.remaining as u32).sum()
}

fn remaining_count(tile_kind: usize, own_counts: &[u8; 34], visible_counts: &[u8; 34]) -> u8 {
    4u8.saturating_sub(own_counts[tile_kind])
        .saturating_sub(visible_counts[tile_kind])
}

#[cfg(test)]
mod tests {
    use super::*;

    fn hand(values: &[&str]) -> Vec<Tile> {
        values.iter().map(|value| value.parse().unwrap()).collect()
    }

    #[test]
    fn finds_waits_for_tenpai() {
        let waits = find_waits(
            &hand(&[
                "1m", "2m", "3m", "4m", "5m", "6m", "7p", "8p", "9p", "2s", "2s", "E", "E",
            ]),
            None,
        )
        .unwrap();
        assert!(!waits.is_empty());
    }

    #[test]
    fn finds_waits_with_fixed_meld() {
        let waits = find_waits_with_fixed_melds(
            &hand(&["1p", "2p", "3p", "1s", "2s", "3s", "E", "E", "4m", "5m"]),
            None,
            1,
        )
        .unwrap();

        assert_eq!(
            waits.iter().map(|wait| wait.tile_kind).collect::<Vec<_>>(),
            vec![2, 5]
        );
    }
}
