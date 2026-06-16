from __future__ import annotations

import json
import os
import subprocess
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mahjong_agent.engines.base import DecisionCandidate, EngineDecision
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.state.table_state import TableState


@dataclass(frozen=True, slots=True)
class MjaiProcessConfig:
    command: Sequence[str]
    cwd: str | Path | None = None
    env: dict[str, str] | None = None
    actor: int | None = None
    timeout_seconds: float = 5.0

    def normalized_command(self) -> tuple[str, ...]:
        return tuple(self.command)


class MjaiProcessError(RuntimeError):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        stderr: str | None = None,
        stdout: str | None = None,
    ):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.stderr = stderr
        self.stdout = stdout

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "stderr": self.stderr,
            "stdout": self.stdout,
        }


@dataclass(frozen=True, slots=True)
class MjaiProcessResult:
    reaction: dict[str, Any]
    stderr: str
    stdout_line: str
    returncode: int


class MjaiBotProcess:
    def __init__(self, config: MjaiProcessConfig):
        self.config = config

    def send_events(self, events: Iterable[MjaiEvent | dict[str, Any]]) -> MjaiProcessResult:
        command = self.config.normalized_command()
        if not command:
            raise MjaiProcessError(
                "missing_command",
                "mjai bot process command must not be empty.",
            )

        event_payload = [_event_to_dict(event) for event in events]
        input_line = json.dumps(event_payload, separators=(",", ":")) + "\n"
        try:
            completed = subprocess.run(
                command,
                input=input_line,
                cwd=self.config.cwd,
                env=_merged_env(self.config.env, self.config.actor),
                capture_output=True,
                text=True,
                check=False,
                timeout=self.config.timeout_seconds,
            )
        except FileNotFoundError as exc:
            raise MjaiProcessError(
                "missing_binary",
                f"mjai bot command was not found: {command[0]}",
            ) from exc
        except subprocess.TimeoutExpired as exc:
            raise MjaiProcessError(
                "timeout",
                f"mjai bot timed out after {self.config.timeout_seconds} seconds.",
                stdout=exc.stdout if isinstance(exc.stdout, str) else None,
                stderr=exc.stderr if isinstance(exc.stderr, str) else None,
            ) from exc
        except BrokenPipeError as exc:
            raise MjaiProcessError(
                "broken_pipe",
                "mjai bot process closed stdin before receiving the event batch.",
            ) from exc

        stdout = completed.stdout
        stderr = completed.stderr
        if completed.returncode != 0:
            raise MjaiProcessError(
                "nonzero_exit",
                f"mjai bot exited with status {completed.returncode}.",
                stdout=stdout,
                stderr=stderr,
            )

        line = _single_stdout_line(stdout, stderr)
        try:
            reaction = json.loads(line)
        except json.JSONDecodeError as exc:
            raise MjaiProcessError(
                "malformed_stdout",
                f"mjai bot stdout was not valid JSON: {exc}",
                stdout=stdout,
                stderr=stderr,
            ) from exc
        if not isinstance(reaction, dict):
            raise MjaiProcessError(
                "invalid_reaction",
                "mjai bot reaction must be a JSON object.",
                stdout=stdout,
                stderr=stderr,
            )

        return MjaiProcessResult(
            reaction=reaction,
            stderr=stderr,
            stdout_line=line,
            returncode=completed.returncode,
        )


class MjaiBotDecisionEngine:
    def __init__(self, config: MjaiProcessConfig, *, source: str = "mjai-process"):
        self.process = MjaiBotProcess(config)
        self.source = source

    def predict(self, table: TableState, actor: int) -> EngineDecision:
        _ = table
        return self.predict_with_events(table, actor, event_history=[])

    def predict_with_events(
        self,
        table: TableState,
        actor: int,
        *,
        event_history: Iterable[MjaiEvent],
    ) -> EngineDecision:
        _ = table
        result = self.process.send_events(event_history)
        return mjai_reaction_to_engine_decision(
            result.reaction,
            actor=actor,
            source=self.source,
            stderr=result.stderr,
        )


def mjai_reaction_to_engine_decision(
    reaction: dict[str, Any],
    *,
    actor: int,
    source: str = "mjai-process",
    stderr: str = "",
) -> EngineDecision:
    action_type = reaction.get("type")
    if not isinstance(action_type, str) or not action_type:
        raise MjaiProcessError(
            "invalid_reaction",
            "mjai bot reaction must include a non-empty 'type'.",
            stdout=json.dumps(reaction),
            stderr=stderr,
        )
    if action_type == "none":
        return EngineDecision(actor=actor, candidates=[], raw=_raw(reaction, stderr))

    tile = _reaction_tile(reaction)
    candidate = DecisionCandidate(
        action_type=action_type,
        tile=tile,
        tile_kind=_tile_kind(tile),
        rank=1,
        score=None,
        source=source,
        raw=dict(reaction),
    )
    return EngineDecision(
        actor=actor,
        candidates=[candidate],
        raw=_raw(reaction, stderr),
    )


def _event_to_dict(event: MjaiEvent | dict[str, Any]) -> dict[str, Any]:
    if isinstance(event, MjaiEvent):
        return dict(event.raw) if event.raw else {"type": event.type}
    return dict(event)


def _merged_env(env: dict[str, str] | None, actor: int | None) -> dict[str, str] | None:
    if env is None and actor is None:
        return None
    merged = dict(os.environ)
    if env:
        merged.update(env)
    if actor is not None:
        merged["MJAI_BOT_ACTOR"] = str(actor)
    return merged


def _single_stdout_line(stdout: str, stderr: str) -> str:
    lines = [line for line in stdout.splitlines() if line.strip()]
    if not lines:
        raise MjaiProcessError(
            "empty_stdout",
            "mjai bot produced no stdout reaction.",
            stdout=stdout,
            stderr=stderr,
        )
    if len(lines) > 1:
        raise MjaiProcessError(
            "extra_stdout",
            "mjai bot must write exactly one JSON reaction line to stdout.",
            stdout=stdout,
            stderr=stderr,
        )
    return lines[0]


def _reaction_tile(reaction: dict[str, Any]) -> str | None:
    tile = reaction.get("pai", reaction.get("tile"))
    if tile is not None and not isinstance(tile, str):
        raise MjaiProcessError(
            "invalid_reaction",
            "mjai bot reaction tile must be a string or null.",
            stdout=json.dumps(reaction),
        )
    return tile


def _tile_kind(tile: str | None) -> int | None:
    if tile is None:
        return None
    return Tile.from_mjai(tile).kind_index()


def _raw(reaction: dict[str, Any], stderr: str) -> dict[str, Any]:
    return {
        "reaction": dict(reaction),
        "stderr": stderr,
    }
