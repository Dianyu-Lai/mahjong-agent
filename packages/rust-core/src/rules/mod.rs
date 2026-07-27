pub mod analyzer;
pub mod discards;
pub mod shanten;
pub mod ukeire;

pub use analyzer::{RuleAnalysisResult, RuleAnalyzer};
pub use discards::{analyze_discards, DiscardOption};
pub use shanten::{
    calculate_shanten, calculate_shanten_with_fixed_melds, tiles_to_counts34, ShantenResult,
};
pub use ukeire::{
    calculate_ukeire, calculate_ukeire_with_fixed_melds, find_waits, find_waits_with_fixed_melds,
    total_ukeire_tiles, Ukeire, Wait,
};
