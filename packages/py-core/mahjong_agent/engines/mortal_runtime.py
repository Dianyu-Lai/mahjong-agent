from __future__ import annotations

import json
import os
import shutil
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mahjong_agent.engines.base import (
    EngineResult,
    build_engine_request,
    engine_diagnostics_to_dict,
    engine_result_to_dict,
)
from mahjong_agent.engines.config import EXTERNAL_ENGINE_ENV, external_engines_allowed_from_env
from mahjong_agent.engines.mortal_subprocess import (
    MortalSubprocessConfig,
    MortalSubprocessEngine,
)
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.review.issues import (
    ReviewIssue,
    engine_diagnostics_to_issue,
    issue_to_dict,
    make_issue,
    summarize_issues,
)
from mahjong_agent.review.models import ReviewError
from mahjong_agent.state.table_state import TableState


SUPPORTED_MORTAL_RUNTIME_KINDS = {
    "mortal_subprocess",
    "mortal-subprocess",
    "mortal_runtime",
    "mortal-runtime",
}
DEFAULT_MORTAL_RUNTIME_TIMEOUT_S = 5.0
DEFAULT_MORTAL_RUNTIME_STARTUP_TIMEOUT_S = 5.0
INVALID_TIMEOUT_SENTINEL = -1.0
MORTAL_RUNTIME_CONFIG_ENV = "MAHJONG_AGENT_MORTAL_RUNTIME_CONFIG"
_SENSITIVE_ENV_FRAGMENTS = ("KEY", "TOKEN", "SECRET", "PASS", "PASSWORD", "CREDENTIAL")
_PATH_KEYS = {
    "command",
    "config_path",
    "cwd",
    "executable",
    "path",
    "resolved",
    "stderr",
    "stdout",
    "weights_path",
}


@dataclass(frozen=True, slots=True)
class MortalRuntimeConfig:
    kind: str = "mortal_subprocess"
    executable: str | None = None
    args: tuple[str, ...] = field(default_factory=tuple)
    cwd: str | None = None
    env: dict[str, str] = field(default_factory=dict)
    timeout_s: float = DEFAULT_MORTAL_RUNTIME_TIMEOUT_S
    startup_timeout_s: float = DEFAULT_MORTAL_RUNTIME_STARTUP_TIMEOUT_S
    weights_path: str | None = None
    require_weights: bool = False
    engine_name: str = "mortal-subprocess"
    engine_version: str | None = None
    strict_stderr: bool = False

    @property
    def command(self) -> tuple[str, ...]:
        return (self.executable, *self.args) if self.executable else tuple(self.args)

    def to_subprocess_config(self) -> MortalSubprocessConfig:
        return MortalSubprocessConfig(
            command=self.command,
            cwd=self.cwd,
            env=self.effective_env(),
            timeout_s=_positive_or_default(self.timeout_s, DEFAULT_MORTAL_RUNTIME_TIMEOUT_S),
            startup_timeout_s=_positive_or_default(
                self.startup_timeout_s,
                DEFAULT_MORTAL_RUNTIME_STARTUP_TIMEOUT_S,
            ),
            engine_name=self.engine_name,
            engine_version=self.engine_version,
            strict_stderr=self.strict_stderr,
        )

    def effective_env(self) -> dict[str, str] | None:
        env = dict(self.env)
        if self.weights_path and "MORTAL_MODEL_PATH" not in env:
            env["MORTAL_MODEL_PATH"] = self.weights_path
        return env or None

    def to_dict(self) -> dict[str, Any]:
        return {
            "args": list(self.args),
            "command": list(self.command),
            "cwd": _path_text(self.cwd),
            "engine_name": self.engine_name,
            "engine_version": self.engine_version,
            "env": dict(sorted(self.env.items())),
            "executable": _path_text(self.executable),
            "kind": "mortal_subprocess",
            "require_weights": self.require_weights,
            "startup_timeout_s": self.startup_timeout_s,
            "strict_stderr": self.strict_stderr,
            "timeout_s": self.timeout_s,
            "weights_path": _path_text(self.weights_path),
        }


