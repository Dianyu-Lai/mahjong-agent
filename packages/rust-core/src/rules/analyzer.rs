use crate::error::{CoreError, Result};
use crate::rules::discards::{analyze_discards, DiscardOption};
use crate::rules::shanten::{calculate_shanten_with_fixed_melds, ShantenResult};
use crate::rules::ukeire::{
    calculate_ukeire_with_fixed_melds, find_waits_with_fixed_melds, total_ukeire_tiles, Ukeire,
    Wait,
};
use crate::state::TableState;

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RuleAnalysisResult {
    pub actor: usize,
    pub shanten: ShantenResult,
    pub waits: Vec<Wait>,
    pub ukeire: Vec<Ukeire>,
    pub total_ukeire: u32,
    pub discard_options: Vec<DiscardOption>,
}

#[derive(Clone, Copy, Debug, Default)]
pub struct RuleAnalyzer;

impl RuleAnalyzer {
    pub fn new() -> Self {
        Self
    }

    pub fn analyze_player(&self, table: &TableState, actor: usize) -> Result<RuleAnalysisResult> {
        let player = table
            .players
            .get(actor)
            .ok_or_else(|| CoreError::new(format!("actor must be a valid seat, got {actor}")))?;
        let fixed_melds = player.melds.len();
        let shanten = calculate_shanten_with_fixed_melds(&player.hand, fixed_melds)?;
        let effective_tile_count = player.hand.len() + 3 * fixed_melds;
        let is_draw_phase = effective_tile_count % 3 == 2;
        let discard_options = if shanten.best >= 0 && is_draw_phase {
            analyze_discards(&player.hand, Some(&table.visible_tiles), fixed_melds)?
        } else {
            Vec::new()
        };
        let waits = if shanten.best == 0 && !is_draw_phase {
            find_waits_with_fixed_melds(&player.hand, Some(&table.visible_tiles), fixed_melds)?
        } else {
            Vec::new()
        };
        let ukeire = if shanten.best >= 1 && !is_draw_phase {
            calculate_ukeire_with_fixed_melds(
                &player.hand,
                Some(&table.visible_tiles),
                fixed_melds,
            )?
        } else {
            Vec::new()
        };
        let total_ukeire = total_ukeire_tiles(&ukeire);

        Ok(RuleAnalysisResult {
            actor,
            shanten,
            waits,
            ukeire,
            total_ukeire,
            discard_options,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::protocol::Tile;

    fn hand(values: &[&str]) -> Vec<Tile> {
        values.iter().map(|value| value.parse().unwrap()).collect()
    }

    #[test]
    fn separates_draw_and_discard_phases() {
        let mut table = TableState::new();
        table.players[0].hand = hand(&[
            "4m", "5m", "1p", "2p", "3p", "5p", "5p", "1s", "2s", "3s", "E", "E", "E", "9s",
        ]);

        let draw_result = RuleAnalyzer::new().analyze_player(&table, 0).unwrap();
        assert!(draw_result.waits.is_empty());
        assert_eq!(draw_result.discard_options[0].tile.to_mjai(), "9s");

        table.players[0].hand.pop();
        let discard_result = RuleAnalyzer::new().analyze_player(&table, 0).unwrap();
        assert!(discard_result.discard_options.is_empty());
        assert_eq!(
            discard_result
                .waits
                .iter()
                .map(|wait| wait.tile_kind)
                .collect::<Vec<_>>(),
            vec![2, 5]
        );
    }
}
