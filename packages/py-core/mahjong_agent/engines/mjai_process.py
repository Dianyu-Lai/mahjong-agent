from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
import time
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from mahjong_agent.engines.base import DecisionCandidate, EngineDecision
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.state.table_state import TableState

MjaiProcessLifecycle = Literal["one-shot", "persistent"]
SUPPORTED_MJAI_PROCESS_LIFECYCLES = {"one-shot", "persistent"}


@dataclass(frozen=True, slots=True)
class MjaiProcessConfig:
    command: Sequence[str]
    cwd: str | Path | None = None
    env: dict[str, str] | None = None
    actor: int | None = None
    timeout_seconds: float = 5.0
    lifecycle: MjaiProcessLifecycle = "one-shot"

    def __post_init__(self) -> None:
        if self.lifecycle not in SUPPORTED_MJAI_PROCESS_LIFECYCLES:
            raise ValueError(f"Unsupported mjai process lifecycle: {self.lifecycle}")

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

    def status_summary(self) -> dict[str, Any]:
        return {
            "lifecycle": "one-shot",
            "configured": bool(self.config.normalized_command()),
            "status": (
                "available"
                if self.config.normalized_command()
                else "unavailable"
            ),
        }


class PersistentMjaiBotProcess:
    def __init__(self, config: MjaiProcessConfig):
        self.config = config
        self._process: subprocess.Popen[str] | None = None
        self._stdout_queue: queue.Queue[str | None] = queue.Queue()
        self._stderr_lines: list[str] = []
        self._stderr_lock = threading.Lock()
        self._status = "not_started"
        self._last_error: tuple[str, str] | None = None

    def send_events(self, events: Iterable[MjaiEvent | dict[str, Any]]) -> MjaiProcessResult:
        self._ensure_started()
        process = self._process
        if process is None or process.stdin is None:
            raise self._fail("process_exited", "mjai bot process is not available.")

        event_payload = [_event_to_dict(event) for event in events]
        input_line = json.dumps(event_payload, separators=(",", ":")) + "\n"
        try:
            process.stdin.write(input_line)
            process.stdin.flush()
        except (BrokenPipeError, OSError) as exc:
            self._terminate_failed()
            raise MjaiProcessError(
                "broken_pipe",
                "mjai bot process closed stdin before receiving the event batch.",
                stderr=self._stderr_text(),
            ) from exc

        line = self._read_reaction_line()
        stderr = self._stderr_text()
        try:
            reaction = _parse_reaction(line, stdout=line, stderr=stderr)
        except MjaiProcessError as exc:
            self._terminate_failed()
            self._last_error = (exc.code, exc.message)
            raise
        return MjaiProcessResult(
            reaction=reaction,
            stderr=stderr,
            stdout_line=line,
            returncode=process.poll() or 0,
        )

    def close(self) -> None:
        process = self._process
        self._process = None
        self._status = "closed"
        if process is None:
            return

        for stream in (process.stdin, process.stdout, process.stderr):
            try:
                if stream is not None:
                    stream.close()
            except OSError:
                pass
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=1.0)

    def status_summary(self) -> dict[str, Any]:
        if self._process is not None and self._process.poll() is None:
            status = "running"
        elif self._status == "running":
            status = "failed"
        else:
            status = self._status
        data: dict[str, Any] = {
            "lifecycle": "persistent",
            "configured": bool(self.config.normalized_command()),
            "status": status,
        }
        if self._last_error is not None:
            code, message = self._last_error
            data["last_error"] = {"code": code, "message": message}
        return data

    def _ensure_started(self) -> None:
        command = self.config.normalized_command()
        if not command:
            raise self._fail(
                "missing_command",
                "mjai bot process command must not be empty.",
            )
        if self._process is None and self._status == "failed":
            raise MjaiProcessError(
                "unavailable",
                "mjai bot process is unavailable until the engine is reset.",
                stderr=self._stderr_text(),
            )
        if self._process is not None:
            returncode = self._process.poll()
            if returncode is None:
                return
            message = f"mjai bot process exited with status {returncode}."
            if returncode == 0:
                message = "mjai bot process exited before the next request."
            raise self._fail(
                "process_exited" if returncode == 0 else "nonzero_exit",
                message,
                stderr=self._stderr_text(),
            )

        self._stdout_queue = queue.Queue()
        self._stderr_lines = []
        try:
            self._process = subprocess.Popen(
                command,
                cwd=self.config.cwd,
                env=_merged_env(self.config.env, self.config.actor),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
            )
        except FileNotFoundError as exc:
            raise self._fail(
                "missing_binary",
                f"mjai bot command was not found: {command[0]}",
            ) from exc
        self._status = "running"
        self._last_error = None
        self._start_reader_threads(self._process)

    def _start_reader_threads(self, process: subprocess.Popen[str]) -> None:
        if process.stdout is not None:
            threading.Thread(
                target=self._read_stdout,
                args=(process.stdout,),
                daemon=True,
            ).start()
        if process.stderr is not None:
            threading.Thread(
                target=self._read_stderr,
                args=(process.stderr,),
                daemon=True,
            ).start()

    def _read_stdout(self, stream: Any) -> None:
        try:
            try:
                for line in stream:
                    self._stdout_queue.put(line)
            except (OSError, ValueError):
                pass
        finally:
            self._stdout_queue.put(None)

    def _read_stderr(self, stream: Any) -> None:
        try:
            for line in stream:
                with self._stderr_lock:
                    self._stderr_lines.append(line)
                    del self._stderr_lines[:-50]
        except (OSError, ValueError):
            pass

    def _read_reaction_line(self) -> str:
        deadline = time.monotonic() + self.config.timeout_seconds
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                self._terminate_failed()
                raise self._fail(
                    "timeout",
                    f"mjai bot timed out after {self.config.timeout_seconds} seconds.",
                    stderr=self._stderr_text(),
                )
            try:
                item = self._stdout_queue.get(timeout=remaining)
            except queue.Empty as exc:
                self._terminate_failed()
                raise self._fail(
                    "timeout",
                    f"mjai bot timed out after {self.config.timeout_seconds} seconds.",
                    stderr=self._stderr_text(),
                ) from exc
            if item is None:
                process = self._process
                returncode = process.poll() if process is not None else None
                code = "process_exited" if returncode in (0, None) else "nonzero_exit"
                message = "mjai bot process exited before producing a reaction."
                if returncode not in (0, None):
                    message = f"mjai bot exited with status {returncode}."
                raise self._fail(code, message, stderr=self._stderr_text())
            line = item.strip()
            if line:
                return line

    def _stderr_text(self) -> str:
        with self._stderr_lock:
            return "".join(self._stderr_lines)

    def _terminate_failed(self) -> None:
        process = self._process
        self._process = None
        self._status = "failed"
        if process is None or process.poll() is not None:
            return
        process.terminate()
        try:
            process.wait(timeout=1.0)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=1.0)

    def _fail(
        self,
        code: str,
        message: str,
        *,
        stderr: str | None = None,
        stdout: str | None = None,
    ) -> MjaiProcessError:
        self._status = "failed"
        self._last_error = (code, message)
        return MjaiProcessError(code, message, stderr=stderr, stdout=stdout)


class MjaiBotDecisionEngine:
    def __init__(self, config: MjaiProcessConfig, *, source: str = "mjai-process"):
        self.config = config
        self.process = (
            PersistentMjaiBotProcess(config)
            if config.lifecycle == "persistent"
            else MjaiBotProcess(config)
        )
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

    def close(self) -> None:
        close = getattr(self.process, "close", None)
        if callable(close):
            close()

    def status_summary(self) -> dict[str, Any]:
        status_summary = getattr(self.process, "status_summary", None)
        if callable(status_summary):
            return status_summary()
        return {"lifecycle": self.config.lifecycle, "status": "unavailable"}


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


def _parse_reaction(
    line: str,
    *,
    stdout: str,
    stderr: str,
) -> dict[str, Any]:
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
    return reaction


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
    try:
        return Tile.from_mjai(tile).kind_index()
    except ValueError:
        return None


def _raw(reaction: dict[str, Any], stderr: str) -> dict[str, Any]:
    return {
        "reaction": dict(reaction),
        "stderr": stderr,
    }
