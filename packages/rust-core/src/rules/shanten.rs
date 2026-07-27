use crate::error::{CoreError, Result};
use crate::protocol::Tile;
use std::collections::{HashMap, HashSet};

pub const HAND_TYPE_NORMAL: &str = "normal";
pub const HAND_TYPE_CHIITOITSU: &str = "chiitoitsu";
pub const HAND_TYPE_KOKUSHI: &str = "kokushi";
pub const SPECIAL_HAND_SHANTEN_UNAVAILABLE: i32 = 99;
pub const YAOCHU_INDICES: [usize; 13] = [0, 8, 9, 17, 18, 26, 27, 28, 29, 30, 31, 32, 33];

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ShantenResult {
    pub normal: i32,
    pub chiitoitsu: i32,
    pub kokushi: i32,
    pub best: i32,
    pub best_types: Vec<String>,
}

pub fn tiles_to_counts34(tiles: &[Tile], strict: bool) -> Result<[u8; 34]> {
    let mut counts = [0u8; 34];
    for tile in tiles {
        let index = tile.kind_index();
        counts[index] += 1;
        if strict && counts[index] > 4 {
            return Err(CoreError::new(format!(
                "tile kind {index} appears more than four times"
            )));
        }
    }
    Ok(counts)
}

pub fn calculate_shanten(tiles: &[Tile]) -> Result<ShantenResult> {
    calculate_shanten_with_fixed_melds(tiles, 0)
}

pub fn calculate_shanten_with_fixed_melds(
    tiles: &[Tile],
    fixed_melds: usize,
) -> Result<ShantenResult> {
    if fixed_melds > 4 {
        return Err(CoreError::new(format!(
            "fixed_melds must be between 0 and 4, got {fixed_melds}"
        )));
    }
    let counts = tiles_to_counts34(tiles, true)?;
    let normal = normal_shanten_with_fixed_melds(&counts, fixed_melds);
    let (chiitoitsu, kokushi) = if fixed_melds == 0 {
        (chiitoitsu_shanten(&counts), kokushi_shanten(&counts))
    } else {
        (
            SPECIAL_HAND_SHANTEN_UNAVAILABLE,
            SPECIAL_HAND_SHANTEN_UNAVAILABLE,
        )
    };
    let best = normal.min(chiitoitsu).min(kokushi);
    let mut best_types = Vec::new();
    if normal == best {
        best_types.push(HAND_TYPE_NORMAL.to_string());
    }
    if chiitoitsu == best {
        best_types.push(HAND_TYPE_CHIITOITSU.to_string());
    }
    if kokushi == best {
        best_types.push(HAND_TYPE_KOKUSHI.to_string());
    }

    Ok(ShantenResult {
        normal,
        chiitoitsu,
        kokushi,
        best,
        best_types,
    })
}

pub fn chiitoitsu_shanten(counts34: &[u8; 34]) -> i32 {
    let pairs = counts34.iter().filter(|count| **count >= 2).count() as i32;
    let distinct = counts34.iter().filter(|count| **count > 0).count() as i32;
    6 - pairs + 0.max(7 - distinct)
}

pub fn kokushi_shanten(counts34: &[u8; 34]) -> i32 {
    let unique_yaochu = YAOCHU_INDICES
        .iter()
        .filter(|index| counts34[**index] > 0)
        .count() as i32;
    let has_pair = YAOCHU_INDICES.iter().any(|index| counts34[*index] >= 2) as i32;
    13 - unique_yaochu - has_pair
}

pub fn normal_shanten(counts34: &[u8; 34]) -> i32 {
    normal_shanten_with_fixed_melds(counts34, 0)
}

fn normal_shanten_with_fixed_melds(counts34: &[u8; 34], fixed_melds: usize) -> i32 {
    let mut memo = HashMap::new();
    let mut best = normal_shanten_with_pair_choice(*counts34, 0, fixed_melds, &mut memo);

    for index in 0..34 {
        if counts34[index] >= 2 {
            let mut counts = *counts34;
            counts[index] -= 2;
            best = best.min(normal_shanten_with_pair_choice(
                counts,
                1,
                fixed_melds,
                &mut memo,
            ));
        }
    }

    best
}

fn normal_shanten_with_pair_choice(
    counts34: [u8; 34],
    pair: i32,
    fixed_melds: usize,
    memo: &mut HashMap<[u8; 34], Vec<(u8, u8)>>,
) -> i32 {
    let concealed_meld_slots = 4usize.saturating_sub(fixed_melds);
    let mut best = 8 - 2 * fixed_melds as i32 - pair;
    for (melds, taatsu) in extract_melds_and_taatsu(counts34, memo) {
        let melds = melds as usize;
        if melds > concealed_meld_slots {
            continue;
        }
        let capped_taatsu = (taatsu as usize).min(concealed_meld_slots - melds);
        let total_melds = fixed_melds + melds;
        best = best.min(8 - 2 * total_melds as i32 - capped_taatsu as i32 - pair);
    }
    best
}

