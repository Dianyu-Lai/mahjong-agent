"""Rule analysis helpers for shanten, waits, and ukeire."""

from mahjong_agent.rules.analyzer import (
    RuleAnalyzer,
    RuleAnalysisResult,
    rule_analysis_to_dict,
)
from mahjong_agent.rules.discards import DiscardOption, analyze_discards
from mahjong_agent.rules.decision_fusion import (
    DecisionFusionConfig,
    DiscardAdviceCandidate,
    DiscardDecisionAdvice,
    FusionMetric,
    FusionWeights,
    build_discard_decision_advice,
    discard_decision_advice_to_dict,
)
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
from mahjong_agent.rules.ukeire import (
    Ukeire,
    Wait,
    calculate_ukeire,
    find_waits,
    total_ukeire_tiles,
)
from mahjong_agent.rules.wait_value import (
    WaitValueContext,
    WaitValueEstimate,
    WaitValueScenario,
    evaluate_wait_value_scenarios,
    evaluate_wait_values,
    wait_value_estimate_to_dict,
    wait_value_scenario_to_dict,
)

__all__ = [
    "RuleAnalysisResult",
    "RuleAnalyzer",
    "DiscardOption",
    "DiscardAdviceCandidate",
    "DiscardDecisionAdvice",
    "DiscardSafety",
    "OpponentSafety",
    "DoraCount",
    "DecisionFusionConfig",
    "FusionMetric",
    "FusionWeights",
    "PointResult",
    "HandValueResult",
    "WinningContext",
    "Yaku",
    "ShantenResult",
    "Ukeire",
    "Wait",
    "WaitValueContext",
    "WaitValueEstimate",
    "WaitValueScenario",
    "calculate_shanten",
    "calculate_points",
    "count_dora",
    "analyze_discards",
    "analyze_discard_safety",
    "build_discard_decision_advice",
    "calculate_ukeire",
    "chiitoitsu_shanten",
    "find_waits",
    "discard_safety_to_dict",
    "discard_decision_advice_to_dict",
    "dora_from_indicator",
    "evaluate_hand_value",
    "evaluate_wait_value_scenarios",
    "evaluate_wait_values",
    "kokushi_shanten",
    "normal_shanten",
    "point_result_to_dict",
    "hand_value_result_to_dict",
    "rule_analysis_to_dict",
    "tiles_to_counts34",
    "total_ukeire_tiles",
    "wait_value_estimate_to_dict",
    "wait_value_scenario_to_dict",
]
