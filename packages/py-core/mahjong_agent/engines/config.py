from __future__ import annotations

import os
import shlex
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from mahjong_agent.engines.base import DecisionEngine
from mahjong_agent.engines.mjai_process import (
    MjaiBotDecisionEngine,
    MjaiProcessConfig,
    MjaiProcessLifecycle,
    SUPPORTED_MJAI_PROCESS_LIFECYCLES,
)
from mahjong_agent.engines.mock_engine import MockDecisionEngine, UnavailableDecisionEngine
from mahjong_agent.engines.mortal_subprocess import (
    MortalSubprocessConfig,
    MortalSubprocessEngine,
)
from mahjong_agent.engines.mortal_client import MortalClient
from mahjong_agent.engines.trained_policy import TrainedPolicyEngine


EngineKind = Literal[
    "none",
    "mock",
    "unavailable",
    "mjai-process",
    "mortal",
    "mortal_subprocess",
    "mortal-subprocess",
    "trained-policy",
]
EXTERNAL_ENGINE_ENV = "MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE"
SUPPORTED_ENGINE_KINDS = {
    "none",
    "mock",
    "unavailable",
    "mjai-process",
    "mortal",
    "mortal_subprocess",
    "mortal-subprocess",
    "trained-policy",
}
EXTERNAL_ENGINE_KINDS = {"mjai-process", "mortal", "mortal_subprocess", "mortal-subprocess"}


class EngineConfigError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class EngineRuntimeConfig:
    kind: str = "mock"
    command: tuple[str, ...] = field(default_factory=tuple)
    cwd: str | Path | None = None
    env: dict[str, str] | None = None
    actor: int | None = None
    timeout_seconds: float = 5.0
    lifecycle: MjaiProcessLifecycle = "one-shot"
    engine_name: str = "mortal-subprocess"
    engine_version: str | None = None
    strict_stderr: bool = False
    checkpoint: str | Path | None = None
    device: str = "auto"
    top_k: int = 8

    def summary(self) -> dict[str, Any]:
        data: dict[str, Any] = {"kind": self.kind}
        if self.kind in EXTERNAL_ENGINE_KINDS:
            data.update(
                {
                    "configured": bool(self.command),
                    "timeout_seconds": self.timeout_seconds,
                    "lifecycle": self.lifecycle,
                    "status": "not_started",
                }
            )
        if self.kind in {"mortal_subprocess", "mortal-subprocess"}:
            data["engine_name"] = self.engine_name
            data["engine_version"] = self.engine_version
        if self.kind == "trained-policy":
            data.update(
                {
                    "configured": self.checkpoint is not None,
                    "checkpoint": (
                        str(self.checkpoint)
                        if self.checkpoint is not None
                        else None
                    ),
                    "device": self.device,
                    "top_k": self.top_k,
                }
            )
        return data


def normalize_engine_config(
    raw: str | Mapping[str, Any] | EngineRuntimeConfig | None,
    *,
    default_kind: str = "mock",
) -> EngineRuntimeConfig:
    if raw is None:
        return EngineRuntimeConfig(kind=default_kind)
    if isinstance(raw, EngineRuntimeConfig):
        return raw
    if isinstance(raw, str):
        return EngineRuntimeConfig(kind=raw)
    if not isinstance(raw, Mapping):
        raise EngineConfigError("Engine config must be a string or object.")

    kind = raw.get("kind", default_kind)
    if not isinstance(kind, str):
        raise EngineConfigError("Engine config 'kind' must be a string.")
    return EngineRuntimeConfig(
        kind=kind,
        command=_parse_command(raw.get("command")),
        cwd=_optional_str(raw.get("cwd"), "cwd"),
        env=_optional_env(raw.get("env")),
        actor=_optional_int(raw.get("actor"), "actor"),
        timeout_seconds=_timeout(raw.get("timeout_s", raw.get("timeout_seconds", 5.0))),
        lifecycle=_lifecycle(raw),
        engine_name=_optional_str(raw.get("engine_name"), "engine_name")
        or "mortal-subprocess",
        engine_version=_optional_str(raw.get("engine_version"), "engine_version"),
        strict_stderr=bool(raw.get("strict_stderr", False)),
        checkpoint=_optional_str(raw.get("checkpoint"), "checkpoint"),
        device=_device(raw.get("device", "auto")),
        top_k=_positive_int(raw.get("top_k", 8), "top_k"),
    )


