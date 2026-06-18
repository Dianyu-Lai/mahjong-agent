from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mahjong_agent.agent.realtime_agent import RealtimeAgent
from mahjong_agent.engines.config import (
    EngineConfigError,
    EngineRuntimeConfig,
    build_decision_engine,
    normalize_engine_config,
    parse_engine_command,
)
from mahjong_agent.engines.decision_guard import decision_validation_to_dict
from mahjong_agent.engines.mjai_process import MjaiProcessLifecycle
from mahjong_agent.services.session_service import MahjongSession
from mahjong_agent.sources.replay_source import ReplayEventSource


SMOKE_VALIDATION_STATUSES = (
    "valid",
    "not_applicable",
    "unsupported",
    "illegal",
    "engine_error",
    "unavailable",
)
MORTAL_SMOKE_COMMAND_ENV = "MAHJONG_AGENT_MORTAL_SMOKE_COMMAND"
MORTAL_SMOKE_LIFECYCLE_ENV = "MAHJONG_AGENT_MORTAL_SMOKE_LIFECYCLE"
MORTAL_SMOKE_TIMEOUT_ENV = "MAHJONG_AGENT_MORTAL_SMOKE_TIMEOUT"
MORTAL_SMOKE_REPLAY_ENV = "MAHJONG_AGENT_MORTAL_SMOKE_REPLAY"
MORTAL_SMOKE_CWD_ENV = "MAHJONG_AGENT_MORTAL_SMOKE_CWD"


class MortalSmokeError(RuntimeError):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


@dataclass(frozen=True, slots=True)
class MortalSmokeConfig:
    command: tuple[str, ...]
    replay_path: str | Path
    actor: int = 0
    engine_kind: str = "mjai-process"
    lifecycle: MjaiProcessLifecycle = "one-shot"
    timeout_seconds: float = 5.0
    validate: bool = True
    cwd: str | Path | None = None


@dataclass(frozen=True, slots=True)
class MortalSmokeResult:
    ok: bool
    engine_kind: str
    lifecycle: str
    actor: int
    replay_path: str
    command: list[str]
    events_applied: int = 0
    predictions_attempted: int = 0
    usable_decisions: int = 0
    invalid_decisions: int = 0
    unsupported_decisions: int = 0
    unavailable_decisions: int = 0
    not_applicable_decisions: int = 0
    engine_error_decisions: int = 0
    validation_status_counts: dict[str, int] = field(default_factory=dict)
    latest_engine_validation_status: str | None = None
    latest_engine_diagnostic: str | None = None
    latest_stderr: str | None = None
    engine_status: dict[str, Any] = field(default_factory=dict)
    analysis_errors: list[str] = field(default_factory=list)
    configuration_error: dict[str, str] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "engine_kind": self.engine_kind,
            "lifecycle": self.lifecycle,
            "actor": self.actor,
            "replay_path": self.replay_path,
            "command": self.command,
            "events_applied": self.events_applied,
            "predictions_attempted": self.predictions_attempted,
            "usable_decisions": self.usable_decisions,
            "invalid_decisions": self.invalid_decisions,
            "unsupported_decisions": self.unsupported_decisions,
            "unavailable_decisions": self.unavailable_decisions,
            "not_applicable_decisions": self.not_applicable_decisions,
            "engine_error_decisions": self.engine_error_decisions,
            "validation_status_counts": dict(self.validation_status_counts),
            "latest_engine_validation_status": self.latest_engine_validation_status,
            "latest_engine_diagnostic": self.latest_engine_diagnostic,
            "latest_stderr": self.latest_stderr,
            "engine_status": dict(self.engine_status),
            "analysis_errors": list(self.analysis_errors),
            "configuration_error": self.configuration_error,
        }


