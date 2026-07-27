from __future__ import annotations

from mahjong_agent.agent.realtime_agent import (
    AgentAnalysisResult,
    agent_analysis_to_dict,
)
from mahjong_agent.engines.base import DecisionCandidate
from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.rules.analyzer import RuleAnalysisResult, rule_analysis_to_dict
from mahjong_agent.services.session_service import SessionStepResult
from mahjong_agent.state.table_state import TableState
from mahjong_agent.view.table_view import table_state_to_view


def session_step_result_to_view(
    result: SessionStepResult, table: TableState | None = None
) -> dict:
    return {
        "event_index": result.event_index,
        "event_type": result.event_type,
        "actor": result.actor,
        "validation_issues": [
            {
                "code": issue.code,
                "message": issue.message,
                "severity": issue.severity,
            }
            for issue in result.validation_issues
        ],
        "table": (
            table_state_to_view(table, actor=result.actor)
            if table is not None
            else None
        ),
        "agent_analysis": _agent_analysis_to_view(result.agent_analysis),
        "summary": _summary(result),
    }


def _agent_analysis_to_view(result: AgentAnalysisResult | None) -> dict | None:
    if result is None:
        return None

    rule_analysis = _rule_analysis_to_view(result.rule_analysis)
    return {
        "actor": result.actor,
        "rule_analysis": rule_analysis,
        "shanten": rule_analysis["shanten"],
        "waits": rule_analysis["waits"],
        "wait_value_scenarios": rule_analysis["wait_value_scenarios"],
        "ukeire": rule_analysis["ukeire"],
        "total_ukeire": rule_analysis["total_ukeire"],
        "discard_options": rule_analysis["discard_options"],
        "discard_advice": rule_analysis["discard_advice"],
        "recommended_action": _candidate_to_view(result.recommended_action),
        "engine_decision": (
            agent_analysis_to_dict(result)["engine_decision"]
        ),
        "engine_validation": agent_analysis_to_dict(result)["engine_validation"],
        "engine_advice_comparison": result.engine_advice_comparison,
        "explanation": result.explanation,
    }


def _rule_analysis_to_view(result: RuleAnalysisResult) -> dict:
    data = rule_analysis_to_dict(result)
    best = data["shanten"]["best"]
    data["shanten"]["label"] = "tenpai" if best == 0 else f"{best}-shanten"
    return data


def _candidate_to_view(candidate: DecisionCandidate | None) -> dict | None:
    if candidate is None:
        return None
    return {
        "action_type": candidate.action_type,
        "tile": _tile_text(candidate.tile),
        "tile_kind": candidate.tile_kind,
        "rank": candidate.rank,
        "score": candidate.score,
        "source": candidate.source,
    }


def _summary(result: SessionStepResult) -> str:
    parts = [f"event={result.event_type}", f"actor={result.actor}"]
    if result.agent_analysis is not None:
        shanten = result.agent_analysis.rule_analysis.shanten.best
        parts.append(f"shanten={shanten}")
        parts.append(
            f"recommendation={_recommendation_text(result.agent_analysis.recommended_action)}"
        )
        if result.agent_analysis.engine_validation is not None:
            parts.append(
                f"engine_validation={result.agent_analysis.engine_validation.status}"
            )
    elif result.analysis_error is not None:
        parts.append(f"analysis={result.analysis_error}")
    else:
        parts.append("analysis=none")
    return " ".join(parts)


def _recommendation_text(candidate: DecisionCandidate | None) -> str:
    if candidate is None:
        return "none"
    tile = _tile_text(candidate.tile)
    if tile is None:
        return candidate.action_type
    return f"{candidate.action_type} {tile}"


def _tile_text(tile: Tile | str | None) -> str | None:
    if tile is None:
        return None
    if isinstance(tile, str):
        return tile
    return tile.to_mjai()