@dataclass(frozen=True, slots=True)
class MortalRuntimePreflightResult:
    ok: bool
    config: MortalRuntimeConfig
    checks: list[dict[str, Any]]
    issues: list[ReviewIssue]

    def to_dict(self) -> dict[str, Any]:
        summary = summarize_issues(self.issues, ok=self.ok)
        return {
            "checks": list(self.checks),
            "config": self.config.to_dict(),
            "diagnostics": _diagnostics_from_issues(self.issues),
            "error_count": summary["error_count"],
            "info_count": summary["info_count"],
            "issue_count": summary["issue_count"],
            "issues": summary["issues"],
            "ok": self.ok,
            "warning_count": summary["warning_count"],
        }


@dataclass(frozen=True, slots=True)
class MortalRuntimeSmokeResult:
    ok: bool
    config: MortalRuntimeConfig
    preflight: MortalRuntimePreflightResult
    engine_result: EngineResult | None
    issues: list[ReviewIssue]

    def to_dict(self) -> dict[str, Any]:
        summary = summarize_issues(self.issues, ok=self.ok)
        return {
            "config": self.config.to_dict(),
            "diagnostics": _smoke_diagnostics(self.ok, self.engine_result, self.issues),
            "engine_result": (
                engine_result_to_dict(self.engine_result)
                if self.engine_result is not None
                else None
            ),
            "error_count": summary["error_count"],
            "info_count": summary["info_count"],
            "issue_count": summary["issue_count"],
            "issues": summary["issues"],
            "ok": self.ok,
            "preflight": self.preflight.to_dict(),
            "warning_count": summary["warning_count"],
        }


