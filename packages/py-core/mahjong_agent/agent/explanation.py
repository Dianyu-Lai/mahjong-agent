from __future__ import annotations

from mahjong_agent.engines.base import DecisionCandidate, EngineDecision
from mahjong_agent.engines.decision_guard import DecisionValidationResult
from mahjong_agent.protocol.tiles import kind_index_to_mjai
from mahjong_agent.rules.analyzer import RuleAnalysisResult


def build_explanation(
    rule_analysis: RuleAnalysisResult,
    engine_decision: EngineDecision | None,
    recommended_action: DecisionCandidate | None,
    engine_validation: DecisionValidationResult | None = None,
) -> str:
    parts = [_hand_status(rule_analysis)]
    parts.append(
        _recommendation_text(
            engine_decision,
            recommended_action,
            engine_validation,
        )
    )
    return " ".join(parts)


def _hand_status(rule_analysis: RuleAnalysisResult) -> str:
    best = rule_analysis.shanten.best
    if best == -1:
        return "Current hand is complete."
    if rule_analysis.discard_options:
        top = rule_analysis.discard_options[0]
        safety = next(
            (
                item
                for item in rule_analysis.discard_safety
                if item.tile == top.tile
            ),
            None,
        )
        defense = ""
        if safety is not None:
            opponents = ",".join(str(seat) for seat in safety.priority_opponents)
            defense = (
                f" Defensive evidence is {safety.priority_safety}"
                f" against priority opponents {opponents}."
            )
        advice = _discard_advice_summary(rule_analysis)
        return (
            "Current hand is in the draw phase with "
            f"{len(rule_analysis.discard_options)} shape discard options; "
            f"discarding {top.tile.to_mjai()} leaves {top.shanten.best}-shanten "
            f"with {top.total_effective_tiles} effective tiles."
            f"{defense}"
            f"{advice}"
        )
    if best == 0:
        if rule_analysis.waits:
            waits = ", ".join(
                kind_index_to_mjai(wait.tile_kind) for wait in rule_analysis.waits
            )
            value_summary = _wait_value_summary(rule_analysis)
            return (
                f"Current hand is tenpai with waits: {waits}."
                f"{value_summary}"
            )
        return "Current hand is tenpai with no visible waits."
    return (
        f"Current hand is {best}-shanten with "
        f"{rule_analysis.total_ukeire} total ukeire tiles."
    )


def _discard_advice_summary(rule_analysis: RuleAnalysisResult) -> str:
    advice = rule_analysis.discard_advice
    if advice is None or not advice.candidates:
        return ""
    top = advice.candidates[0]
    value = (
        f", supported value lower bound up to {top.best_point_lower_bound}"
        if top.best_point_lower_bound is not None
        else ", value lower bound unavailable"
    )
    pareto = "Pareto" if top.pareto else "weighted"
    return (
        f" {advice.profile.title()} multi-objective advice ranks "
        f"{top.tile.to_mjai()} first ({pareto}, safety "
        f"{top.priority_safety}{value}); its score is a configurable ranking, "
        "not a win or deal-in probability."
    )


def _wait_value_summary(rule_analysis: RuleAnalysisResult) -> str:
    current = next(
        (
            scenario
            for scenario in rule_analysis.wait_value_scenarios
            if scenario.name == "current"
        ),
        None,
    )
    if current is None:
        return ""
    values = [
        result.points.total_gain
        for estimate in current.estimates
        for result in (estimate.ron, estimate.tsumo)
        if result.status == "ok" and result.points is not None
    ]
    if not values:
        return " No supported-yaku point lower bound is available."
    return (
        " Supported-yaku point lower bound starts at "
        f"{min(values)} total gain."
    )


def _recommendation_text(
    engine_decision: EngineDecision | None,
    recommended_action: DecisionCandidate | None,
    engine_validation: DecisionValidationResult | None,
) -> str:
    if engine_validation is not None and not engine_validation.is_usable:
        reason = engine_validation.fallback_reason
        if reason:
            return f"Engine recommendation was ignored: {reason}"
        return f"Engine recommendation was ignored: {engine_validation.status}."

    if engine_decision is None or recommended_action is None:
        return "No engine recommendation is available."

    source = _source_label(recommended_action.source)
    action = recommended_action.action_type
    if action == "dahai" and recommended_action.tile is not None:
        return f"{source} engine recommends discarding {recommended_action.tile}."
    if recommended_action.tile is not None:
        return f"{source} engine recommends {action} {recommended_action.tile}."
    return f"{source} engine recommends {action}."


def _source_label(source: str) -> str:
    return source[:1].upper() + source[1:] if source else "Unknown"
