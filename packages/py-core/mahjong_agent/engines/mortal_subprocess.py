from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mahjong_agent.engines.base import (
    DecisionCandidate,
    EngineDecision,
    EngineDiagnostics,
    EngineRequest,
    EngineResult,
    engine_request_to_dict,
)
from mahjong_agent.engines.mortal_normalize import (
    looks_like_mortal_response,
    normalize_mortal_response,
)
from mahjong_agent.protocol.tiles import Tile


@dataclass(frozen=True, slots=True)
class MortalSubprocessConfig:
    command: Sequence[str]
    cwd: str | Path | None = None
    env: dict[str, str] | None = None
    timeout_s: float = 5.0
    startup_timeout_s: float = 5.0
    engine_name: str = "mortal-subprocess"
    engine_version: str | None = None
    strict_stderr: bool = False

    def normalized_command(self) -> tuple[str, ...]:
        return tuple(self.command)


class MortalSubprocessEngine:
    def __init__(self, config: MortalSubprocessConfig):
        self.config = config
        self._process: subprocess.Popen[str] | None = None
        self._stdout_queue: queue.Queue[str | None] = queue.Queue()
        self._stderr_lines: list[str] = []
        self._stderr_lock = threading.Lock()
        self._status = "not_started"
        self._last_error: dict[str, str] | None = None

    @property
    def name(self) -> str:
        return self.config.engine_name

    def __enter__(self) -> MortalSubprocessEngine:
        self.start()
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()

    def start(self) -> None:
        if self.is_running():
            return
        command = self.config.normalized_command()
        if not command:
            raise MortalSubprocessRuntimeError(
                "unavailable",
                "Mortal subprocess command must not be empty.",
            )
        self._stdout_queue = queue.Queue()
        self._stderr_lines = []
        try:
            self._process = subprocess.Popen(
                command,
                cwd=self.config.cwd,
                env=_merged_env(self.config.env),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
            )
        except FileNotFoundError as exc:
            raise MortalSubprocessRuntimeError(
                "unavailable",
                f"Mortal subprocess executable was not found: {command[0]}",
            ) from exc
        except OSError as exc:
            raise MortalSubprocessRuntimeError(
                "unavailable",
                f"Mortal subprocess failed to start: {exc}",
            ) from exc
        self._status = "running"
        self._last_error = None
        self._start_reader_threads(self._process)

    def analyze(self, request: EngineRequest) -> EngineResult:
        started_at = time.monotonic()
        try:
            self._ensure_started()
            self._write_request(request)
            response = self._read_response_line()
            elapsed_ms = (time.monotonic() - started_at) * 1000.0
            return _response_to_engine_result(
                response,
                request=request,
                default_engine_name=self.config.engine_name,
                default_engine_version=self.config.engine_version,
                latency_ms=elapsed_ms,
            )
        except MortalSubprocessRuntimeError as exc:
            self._last_error = {"status": exc.status, "message": exc.message}
            if exc.status in {"timeout", "engine_error"}:
                self._terminate_failed()
            return _failure_result(
                request,
                exc.status,
                exc.message,
                raw=exc.raw,
                latency_ms=(time.monotonic() - started_at) * 1000.0,
            )
        except BrokenPipeError as exc:
            self._terminate_failed()
            message = "Mortal subprocess closed stdin before receiving the request."
            self._last_error = {"status": "engine_error", "message": message}
            return _failure_result(request, "engine_error", message, raw={"error": str(exc)})
        except OSError as exc:
            self._terminate_failed()
            message = f"Mortal subprocess I/O failed: {exc}"
            self._last_error = {"status": "engine_error", "message": message}
            return _failure_result(request, "engine_error", message)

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

    def is_running(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def status_summary(self) -> dict[str, Any]:
        status = "running" if self.is_running() else self._status
        data: dict[str, Any] = {
            "kind": "mortal_subprocess",
            "configured": bool(self.config.normalized_command()),
            "status": status,
            "engine_name": self.config.engine_name,
            "engine_version": self.config.engine_version,
            "timeout_s": self.config.timeout_s,
        }
        if self._last_error is not None:
            data["last_error"] = dict(self._last_error)
        return data

    def _ensure_started(self) -> None:
        if self.is_running():
            return
        if self._process is not None:
            returncode = self._process.poll()
            raise MortalSubprocessRuntimeError(
                "engine_error",
                f"Mortal subprocess exited before response with status {returncode}.",
            )
        self.start()

    def _write_request(self, request: EngineRequest) -> None:
        process = self._process
        if process is None or process.stdin is None:
            raise MortalSubprocessRuntimeError(
                "engine_error",
                "Mortal subprocess stdin is not available.",
            )
        payload = {
            "type": "engine_request",
            "request": engine_request_to_dict(request),
        }
        process.stdin.write(json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n")
        process.stdin.flush()

    def _read_response_line(self) -> dict[str, Any]:
        deadline = time.monotonic() + self.config.timeout_s
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise MortalSubprocessRuntimeError(
                    "timeout",
                    f"Mortal subprocess timed out after {self.config.timeout_s} seconds.",
                    raw={"stderr": self._stderr_text()},
                )
            try:
                item = self._stdout_queue.get(timeout=remaining)
            except queue.Empty as exc:
                raise MortalSubprocessRuntimeError(
                    "timeout",
                    f"Mortal subprocess timed out after {self.config.timeout_s} seconds.",
                    raw={"stderr": self._stderr_text()},
                ) from exc
            if item is None:
                process = self._process
                returncode = process.poll() if process is not None else None
                raise MortalSubprocessRuntimeError(
                    "engine_error",
                    f"Mortal subprocess exited before response with status {returncode}.",
                    raw={"stderr": self._stderr_text()},
                )
            line = item.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError as exc:
                raise MortalSubprocessRuntimeError(
                    "engine_error",
                    f"Mortal subprocess response was not valid JSON: {exc}",
                    raw={"stdout": line, "stderr": self._stderr_text()},
                ) from exc
            if not isinstance(data, dict):
                raise MortalSubprocessRuntimeError(
                    "engine_error",
                    "Mortal subprocess response must be a JSON object.",
                    raw={"stdout": line, "stderr": self._stderr_text()},
                )
            return data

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


class MortalSubprocessRuntimeError(RuntimeError):
    def __init__(
        self,
        status: str,
        message: str,
        *,
        raw: dict[str, Any] | None = None,
    ):
        super().__init__(message)
        self.status = status
        self.message = message
        self.raw = raw


def _response_to_engine_result(
    response: dict[str, Any],
    *,
    request: EngineRequest,
    default_engine_name: str,
    default_engine_version: str | None,
    latency_ms: float,
) -> EngineResult:
    response_type = response.get("type")
    if response_type is not None:
        if response_type == "engine_result":
            result = response.get("result")
            if not isinstance(result, dict):
                return _failure_result(
                    request,
                    "engine_error",
                    "engine_result response must contain a result object.",
                    raw=response,
                    latency_ms=latency_ms,
                )
            return _full_result_from_dict(
                result,
                request=request,
                default_engine_name=default_engine_name,
                default_engine_version=default_engine_version,
                latency_ms=latency_ms,
            )
        if response_type == "mortal" or looks_like_mortal_response(response):
            return normalize_mortal_response(
                response,
                request,
                engine_name=default_engine_name,
                engine_version=default_engine_version,
                latency_ms=latency_ms,
            )
        return _failure_result(
            request,
            "unsupported",
            f"Unsupported subprocess response type: {response_type}",
            raw=response,
            latency_ms=latency_ms,
        )

    if _is_simplified_response(response):
        return _simplified_result_from_dict(
            response,
            request=request,
            default_engine_name=default_engine_name,
            default_engine_version=default_engine_version,
            latency_ms=latency_ms,
        )
    if looks_like_mortal_response(response):
        return normalize_mortal_response(
            response,
            request,
            engine_name=default_engine_name,
            engine_version=default_engine_version,
            latency_ms=latency_ms,
        )
    return _simplified_result_from_dict(
        response,
        request=request,
        default_engine_name=default_engine_name,
        default_engine_version=default_engine_version,
        latency_ms=latency_ms,
    )


def _is_simplified_response(response: dict[str, Any]) -> bool:
    if "ok" not in response:
        return False
    if response.get("ok") is False:
        return True
    recommended_action = response.get("recommended_action")
    if isinstance(recommended_action, dict):
        return True
    candidates = response.get("candidates")
    return isinstance(candidates, list) and all(
        isinstance(item, dict) and ("type" in item or "action_type" in item)
        for item in candidates
    )


def _full_result_from_dict(
    data: dict[str, Any],
    *,
    request: EngineRequest,
    default_engine_name: str,
    default_engine_version: str | None,
    latency_ms: float,
) -> EngineResult:
    ok = bool(data.get("ok"))
    request_id = _string_or(data.get("request_id"), request.request_id)
    diagnostics = _diagnostics_from_dict(
        data.get("diagnostics"),
        fallback_status="ok" if ok else "engine_error",
        latency_ms=latency_ms,
        raw=data,
    )
    decision_data = data.get("decision")
    decision = None
    if isinstance(decision_data, dict):
        decision = _decision_from_dict(
            decision_data,
            request=request,
            default_engine_name=default_engine_name,
            default_engine_version=default_engine_version,
            diagnostics=diagnostics,
        )
    if ok and decision is None:
        return _failure_result(
            request,
            "engine_error",
            "Successful engine_result response did not include a decision object.",
            raw=data,
            latency_ms=latency_ms,
        )
    return EngineResult(
        ok=ok and decision is not None and diagnostics.status == "ok",
        request_id=request_id,
        decision=decision,
        diagnostics=diagnostics,
    )


def _simplified_result_from_dict(
    data: dict[str, Any],
    *,
    request: EngineRequest,
    default_engine_name: str,
    default_engine_version: str | None,
    latency_ms: float,
) -> EngineResult:
    ok = bool(data.get("ok"))
    if not ok:
        status = _string_or(data.get("status"), "engine_error")
        errors = data.get("errors")
        message = (
            "; ".join(str(error) for error in errors)
            if isinstance(errors, list) and errors
            else f"Simplified subprocess response reported ok=false with status {status}."
        )
        return _failure_result(request, status, message, raw=data, latency_ms=latency_ms)
    diagnostics = EngineDiagnostics(
        status="ok",
        latency_ms=latency_ms,
        raw=data,
    )
    recommended_action = _action_dict(data.get("recommended_action"))
    candidate_payloads = data.get("candidates")
    candidate_actions = (
        [item for item in candidate_payloads if isinstance(item, dict)]
        if isinstance(candidate_payloads, list)
        else []
    )
    if recommended_action is not None:
        candidate_actions = [recommended_action] + [
            item for item in candidate_actions if item != recommended_action
        ]
    candidates = [
        _candidate_from_action(
            action,
            rank=rank,
            source=default_engine_name,
        )
        for rank, action in enumerate(candidate_actions, start=1)
    ]
    decision = EngineDecision(
        actor=request.actor,
        candidates=candidates,
        raw=data,
        request_id=request.request_id,
        engine_name=default_engine_name,
        engine_version=default_engine_version,
        recommended_action=candidates[0] if candidates else None,
        diagnostics={"status": diagnostics.status, "latency_ms": latency_ms},
    )
    return EngineResult(
        ok=bool(candidates),
        request_id=request.request_id,
        decision=decision,
        diagnostics=diagnostics,
    )


def _decision_from_dict(
    data: dict[str, Any],
    *,
    request: EngineRequest,
    default_engine_name: str,
    default_engine_version: str | None,
    diagnostics: EngineDiagnostics,
) -> EngineDecision:
    actor = data.get("actor")
    if not isinstance(actor, int) or isinstance(actor, bool):
        actor = request.actor
    engine_name = _string_or(data.get("engine_name"), default_engine_name)
    engine_version = data.get("engine_version")
    if engine_version is not None and not isinstance(engine_version, str):
        engine_version = default_engine_version
    candidates_data = data.get("candidates")
    candidate_actions = []
    if isinstance(candidates_data, list):
        candidate_actions = [item for item in candidates_data if isinstance(item, dict)]
    recommended_action = _action_dict(data.get("recommended_action"))
    if recommended_action is not None:
        candidate_actions = [recommended_action] + [
            item for item in candidate_actions if item != recommended_action
        ]
    candidates = [
        _candidate_from_action(action, rank=rank, source=engine_name)
        for rank, action in enumerate(candidate_actions, start=1)
    ]
    return EngineDecision(
        actor=actor,
        candidates=candidates,
        raw=data,
        request_id=_string_or(data.get("request_id"), request.request_id),
        engine_name=engine_name,
        engine_version=engine_version,
        recommended_action=candidates[0] if candidates else None,
        confidence=_float_or_none(data.get("confidence")),
        diagnostics={
            "status": diagnostics.status,
            "latency_ms": diagnostics.latency_ms,
        },
    )


def _candidate_from_action(
    action: dict[str, Any],
    *,
    rank: int,
    source: str,
) -> DecisionCandidate:
    action_type = _string_or(action.get("action_type"), _string_or(action.get("type"), "none"))
    tile = action.get("pai", action.get("tile"))
    tile_text = tile if isinstance(tile, str) else None
    return DecisionCandidate(
        action_type=action_type,
        tile=tile_text,
        tile_kind=_tile_kind(tile_text),
        rank=rank,
        score=_float_or_none(action.get("score")),
        source=source,
        raw=dict(action),
    )


def _diagnostics_from_dict(
    value: Any,
    *,
    fallback_status: str,
    latency_ms: float,
    raw: dict[str, Any],
) -> EngineDiagnostics:
    if not isinstance(value, dict):
        return EngineDiagnostics(status=fallback_status, latency_ms=latency_ms, raw=raw)
    status = _string_or(value.get("status"), fallback_status)
    warnings = value.get("warnings")
    errors = value.get("errors")
    raw_value = value.get("raw", raw)
    return EngineDiagnostics(
        status=status,
        latency_ms=_float_or_none(value.get("latency_ms")) or latency_ms,
        warnings=[str(item) for item in warnings] if isinstance(warnings, list) else [],
        errors=[str(item) for item in errors] if isinstance(errors, list) else [],
        raw=raw_value if isinstance(raw_value, dict) else raw,
    )


def _failure_result(
    request: EngineRequest,
    status: str,
    message: str,
    *,
    raw: dict[str, Any] | None = None,
    latency_ms: float | None = None,
) -> EngineResult:
    return EngineResult(
        ok=False,
        request_id=request.request_id,
        decision=None,
        diagnostics=EngineDiagnostics(
            status=status,
            latency_ms=latency_ms,
            errors=[message],
            raw=raw,
        ),
    )


def _action_dict(value: Any) -> dict[str, Any] | None:
    return value if isinstance(value, dict) else None


def _string_or(value: Any, fallback: str) -> str:
    return value if isinstance(value, str) and value else fallback


def _float_or_none(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _tile_kind(tile: str | None) -> int | None:
    if tile is None:
        return None
    try:
        return Tile.from_mjai(tile).kind_index()
    except ValueError:
        return None


def _merged_env(env: dict[str, str] | None) -> dict[str, str] | None:
    if env is None:
        return None
    merged = dict(os.environ)
    merged.update(env)
    return merged