def load_mortal_runtime_config(path: str | Path) -> MortalRuntimeConfig:
    config_path = Path(path)
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ReviewError(f"Failed to read Mortal runtime config: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ReviewError(f"Malformed Mortal runtime config: {exc}") from exc
    if not isinstance(raw, Mapping):
        raise ReviewError("Mortal runtime config must be a JSON object.")
    return mortal_runtime_config_from_dict(raw)


def mortal_runtime_config_path_from_env() -> Path | None:
    value = os.environ.get(MORTAL_RUNTIME_CONFIG_ENV)
    return Path(value) if value else None


def load_mortal_runtime_config_from_env() -> MortalRuntimeConfig | None:
    path = mortal_runtime_config_path_from_env()
    if path is None:
        return None
    return load_mortal_runtime_config(path)


def mortal_runtime_config_from_dict(raw: Mapping[str, Any]) -> MortalRuntimeConfig:
    kind = _string_or(raw.get("kind"), "mortal_subprocess")
    if kind not in SUPPORTED_MORTAL_RUNTIME_KINDS:
        raise ReviewError(f"Unsupported Mortal runtime kind: {kind}")

    executable, args = _command_parts(raw)
    weights_path = _optional_string(raw.get("weights_path"), "weights_path")
    env = _env(raw.get("env"))
    if weights_path and "MORTAL_MODEL_PATH" not in env:
        env["MORTAL_MODEL_PATH"] = weights_path

    return MortalRuntimeConfig(
        kind="mortal_subprocess",
        executable=executable,
        args=args,
        cwd=_optional_string(raw.get("cwd"), "cwd"),
        env=env,
        timeout_s=_timeout(raw.get("timeout_s", DEFAULT_MORTAL_RUNTIME_TIMEOUT_S)),
        startup_timeout_s=_timeout(
            raw.get("startup_timeout_s", DEFAULT_MORTAL_RUNTIME_STARTUP_TIMEOUT_S)
        ),
        weights_path=weights_path,
        require_weights=bool(raw.get("require_weights", False)),
        engine_name=_string_or(raw.get("engine_name"), "mortal-subprocess"),
        engine_version=_optional_string(raw.get("engine_version"), "engine_version"),
        strict_stderr=bool(raw.get("strict_stderr", False)),
    )


def build_mortal_runtime_profile(
    config: MortalRuntimeConfig | Mapping[str, Any],
    *,
    config_path: str | Path | None = None,
) -> dict[str, Any]:
    runtime = (
        config
        if isinstance(config, MortalRuntimeConfig)
        else mortal_runtime_config_from_dict(config)
    )
    return {
        "config": redact_mortal_runtime_config(runtime),
        "config_path": _redact_path(config_path),
        "contract": {
            "request": {
                "line_format": "jsonl",
                "type": "engine_request",
                "payload": "EngineRequest",
            },
            "responses": [
                "engine_result",
                "simplified_fixture",
                "mortal_like_raw",
            ],
        },
        "env": {
            "config_env": MORTAL_RUNTIME_CONFIG_ENV,
            "external_engine_env": EXTERNAL_ENGINE_ENV,
        },
        "ok": True,
        "profile_version": 1,
    }


def redact_mortal_runtime_config(config: MortalRuntimeConfig) -> dict[str, Any]:
    return {
        "args": [_redact_argument(arg) for arg in config.args],
        "arg_count": len(config.args),
        "command": [_redact_argument(part) for part in config.command],
        "cwd": _redact_path(config.cwd),
        "engine_name": config.engine_name,
        "engine_version": config.engine_version,
        "env": {
            key: _redact_env_value(key, value)
            for key, value in sorted(config.env.items())
        },
        "env_keys": sorted(config.env),
        "executable": _redact_path(config.executable),
        "executable_configured": config.executable is not None,
        "kind": "mortal_subprocess",
        "require_weights": config.require_weights,
        "startup_timeout_s": config.startup_timeout_s,
        "strict_stderr": config.strict_stderr,
        "timeout_s": config.timeout_s,
        "weights_configured": config.weights_path is not None,
        "weights_path": _redact_path(config.weights_path),
    }


def redact_mortal_runtime_report(value: Mapping[str, Any]) -> dict[str, Any]:
    return _redact_report_value(dict(value))


def save_mortal_runtime_report(
    data: Mapping[str, Any],
    path: str | Path,
    *,
    pretty: bool = False,
) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(
            dict(data),
            ensure_ascii=False,
            sort_keys=True,
            indent=2 if pretty else None,
        )
        + "\n",
        encoding="utf-8",
    )


