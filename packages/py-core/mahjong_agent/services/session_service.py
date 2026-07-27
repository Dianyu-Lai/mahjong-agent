from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from mahjong_agent.agent.realtime_agent import (
    AgentAnalysisResult,
    RealtimeAgent,
    agent_analysis_to_dict,
)
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.state.table_state import TableState
from mahjong_agent.state.validator import ValidationIssue, validate_table_state


@dataclass(frozen=True, slots=True)
class SessionStepResult:
    event_index: int
    event_type: str
    actor: int
    validation_issues: list[ValidationIssue]
    agent_analysis: AgentAnalysisResult | None
    analysis_error: str | None = None


class MahjongSession:
    def __init__(
        self,
        *,
        actor: int = 0,
        agent: RealtimeAgent | None = None,
        validate: bool = True,
    ):
        self.actor = actor
        self.agent = agent or RealtimeAgent()
        self.validate = validate
        self.table = TableState()
        self.event_index = 0
        self.event_history: list[MjaiEvent] = []

    def apply_event(self, event: MjaiEvent) -> SessionStepResult:
        current_index = self.event_index
        self.event_history.append(event)
        self.event_index += 1

        try:
            self.table.update(event)
        except Exception as exc:  # pragma: no cover - defensive boundary
            return SessionStepResult(
                event_index=current_index,
                event_type=event.type,
                actor=self.actor,
                validation_issues=[],
                agent_analysis=None,
                analysis_error=f"state_update_failed: {exc}",
            )

        validation_issues = (
            validate_table_state(self.table) if self.validate else []
        )
        agent_analysis = None
        analysis_error = None

        if not 0 <= self.actor < len(self.table.players):
            analysis_error = f"invalid_actor: {self.actor}"
        elif not self.table.players[self.actor].hand:
            analysis_error = "hand_unavailable"
        else:
            try:
                agent_analysis = self.agent.analyze(
                    self.table,
                    self.actor,
                    event_history=self.event_history,
                )
            except Exception as exc:  # pragma: no cover - defensive boundary
                analysis_error = f"agent_analysis_failed: {exc}"

        return SessionStepResult(
            event_index=current_index,
            event_type=event.type,
            actor=self.actor,
            validation_issues=validation_issues,
            agent_analysis=agent_analysis,
            analysis_error=analysis_error,
        )

    def apply_raw_event(self, raw: dict) -> SessionStepResult:
        return self.apply_event(MjaiEvent.from_dict(raw))

    def reset(self) -> None:
        self.close()
        self.table = TableState()
        self.event_index = 0
        self.event_history = []

    def close(self) -> None:
        self.agent.close()

    def engine_status(self) -> dict:
        return self.agent.engine_status()

    def snapshot(self) -> dict:
        return {
            "actor": self.actor,
            "validate": self.validate,
            "event_index": self.event_index,
            "event_count": len(self.event_history),
            "last_event_type": (
                self.event_history[-1].type if self.event_history else None
            ),
            "table": {
                "bakaze": self.table.bakaze,
                "kyoku": self.table.kyoku,
                "honba": self.table.honba,
                "kyotaku": self.table.kyotaku,
                "oya": self.table.oya,
                "turn": self.table.turn,
                "wall_remaining": self.table.wall_remaining,
                "current_actor": self.table.current_actor,
                "observation_source": self.table.observation_source,
                "observation_coverage": {
                    "round_context": self.table.round_context_observed,
                    "scores": self.table.scores_observed,
                    "dora": self.table.dora_observed,
                    "public_events": self.table.public_events_observed,
                    "hands": sorted(self.table.observed_hands),
                },
                "dora_indicators": [
                    tile.to_mjai() for tile in self.table.dora_indicators
                ],
                "players": [
                    {
                        "seat": player.seat,
                        "hand": [tile.to_mjai() for tile in player.hand],
                        "discards": [
                            discard.tile.to_mjai()
                            for discard in player.discards
                        ],
                        "meld_count": len(player.melds),
                        "riichi_declared": player.riichi_declared,
                        "riichi_accepted": player.riichi_accepted,
                        "menzen": player.menzen,
                        "score": player.score,
                        "wind": player.wind,
                    }
                    for player in self.table.players
                ],
            },
        }


def run_session_events(
    events: Iterable[MjaiEvent],
    *,
    actor: int = 0,
    agent: RealtimeAgent | None = None,
    validate: bool = True,
) -> list[SessionStepResult]:
    session = MahjongSession(actor=actor, agent=agent, validate=validate)
    try:
        return [session.apply_event(event) for event in events]
    finally:
        session.close()


def session_step_result_to_dict(result: SessionStepResult) -> dict:
    return {
        "event_index": result.event_index,
        "event_type": result.event_type,
        "actor": result.actor,
        "validation_issues": [
            _validation_issue_to_dict(issue)
            for issue in result.validation_issues
        ],
        "agent_analysis": (
            agent_analysis_to_dict(result.agent_analysis)
            if result.agent_analysis is not None
            else None
        ),
        "analysis_error": result.analysis_error,
    }


def _validation_issue_to_dict(issue: ValidationIssue) -> dict:
    return {
        "code": issue.code,
        "message": issue.message,
        "severity": issue.severity,
    }