fn extract_melds_and_taatsu(
    counts34: [u8; 34],
    memo: &mut HashMap<[u8; 34], Vec<(u8, u8)>>,
) -> Vec<(u8, u8)> {
    if let Some(cached) = memo.get(&counts34) {
        return cached.clone();
    }

    let Some(first) = counts34.iter().position(|count| *count > 0) else {
        return vec![(0, 0)];
    };

    let mut results: HashSet<(u8, u8)> = HashSet::new();

    let mut counts = counts34;
    counts[first] -= 1;
    add_subresults(counts, 0, 0, memo, &mut results);

    if counts34[first] >= 3 {
        let mut counts = counts34;
        counts[first] -= 3;
        add_subresults(counts, 1, 0, memo, &mut results);
    }

    if can_start_sequence(first) && counts34[first + 1] > 0 && counts34[first + 2] > 0 {
        let mut counts = counts34;
        counts[first] -= 1;
        counts[first + 1] -= 1;
        counts[first + 2] -= 1;
        add_subresults(counts, 1, 0, memo, &mut results);
    }

    if counts34[first] >= 2 {
        let mut counts = counts34;
        counts[first] -= 2;
        add_subresults(counts, 0, 1, memo, &mut results);
    }

    if can_start_adjacent_taatsu(first) && counts34[first + 1] > 0 {
        let mut counts = counts34;
        counts[first] -= 1;
        counts[first + 1] -= 1;
        add_subresults(counts, 0, 1, memo, &mut results);
    }

    if can_start_skip_taatsu(first) && counts34[first + 2] > 0 {
        let mut counts = counts34;
        counts[first] -= 1;
        counts[first + 2] -= 1;
        add_subresults(counts, 0, 1, memo, &mut results);
    }

    let values: Vec<(u8, u8)> = results.into_iter().collect();
    memo.insert(counts34, values.clone());
    values
}

fn add_subresults(
    counts34: [u8; 34],
    meld_delta: u8,
    taatsu_delta: u8,
    memo: &mut HashMap<[u8; 34], Vec<(u8, u8)>>,
    results: &mut HashSet<(u8, u8)>,
) {
    for (melds, taatsu) in extract_melds_and_taatsu(counts34, memo) {
        results.insert((melds + meld_delta, taatsu + taatsu_delta));
    }
}

fn suit_rank(index: usize) -> Option<(usize, usize)> {
    if index <= 26 {
        Some((index / 9, index % 9))
    } else {
        None
    }
}

fn can_start_sequence(index: usize) -> bool {
    matches!(suit_rank(index), Some((_, rank)) if rank <= 6)
}

fn can_start_adjacent_taatsu(index: usize) -> bool {
    matches!(suit_rank(index), Some((_, rank)) if rank <= 7)
}

fn can_start_skip_taatsu(index: usize) -> bool {
    matches!(suit_rank(index), Some((_, rank)) if rank <= 6)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn hand(values: &[&str]) -> Vec<Tile> {
        values.iter().map(|value| value.parse().unwrap()).collect()
    }

    #[test]
    fn detects_complete_hand() {
        let result = calculate_shanten(&hand(&[
            "1m", "2m", "3m", "4m", "5m", "6m", "7p", "8p", "9p", "2s", "2s", "2s", "E", "E",
        ]))
        .unwrap();
        assert_eq!(result.best, -1);
        assert!(result.best_types.contains(&"normal".to_string()));
    }

    #[test]
    fn detects_tenpai_hand() {
        let result = calculate_shanten(&hand(&[
            "1m", "2m", "3m", "4m", "5m", "6m", "7p", "8p", "9p", "2s", "2s", "E", "E",
        ]))
        .unwrap();
        assert_eq!(result.best, 0);
    }

    #[test]
    fn fixed_meld_supports_complete_and_tenpai_hands() {
        let complete = calculate_shanten_with_fixed_melds(
            &hand(&[
                "1p", "2p", "3p", "1s", "2s", "3s", "E", "E", "E", "5m", "5m",
            ]),
            1,
        )
        .unwrap();
        let tenpai = calculate_shanten_with_fixed_melds(
            &hand(&["1p", "2p", "3p", "1s", "2s", "3s", "E", "E", "4m", "5m"]),
            1,
        )
        .unwrap();

        assert_eq!(complete.best, -1);
        assert_eq!(tenpai.best, 0);
        assert_eq!(tenpai.chiitoitsu, SPECIAL_HAND_SHANTEN_UNAVAILABLE);
        assert_eq!(tenpai.kokushi, SPECIAL_HAND_SHANTEN_UNAVAILABLE);
    }
}