def build_decision_engine(
    config: str | Mapping[str, Any] | EngineRuntimeConfig | None = None,
    *,
    allow_external: bool | None = None,
) -> DecisionEngine | None:
    runtime = normalize_engine_config(config)
    if runtime.kind not in SUPPORTED_ENGINE_KINDS:
        raise EngineConfigError(f"Unsupported engine kind: {runtime.kind}")

    if runtime.kind == "none":
        return None
    if runtime.kind == "mock":
        return MockDecisionEngine()
    if runtime.kind == "unavailable":
        return UnavailableDecisionEngine()
    if runtime.kind == "trained-policy":
        if runtime.checkpoint is None:
            raise EngineConfigError(
                "Engine kind 'trained-policy' requires checkpoint."
            )
        return TrainedPolicyEngine(
            runtime.checkpoint,
            device=runtime.device,
            top_k=runtime.top_k,
        )

    _ensure_external_allowed(runtime, allow_external)
    if not runtime.command:
        raise EngineConfigError(
            f"Engine kind '{runtime.kind}' requires a non-empty command."
        )

    if runtime.kind == "mjai-process":
        return MjaiBotDecisionEngine(
            MjaiProcessConfig(
                command=runtime.command,
                cwd=runtime.cwd,
                env=runtime.env,
                actor=runtime.actor,
                timeout_seconds=runtime.timeout_seconds,
                lifecycle=runtime.lifecycle,
            )
        )
    if runtime.kind in {"mortal_subprocess", "mortal-subprocess"}:
        return MortalSubprocessEngine(
            MortalSubprocessConfig(
                command=runtime.command,
                cwd=runtime.cwd,
                env=runtime.env,
                timeout_s=runtime.timeout_seconds,
                engine_name=runtime.engine_name,
                engine_version=runtime.engine_version,
                strict_stderr=runtime.strict_stderr,
            )
        )
    if runtime.kind == "mortal":
        return MortalClient(
            runtime.command,
            cwd=runtime.cwd,
            env=runtime.env,
            actor=runtime.actor,
            timeout_seconds=runtime.timeout_seconds,
            lifecycle=runtime.lifecycle,
        )

    raise EngineConfigError(f"Unsupported engine kind: {runtime.kind}")


def external_engines_allowed_from_env() -> bool:
    return os.environ.get(EXTERNAL_ENGINE_ENV) == "1"


def engine_config_summary(
    config: str | Mapping[str, Any] | EngineRuntimeConfig | None,
) -> dict[str, Any]:
    return normalize_engine_config(config).summary()


def parse_engine_command(command_text: str) -> tuple[str, ...]:
    if not isinstance(command_text, str):
        raise EngineConfigError("Engine command must be a string.")
    try:
        command = tuple(shlex.split(command_text))
    except ValueError as exc:
        raise EngineConfigError(f"Engine command could not be parsed: {exc}") from exc
    if any(not part for part in command):
        raise EngineConfigError("Engine command entries must be non-empty strings.")
    return command


def _ensure_external_allowed(
    config: EngineRuntimeConfig,
    allow_external: bool | None,
) -> None:
    allowed = external_engines_allowed_from_env() if allow_external is None else allow_external
    if config.kind in EXTERNAL_ENGINE_KINDS and not allowed:
        raise EngineConfigError(
            "External subprocess engines are local/debug-only. "
            f"Set {EXTERNAL_ENGINE_ENV}=1 to enable '{config.kind}' for this process."
        )


def _parse_command(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        return parse_engine_command(value)
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        command = tuple(str(part) for part in value)
        if any(not part for part in command):
            raise EngineConfigError("Engine command entries must be non-empty strings.")
        return command
    raise EngineConfigError("Engine command must be a string or list of strings.")


def _optional_str(value: Any, name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise EngineConfigError(f"Engine config '{name}' must be a string.")
    return value


def _optional_env(value: Any) -> dict[str, str] | None:
    if value is None:
        return None
    if not isinstance(value, Mapping):
        raise EngineConfigError("Engine config 'env' must be an object.")
    return {str(key): str(item) for key, item in value.items()}


def _optional_int(value: Any, name: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        raise EngineConfigError(f"Engine config '{name}' must be an integer.")
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise EngineConfigError(f"Engine config '{name}' must be an integer.") from exc


def _positive_int(value: Any, name: str) -> int:
    result = _optional_int(value, name)
    if result is None or result <= 0:
        raise EngineConfigError(
            f"Engine config '{name}' must be a positive integer."
        )
    return result


def _device(value: Any) -> str:
    if not isinstance(value, str) or value not in {"auto", "cpu", "cuda"}:
        raise EngineConfigError(
            "Engine config 'device' must be auto, cpu, or cuda."
        )
    return str(value)


def _timeout(value: Any) -> float:
    if isinstance(value, bool):
        raise EngineConfigError("Engine config 'timeout_seconds' must be numeric.")
    try:
        timeout = float(value)
    except (TypeError, ValueError) as exc:
        raise EngineConfigError("Engine config 'timeout_seconds' must be numeric.") from exc
    if timeout <= 0:
        raise EngineConfigError("Engine config 'timeout_seconds' must be positive.")
    return timeout


def _lifecycle(raw: Mapping[str, Any]) -> MjaiProcessLifecycle:
    value = raw.get("lifecycle")
    if value is None and "persistent" in raw:
        persistent = raw["persistent"]
        if not isinstance(persistent, bool):
            raise EngineConfigError("Engine config 'persistent' must be a boolean.")
        return "persistent" if persistent else "one-shot"
    if value is None:
        return "one-shot"
    if not isinstance(value, str):
        raise EngineConfigError("Engine config 'lifecycle' must be a string.")
    if value not in SUPPORTED_MJAI_PROCESS_LIFECYCLES:
        allowed = ", ".join(sorted(SUPPORTED_MJAI_PROCESS_LIFECYCLES))
        raise EngineConfigError(
            f"Unsupported engine lifecycle: {value}. Expected one of: {allowed}."
        )
    return value