def run_mortal_smoke(
    config: MortalSmokeConfig | EngineRuntimeConfig | dict[str, Any],
) -> MortalSmokeResult:
    smoke_config = _normalize_smoke_config(config)
    try:
        engine_config = EngineRuntimeConfig(
            kind=smoke_config.engine_kind,
            command=smoke_config.command,
            cwd=smoke_config.cwd,
            actor=smoke_config.actor,
            timeout_seconds=smoke_config.timeout_seconds,
            lifecycle=smoke_config.lifecycle,
        )
        engine = build_decision_engine(engine_config, allow_external=True)
    except EngineConfigError as exc:
        return _configuration_error_result(smoke_config, exc)

    session = MahjongSession(
        actor=smoke_config.actor,
        agent=RealtimeAgent(engine=engine),
        validate=smoke_config.validate,
    )
    stats = _SmokeStats()
    try:
        for event in ReplayEventSource(str(smoke_config.replay_path)).events():
            result = session.apply_event(event)
            stats.events_applied += 1
            if result.analysis_error is not None and not _is_bootstrap_analysis_gap(
                event.type,
                result.analysis_error,
            ):
                stats.analysis_errors.append(result.analysis_error)
            analysis = result.agent_analysis
            if analysis is None or analysis.engine_validation is None:
                continue
            stats.record_validation(analysis.engine_validation)
            if analysis.engine_decision is not None:
                stats.record_stderr(analysis.engine_decision.raw)
    finally:
        engine_status = session.engine_status()
        session.close()

    return stats.to_result(
        smoke_config,
        engine_status=engine_status,
    )


def mortal_smoke_config_from_env(
    *,
    actor: int = 0,
    engine_kind: str = "mortal",
    default_replay: str = "examples/simple_round.jsonl",
) -> MortalSmokeConfig | None:
    command_text = os.environ.get(MORTAL_SMOKE_COMMAND_ENV)
    if not command_text:
        return None
    timeout_text = os.environ.get(MORTAL_SMOKE_TIMEOUT_ENV, "3.0")
    try:
        timeout_seconds = float(timeout_text)
    except ValueError as exc:
        raise MortalSmokeError(
            "invalid_timeout",
            f"{MORTAL_SMOKE_TIMEOUT_ENV} must be numeric.",
        ) from exc
    lifecycle = os.environ.get(MORTAL_SMOKE_LIFECYCLE_ENV, "persistent")
    if lifecycle not in {"one-shot", "persistent"}:
        raise MortalSmokeError(
            "invalid_lifecycle",
            f"{MORTAL_SMOKE_LIFECYCLE_ENV} must be one-shot or persistent.",
        )
    return MortalSmokeConfig(
        command=parse_engine_command(command_text),
        replay_path=os.environ.get(MORTAL_SMOKE_REPLAY_ENV, default_replay),
        actor=actor,
        engine_kind=engine_kind,
        lifecycle=lifecycle,  # type: ignore[arg-type]
        timeout_seconds=timeout_seconds,
        cwd=os.environ.get(MORTAL_SMOKE_CWD_ENV),
    )


@dataclass(slots=True)
class _SmokeStats:
    events_applied: int = 0
    predictions_attempted: int = 0
    usable_decisions: int = 0
    invalid_decisions: int = 0
    unsupported_decisions: int = 0
    unavailable_decisions: int = 0
    not_applicable_decisions: int = 0
    engine_error_decisions: int = 0
    validation_status_counts: dict[str, int] = field(
        default_factory=lambda: {status: 0 for status in SMOKE_VALIDATION_STATUSES}
    )
    latest_engine_validation_status: str | None = None
    latest_engine_diagnostic: str | None = None
    latest_stderr: str | None = None
    analysis_errors: list[str] = field(default_factory=list)

    def record_validation(self, validation: Any) -> None:
        self.predictions_attempted += 1
        data = decision_validation_to_dict(validation)
        status = data["status"]
        self.validation_status_counts[status] = (
            self.validation_status_counts.get(status, 0) + 1
        )
        self.latest_engine_validation_status = status
        self.latest_engine_diagnostic = _validation_diagnostic(data)

        if data["is_usable"]:
            self.usable_decisions += 1
        elif status == "unsupported":
            self.unsupported_decisions += 1
            self.invalid_decisions += 1
        elif status == "unavailable":
            self.unavailable_decisions += 1
            self.invalid_decisions += 1
        elif status == "not_applicable":
            self.not_applicable_decisions += 1
        elif status == "engine_error":
            self.engine_error_decisions += 1
            self.invalid_decisions += 1
        else:
            self.invalid_decisions += 1

    def record_stderr(self, raw: dict[str, Any] | None) -> None:
        if not isinstance(raw, dict):
            return
        stderr = raw.get("stderr")
        if isinstance(stderr, str) and stderr:
            self.latest_stderr = _tail(stderr)

    def to_result(
        self,
        config: MortalSmokeConfig,
        *,
        engine_status: dict[str, Any],
    ) -> MortalSmokeResult:
        ok = (
            self.events_applied > 0
            and not self.analysis_errors
            and self.predictions_attempted > 0
            and self.invalid_decisions == 0
            and self.engine_error_decisions == 0
            and self.unavailable_decisions == 0
        )
        return MortalSmokeResult(
            ok=ok,
            engine_kind=config.engine_kind,
            lifecycle=config.lifecycle,
            actor=config.actor,
            replay_path=str(config.replay_path),
            command=list(config.command),
            events_applied=self.events_applied,
            predictions_attempted=self.predictions_attempted,
            usable_decisions=self.usable_decisions,
            invalid_decisions=self.invalid_decisions,
            unsupported_decisions=self.unsupported_decisions,
            unavailable_decisions=self.unavailable_decisions,
            not_applicable_decisions=self.not_applicable_decisions,
            engine_error_decisions=self.engine_error_decisions,
            validation_status_counts=dict(self.validation_status_counts),
            latest_engine_validation_status=self.latest_engine_validation_status,
            latest_engine_diagnostic=self.latest_engine_diagnostic,
            latest_stderr=self.latest_stderr,
            engine_status=dict(engine_status),
            analysis_errors=list(self.analysis_errors),
        )


