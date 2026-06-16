from __future__ import annotations

from collections.abc import Iterable, Sequence
from pathlib import Path

from mahjong_agent.engines.base import EngineDecision
from mahjong_agent.engines.mjai_process import (
    MjaiBotDecisionEngine,
    MjaiProcessConfig,
    MjaiProcessError,
    MjaiProcessLifecycle,
)
from mahjong_agent.engines.mortal_protocol import (
    build_mortal_request,
    parse_engine_decision,
)
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.state.table_state import TableState


class MortalClientError(RuntimeError):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


class MortalClient:
    def __init__(
        self,
        command: Sequence[str] = (),
        *,
        cwd: str | Path | None = None,
        env: dict[str, str] | None = None,
        actor: int | None = None,
        timeout_seconds: float = 10.0,
        lifecycle: MjaiProcessLifecycle = "one-shot",
    ):
        self.command = tuple(command)
        self.cwd = Path(cwd) if cwd is not None else None
        self.env = dict(env) if env is not None else None
        self.actor = actor
        self.timeout_seconds = timeout_seconds
        self.lifecycle = lifecycle
        self._persistent_engine: MjaiBotDecisionEngine | None = None

    def build_input(self, table: TableState, actor: int) -> dict:
        request = build_mortal_request(table, actor)
        payload = request.to_payload()
        observation = payload["observation"]
        # Preserve the original skeleton fields while exposing the explicit M11
        # protocol envelope for future real Mortal integration.
        return {
            **payload,
            "hand": observation["hand"],
            "discards": observation["discards"],
            "dora_indicators": observation["dora_indicators"],
            "round": observation["round"],
        }

    def parse_output(self, payload: dict, actor: int) -> EngineDecision:
        return parse_engine_decision(payload, actor=actor)

    def predict(self, table: TableState, actor: int) -> EngineDecision:
        if not self.command:
            raise NotImplementedError(
                "MortalClient.predict requires an external command. "
                "Real Mortal protocol adaptation will be implemented later."
            )

        return self.predict_with_events(table, actor, event_history=[])

    def predict_with_events(
        self,
        table: TableState,
        actor: int,
        *,
        event_history: Iterable[MjaiEvent],
    ) -> EngineDecision:
        if not self.command:
            raise NotImplementedError(
                "MortalClient.predict requires an external command. "
                "Real Mortal protocol adaptation will be implemented later."
            )

        engine = self._engine_for_actor(actor)
        try:
            return engine.predict_with_events(
                table,
                actor,
                event_history=event_history,
            )
        except MjaiProcessError as exc:
            raise MortalClientError(exc.code, exc.message) from exc

    def close(self) -> None:
        if self._persistent_engine is not None:
            self._persistent_engine.close()
            self._persistent_engine = None

    def status_summary(self) -> dict:
        if self._persistent_engine is not None:
            return self._persistent_engine.status_summary()
        return {
            "lifecycle": self.lifecycle,
            "configured": bool(self.command),
            "status": "not_started" if self.command else "unavailable",
        }

    def _engine_for_actor(self, actor: int) -> MjaiBotDecisionEngine:
        if self.lifecycle == "persistent" and self._persistent_engine is not None:
            return self._persistent_engine

        engine = MjaiBotDecisionEngine(
            MjaiProcessConfig(
                command=self.command,
                cwd=self.cwd,
                env=self.env,
                actor=self.actor if self.actor is not None else actor,
                timeout_seconds=self.timeout_seconds,
                lifecycle=self.lifecycle,
            ),
            source="mortal",
        )
        if self.lifecycle == "persistent":
            self._persistent_engine = engine
        return engine