def run_mortal_runtime_preflight(
    config: MortalRuntimeConfig | Mapping[str, Any],
    *,
    allow_external: bool | None = None,
) -> MortalRuntimePreflightResult:
    runtime = (
        config
        if isinstance(config, MortalRuntimeConfig)
        else mortal_runtime_config_from_dict(config)
    )
    issues: list[ReviewIssue] = []
    checks: list[dict[str, Any]] = []

    allowed = external_engines_allowed_from_env() if allow_external is None else allow_external
    if not allowed:
        _add_check(
            checks,
            issues,
            name="external_engine_gate",
            ok=False,
            severity="error",
            code="engine.external_not_enabled",
            message=f"Set {EXTERNAL_ENGINE_ENV}=1 to enable local subprocess engines.",
            details={"env": EXTERNAL_ENGINE_ENV},
        )
    else:
        _add_check(checks, issues, name="external_engine_gate", ok=True)

    executable_path = _resolved_executable(runtime.executable)
    if runtime.executable is None:
        _add_check(
            checks,
            issues,
            name="executable",
            ok=False,
            severity="error",
            code="engine.executable_missing",
            message="Mortal runtime config requires an executable.",
        )
    elif executable_path is None:
        _add_check(
            checks,
            issues,
            name="executable",
            ok=False,
            severity="error",
            code="engine.executable_missing",
            message="Configured Mortal runtime executable was not found.",
            details={"executable": runtime.executable},
        )
    elif not executable_path.is_file():
        _add_check(
            checks,
            issues,
            name="executable",
            ok=False,
            severity="error",
            code="engine.executable_not_file",
            message="Configured Mortal runtime executable is not a file.",
            details={"executable": str(executable_path)},
        )
    else:
        _add_check(
            checks,
            issues,
            name="executable",
            ok=True,
            details={"resolved": str(executable_path)},
        )

    if runtime.cwd is not None:
        cwd_path = Path(runtime.cwd).expanduser()
        if not cwd_path.exists() or not cwd_path.is_dir():
            _add_check(
                checks,
                issues,
                name="cwd",
                ok=False,
                severity="error",
                code="engine.cwd_missing",
                message="Configured Mortal runtime cwd does not exist or is not a directory.",
                details={"cwd": runtime.cwd},
            )
        else:
            _add_check(checks, issues, name="cwd", ok=True, details={"cwd": runtime.cwd})
    else:
        _add_check(checks, issues, name="cwd", ok=True, details={"cwd": None})

    _check_timeout(checks, issues, "timeout_s", runtime.timeout_s)
    _check_timeout(checks, issues, "startup_timeout_s", runtime.startup_timeout_s)

    if runtime.weights_path is not None:
        weights = Path(runtime.weights_path).expanduser()
        if not weights.exists() or not weights.is_file():
            _add_check(
                checks,
                issues,
                name="weights_path",
                ok=False,
                severity="error",
                code="engine.weights_missing",
                message="Configured Mortal weights path does not exist or is not a file.",
                details={
                    "require_weights": runtime.require_weights,
                    "weights_path": runtime.weights_path,
                },
            )
        else:
            _add_check(
                checks,
                issues,
                name="weights_path",
                ok=True,
                details={
                    "require_weights": runtime.require_weights,
                    "weights_path": runtime.weights_path,
                },
            )
    elif runtime.require_weights:
        _add_check(
            checks,
            issues,
            name="weights_path",
            ok=False,
            severity="error",
            code="engine.weights_missing",
            message="Mortal runtime config requires weights_path.",
            details={"require_weights": True},
        )
    else:
        _add_check(
            checks,
            issues,
            name="weights_path",
            ok=True,
            details={"require_weights": False, "weights_path": None},
        )

    ok = not any(issue.severity == "error" for issue in issues)
    return MortalRuntimePreflightResult(ok=ok, config=runtime, checks=checks, issues=issues)


def run_mortal_runtime_smoke(
    config: MortalRuntimeConfig | Mapping[str, Any],
    *,
    allow_external: bool | None = None,
) -> MortalRuntimeSmokeResult:
    runtime = (
        config
        if isinstance(config, MortalRuntimeConfig)
        else mortal_runtime_config_from_dict(config)
    )
    preflight = run_mortal_runtime_preflight(runtime, allow_external=allow_external)
    if not preflight.ok:
        return MortalRuntimeSmokeResult(
            ok=False,
            config=runtime,
            preflight=preflight,
            engine_result=None,
            issues=list(preflight.issues),
        )

    engine = MortalSubprocessEngine(runtime.to_subprocess_config())
    try:
        result = engine.analyze(_smoke_request())
    finally:
        engine.close()

    issues = list(preflight.issues)
    diagnostic_issue = engine_diagnostics_to_issue(
        engine_diagnostics_to_dict(result.diagnostics),
        engine_name=(result.decision.engine_name if result.decision is not None else runtime.engine_name),
        source={"component": "engine", "name": "mortal-runtime-smoke"},
        location={"actor": 0},
    )
    if diagnostic_issue is not None:
        issues.append(diagnostic_issue)
    if not result.ok and diagnostic_issue is None:
        issues.append(
            make_issue(
                severity="error",
                category="engine",
                code="engine.smoke_failed",
                message="Mortal runtime smoke did not produce a usable engine result.",
                details={"engine_name": runtime.engine_name},
                source={"component": "engine", "name": "mortal-runtime-smoke"},
                location={"actor": 0},
            )
        )

    ok = result.ok and not any(issue.severity == "error" for issue in issues)
    return MortalRuntimeSmokeResult(
        ok=ok,
        config=runtime,
        preflight=preflight,
        engine_result=result,
        issues=issues,
    )


