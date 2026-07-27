"""Rule analysis helpers for shanten, waits, and ukeire."""

from mahjong_agent.rules.analyzer import (
    RuleAnalyzer,
    RuleAnalysisResult,
    rule_analysis_to_dict,
)
from mahjong_agent.rules.discards import DiscardOption, analyze_discards
from mahjong_agent.rules.defense import (
    DiscardSafety,
    OpponentSafety,
    analyze_discard_safety,
    discard_safety_to_dict,
)
from mahjong_agent.rules.shanten import (
    ShantenResult,
    calculate_shanten,
    chiitoitsu_shanten,
    kokushi_shanten,
    normal_shanten,
    tiles_to_counts34,
)
from mahjong_agent.rules.scoring import (
    DoraCount,
    PointResult,
    calculate_points,
    count_dora,
    dora_from_indicator,
    point_result_to_dict,
)
from mahjong_agent.rules.hand_value import (
    HandValueResult,
    WinningContext,
    Yaku,
    evaluate_hand_value,
    hand_value_result_to_dict,
)
from mahjong_agent.rules.hand_value import (
    HandValueResult,
    WinningContext,
    Yaku,
    evaluate_hand_value,
    hand_value_result_to_dict,
)
from mahjong_agent.rules.scoring import (
    DoraCount,
    PointResult,
    calculate_points,
    count_dora,
    dora_from_indicator,
    point_result_to_dict,
)
from mahjong_agent.rules.ukeire import (
    Ukeire,
    Wait,
    calculate_ukeire,
    find_waits,
    total_ukeire_tiles,
)

__all__ = [
    "RuleAnalysisResult",
    "RuleAnalyzer",
    "DiscardOption",
    "DiscardSafety",
    "OpponentSafety",
    "DoraCount",
    "PointResult",
    "HandValueResult",
    "WinningContext",
    "Yaku",
    "HandValueResult",
    "WinningContext",
    "Yaku",
    "DoraCount",
    "PointResult",
    "ShantenResult",
    "Ukeire",
    "Wait",
    "calculate_shanten",
    "calculate_points",
    "count_dora",
    "calculate_points",
    "count_dora",
    "analyze_discards",
    "analyze_discard_safety",
    "calculate_ukeire",
    "chiitoitsu_shanten",
    "find_waits",
    "discard_safety_to_dict",
    "dora_from_indicator",
    "evaluate_hand_value",
    "evaluate_hand_value",
    "dora_from_indicator",
    "kokushi_shanten",
    "normal_shanten",
    "point_result_to_dict",
    "hand_value_result_to_dict",
    "hand_value_result_to_dict",
    "point_result_to_dict",
    "rule_analysis_to_dict",
    "tiles_to_counts34",
    "total_ukeire_tiles",
]