def _normalize_smoke_config(
    config: MortalSmokeConfig | EngineRuntimeConfig | dict[str, Any],
) -> MortalSmokeConfig:
    if isinstance(config, MortalSmokeConfig):
        return config
    if isinstance(config, EngineRuntimeConfig):
        replay_path = getattr(config, "replay_path", None)
        if replay_path is None:
            raise MortalSmokeError(
                "missing_replay",
                "Mortal smoke config requires a replay path.",
            )
        return MortalSmokeConfig(
            command=config.command,
            replay_path=replay_path,
            actor=config.actor or 0,
            engine_kind=config.kind,
            lifecycle=config.lifecycle,
            timeout_seconds=config.timeout_seconds,
            cwd=config.cwd,
        )
    runtime = normalize_engine_config(
        {
            "kind": config.get("engine_kind", config.get("kind", "mjai-process")),
            "command": config.get("command"),
            "timeout_seconds": config.get("timeout_seconds", config.get("timeout", 5.0)),
            "lifecycle": config.get("lifecycle", "one-shot"),
            "actor": config.get("actor", 0),
            "cwd": config.get("cwd"),
        }
    )
    replay_path = config.get("replay_path", config.get("replay"))
    if replay_path is None:
        raise MortalSmokeError(
            "missing_replay",
            "Mortal smoke config requires a replay path.",
        )
    return MortalSmokeConfig(
        command=runtime.command,
        replay_path=replay_path,
        actor=runtime.actor or 0,
        engine_kind=runtime.kind,
        lifecycle=runtime.lifecycle,
        timeout_seconds=runtime.timeout_seconds,
        validate=bool(config.get("validate", True)),
        cwd=runtime.cwd,
    )


def _configuration_error_result(
    config: MortalSmokeConfig,
    exc: EngineConfigError,
) -> MortalSmokeResult:
    return MortalSmokeResult(
        ok=False,
        engine_kind=config.engine_kind,
        lifecycle=config.lifecycle,
        actor=config.actor,
        replay_path=str(config.replay_path),
        command=list(config.command),
        configuration_error={
            "code": "engine_config_error",
            "message": str(exc),
        },
    )


def _validation_diagnostic(validation: dict[str, Any]) -> str | None:
    if validation.get("fallback_reason"):
        return str(validation["fallback_reason"])
    issues = validation.get("issues")
    if isinstance(issues, list) and issues:
        first = issues[0]
        if isinstance(first, dict) and first.get("message"):
            return str(first["message"])
    return None


def _is_bootstrap_analysis_gap(event_type: str, analysis_error: str) -> bool:
    return event_type == "start_game" and analysis_error == "hand_unavailable"


def _tail(text: str, *, max_chars: int = 2000) -> str:
    return text[-max_chars:]