def _smoke_request():
    table = TableState()
    table.update(
        MjaiEvent.from_dict(
            {
                "type": "start_kyoku",
                "bakaze": "E",
                "kyoku": 1,
                "honba": 0,
                "kyotaku": 0,
                "oya": 0,
                "scores": [25000, 25000, 25000, 25000],
                "tehais": [
                    [
                        "4m",
                        "5m",
                        "1p",
                        "2p",
                        "3p",
                        "5p",
                        "5p",
                        "1s",
                        "2s",
                        "3s",
                        "E",
                        "E",
                        "E",
                    ],
                    [],
                    [],
                    [],
                ],
                "dora_marker": "4m",
            }
        )
    )
    return build_engine_request(
        table,
        actor=0,
        request_id="mortal-runtime-smoke",
        session_id="mortal-runtime",
        event_index=0,
        step_index=0,
        context={"source": "mortal-runtime-smoke"},
    )


def _command_parts(raw: Mapping[str, Any]) -> tuple[str | None, tuple[str, ...]]:
    executable = _optional_string(raw.get("executable"), "executable")
    args = _string_tuple(raw.get("args"), "args")
    command_value = raw.get("command")
    if command_value is None:
        return executable, args
    command = _string_tuple(command_value, "command")
    if not command:
        return executable, args
    if executable is not None:
        return executable, args
    return command[0], tuple(command[1:])


def _env(value: Any) -> dict[str, str]:
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        raise ReviewError("Mortal runtime config 'env' must be an object.")
    return {str(key): str(item) for key, item in sorted(value.items())}


