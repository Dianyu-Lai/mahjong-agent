use crate::error::Result;
use crate::protocol::Tile;
use crate::rules::shanten::{calculate_shanten_with_fixed_melds, ShantenResult};
use crate::rules::ukeire::{
    calculate_ukeire_with_fixed_melds, find_waits_with_fixed_melds, total_ukeire_tiles, Ukeire,
    Wait,
};
use std::cmp::Ordering;
use std::collections::HashSet;

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct DiscardOption {
    pub tile: Tile,
    pub shanten: ShantenResult,
    pub waits: Vec<Wait>,
    pub ukeire: Vec<Ukeire>,
    pub total_effective_tiles: u32,
}

pub fn analyze_discards(
    tiles: &[Tile],
    visible_counts34: Option<&[u8; 34]>,
    fixed_melds: usize,
) -> Result<Vec<DiscardOption>> {
    let visible_counts = visible_counts34.copied().unwrap_or([0; 34]);
    let mut seen = HashSet::new();
    let mut options = Vec::new();

    for (index, tile) in tiles.iter().copied().enumerate() {
        if !seen.insert(tile) {
            continue;
        }

        let mut remaining_hand = tiles.to_vec();
        remaining_hand.remove(index);
        let shanten = calculate_shanten_with_fixed_melds(&remaining_hand, fixed_melds)?;
        let mut post_discard_visible = visible_counts;
        let tile_kind = tile.kind_index();
        post_discard_visible[tile_kind] = post_discard_visible[tile_kind].saturating_add(1);

        let waits = if shanten.best == 0 {
            find_waits_with_fixed_melds(&remaining_hand, Some(&post_discard_visible), fixed_melds)?
        } else {
            Vec::new()
        };
        let ukeire = if shanten.best >= 1 {
            calculate_ukeire_with_fixed_melds(
                &remaining_hand,
                Some(&post_discard_visible),
                fixed_melds,
            )?
        } else {
            Vec::new()
        };
        let total_effective_tiles = if waits.is_empty() {
            total_ukeire_tiles(&ukeire)
        } else {
            waits.iter().map(|wait| wait.remaining as u32).sum()
        };
        options.push(DiscardOption {
            tile,
            shanten,
            waits,
            ukeire,
            total_effective_tiles,
        });
    }

    options.sort_by(compare_options);
    Ok(options)
}

fn compare_options(left: &DiscardOption, right: &DiscardOption) -> Ordering {
    left.shanten
        .best
        .cmp(&right.shanten.best)
        .then_with(|| right.total_effective_tiles.cmp(&left.total_effective_tiles))
        .then_with(|| left.tile.kind_index().cmp(&right.tile.kind_index()))
        .then_with(|| left.tile.is_red().cmp(&right.tile.is_red()))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn hand(values: &[&str]) -> Vec<Tile> {
        values.iter().map(|value| value.parse().unwrap()).collect()
    }

    #[test]
    fn ranks_drawn_junk_as_best_shape_discard() {
        let options = analyze_discards(
            &hand(&[
                "4m", "5m", "1p", "2p", "3p", "5p", "5p", "1s", "2s", "3s", "E", "E", "E", "9s",
            ]),
            None,
            0,
        )
        .unwrap();

        assert_eq!(options[0].tile.to_mjai(), "9s");
        assert_eq!(options[0].shanten.best, 0);
        assert_eq!(options[0].total_effective_tiles, 8);
    }

    #[test]
    fn validates_fixed_meld_count_through_shanten_boundary() {
        let error = analyze_discards(&hand(&["1m"]), None, 5).unwrap_err();
        assert!(error.to_string().contains("fixed_melds"));
    }
}