def _string_tuple(value: Any, name: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        return (value,) if name == "args" else tuple(_split_command_text(value))
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        parts = tuple(str(item) for item in value)
        if any(not part for part in parts):
            raise ReviewError(f"Mortal runtime config '{name}' entries must be non-empty.")
        return parts
    raise ReviewError(f"Mortal runtime config '{name}' must be a string or list.")


def _split_command_text(value: str) -> tuple[str, ...]:
    import shlex

    try:
        parts = tuple(shlex.split(value))
    except ValueError as exc:
        raise ReviewError(f"Mortal runtime command could not be parsed: {exc}") from exc
    if any(not part for part in parts):
        raise ReviewError("Mortal runtime command entries must be non-empty.")
    return parts


def _timeout(value: Any) -> float:
    if isinstance(value, bool):
        return INVALID_TIMEOUT_SENTINEL
    try:
        return float(value)
    except (TypeError, ValueError):
        return INVALID_TIMEOUT_SENTINEL


def _optional_string(value: Any, name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ReviewError(f"Mortal runtime config '{name}' must be a string.")
    return value


def _string_or(value: Any, fallback: str) -> str:
    return value if isinstance(value, str) and value else fallback


def _resolved_executable(value: str | None) -> Path | None:
    if not value:
        return None
    path = Path(value).expanduser()
    if path.exists():
        return path
    found = shutil.which(value)
    return Path(found) if found else None


def _check_timeout(
    checks: list[dict[str, Any]],
    issues: list[ReviewIssue],
    name: str,
    value: float,
) -> None:
    if value <= 0:
        _add_check(
            checks,
            issues,
            name=name,
            ok=False,
            severity="error",
            code="engine.invalid_timeout",
            message=f"Mortal runtime config '{name}' must be a positive number.",
            details={name: value},
        )
    else:
        _add_check(checks, issues, name=name, ok=True, details={name: value})


def _add_check(
    checks: list[dict[str, Any]],
    issues: list[ReviewIssue],
    *,
    name: str,
    ok: bool,
    severity: str = "info",
    code: str | None = None,
    message: str | None = None,
    details: Mapping[str, Any] | None = None,
) -> None:
    check = {
        "code": code,
        "details": _stable_details(details),
        "message": message,
        "name": name,
        "ok": bool(ok),
        "severity": severity,
    }
    checks.append(check)
    if ok or code is None or message is None:
        return
    issues.append(
        make_issue(
            severity=severity,
            category="engine",
            code=code,
            message=message,
            details=check["details"],
            source={"component": "engine", "name": "mortal-runtime-preflight"},
        )
    )


def _stable_details(details: Mapping[str, Any] | None) -> dict[str, Any]:
    if not details:
        return {}
    return {
        str(key): _path_text(value) if isinstance(value, str) else value
        for key, value in sorted(details.items(), key=lambda item: str(item[0]))
    }


def _diagnostics_from_issues(issues: list[ReviewIssue]) -> dict[str, Any]:
    if any(issue.severity == "error" for issue in issues):
        status = "invalid_request"
    elif any(issue.severity == "warning" for issue in issues):
        status = "warning"
    else:
        status = "ok"
    return {
        "errors": [issue_to_dict(issue)["message"] for issue in issues if issue.severity == "error"],
        "status": status,
        "warnings": [
            issue_to_dict(issue)["message"] for issue in issues if issue.severity == "warning"
        ],
    }


def _smoke_diagnostics(
    ok: bool,
    engine_result: EngineResult | None,
    issues: list[ReviewIssue],
) -> dict[str, Any]:
    if engine_result is not None:
        diagnostics = engine_diagnostics_to_dict(engine_result.diagnostics)
        return {
            "errors": diagnostics["errors"],
            "status": "ok" if ok else diagnostics["status"],
            "warnings": diagnostics["warnings"],
        }
    return _diagnostics_from_issues(issues)


def _positive_or_default(value: float, default: float) -> float:
    return value if value > 0 else default


def _path_text(value: Any) -> Any:
    if value is None:
        return None
    if not isinstance(value, str):
        return value
    return value.replace("\\", "/")


def _redact_report_value(
    value: Any,
    *,
    key: str | None = None,
    parent_key: str | None = None,
) -> Any:
    if isinstance(value, Mapping):
        return {
            str(item_key): _redact_report_value(
                item_value,
                key=str(item_key),
                parent_key=key,
            )
            for item_key, item_value in sorted(value.items(), key=lambda item: str(item[0]))
        }
    if isinstance(value, list):
        return [_redact_report_value(item, key=key, parent_key=parent_key) for item in value]
    if isinstance(value, tuple):
        return _redact_report_value(list(value), key=key, parent_key=parent_key)
    if isinstance(value, str):
        if parent_key == "env" and key is not None:
            return _redact_env_value(key, value)
        if key is not None and any(fragment in key.upper() for fragment in _SENSITIVE_ENV_FRAGMENTS):
            return "<redacted>"
        if key in _PATH_KEYS or _looks_like_path(value):
            return _redact_path(value)
        return value
    return value


def _redact_argument(value: str) -> str:
    if _looks_like_path(value):
        return _redact_path(value)
    return value


def _redact_env_value(key: str, value: str) -> str:
    if any(fragment in key.upper() for fragment in _SENSITIVE_ENV_FRAGMENTS):
        return "<redacted>"
    if _looks_like_path(value):
        return _redact_path(value)
    return "<set>"


def _redact_path(value: str | Path | None) -> str | None:
    if value is None:
        return None
    text = str(value).replace("\\", "/")
    suffix = Path(text).suffix
    if suffix:
        return f"<path:{suffix}>"
    return "<path>"


def _looks_like_path(value: str) -> bool:
    if not value:
        return False
    if "\\" in value or "/" in value:
        return True
    if len(value) > 2 and value[1] == ":":
        return True
    return False
