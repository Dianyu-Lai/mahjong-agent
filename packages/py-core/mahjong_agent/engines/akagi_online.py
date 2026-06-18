from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


AKAGI_BOT_CONFIG_ENV = "AKAGI_BOT_CONFIG"
DEFAULT_AKAGI_ONLINE_SERVER = "http://server.akagiot.org/"
API_KEY_PLACEHOLDERS = {
    "",
    "***",
    "REPLACE_WITH_DISCORD_API_KEY",
    "REPLACE_WITH_REAL_DISCORD_API_KEY",
    "YOUR_DISCORD_API_KEY",
    "YOUR_API_KEY",
}


@dataclass(frozen=True, slots=True)
class AkagiOnlineIssue:
    code: str
    message: str
    severity: str = "error"

    def to_dict(self) -> dict[str, str]:
        return {
            "code": self.code,
            "message": self.message,
            "severity": self.severity,
        }


@dataclass(frozen=True, slots=True)
class AkagiOnlineSettingsReport:
    ok: bool
    path: str
    online: bool
    server: str | None
    api_key_present: bool
    api_key_redacted: str | None
    redacted_settings: dict[str, Any]
    issues: list[AkagiOnlineIssue] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "path": self.path,
            "online": self.online,
            "server": self.server,
            "api_key_present": self.api_key_present,
            "api_key_redacted": self.api_key_redacted,
            "redacted_settings": dict(self.redacted_settings),
            "issues": [issue.to_dict() for issue in self.issues],
        }


def check_akagi_online_settings(path: str | Path) -> AkagiOnlineSettingsReport:
    settings_path = Path(path)
    try:
        raw_text = settings_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return _error_report(
            settings_path,
            "settings_missing",
            "Akagi online settings file does not exist.",
        )

    try:
        raw = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        return _error_report(
            settings_path,
            "settings_invalid_json",
            f"Akagi online settings file is not valid JSON: {exc}",
        )

    if not isinstance(raw, dict):
        return _error_report(
            settings_path,
            "settings_not_object",
            "Akagi online settings must be a JSON object.",
        )

    issues: list[AkagiOnlineIssue] = []
    online = raw.get("online", False)
    if not isinstance(online, bool):
        issues.append(
            AkagiOnlineIssue(
                code="online_not_boolean",
                message="Akagi online setting 'online' must be a boolean.",
            )
        )
        online = False

    server = raw.get("server", DEFAULT_AKAGI_ONLINE_SERVER)
    if server is not None and not isinstance(server, str):
        issues.append(
            AkagiOnlineIssue(
                code="server_not_string",
                message="Akagi online setting 'server' must be a string.",
            )
        )
        server = None
    elif isinstance(server, str) and not server.strip():
        issues.append(
            AkagiOnlineIssue(
                code="server_empty",
                message="Akagi online setting 'server' must not be empty.",
            )
        )

    api_key = raw.get("api_key", "")
    if api_key is not None and not isinstance(api_key, str):
        issues.append(
            AkagiOnlineIssue(
                code="api_key_not_string",
                message="Akagi online setting 'api_key' must be a string.",
            )
        )
        api_key = ""

    api_key_text = api_key if isinstance(api_key, str) else ""
    api_key_present = bool(api_key_text.strip()) and api_key_text not in API_KEY_PLACEHOLDERS
    if online and not api_key_present:
        issues.append(
            AkagiOnlineIssue(
                code="api_key_missing",
                message="Online Mortal is enabled but api_key is missing or still a placeholder.",
            )
        )

    redacted = dict(raw)
    if "api_key" in redacted:
        redacted["api_key"] = _redact_api_key(api_key_text)

    return AkagiOnlineSettingsReport(
        ok=not any(issue.severity == "error" for issue in issues),
        path=str(settings_path),
        online=online,
        server=server.strip() if isinstance(server, str) else None,
        api_key_present=api_key_present,
        api_key_redacted=_redact_api_key(api_key_text) if api_key_text else None,
        redacted_settings=redacted,
        issues=issues,
    )


def _error_report(
    path: Path,
    code: str,
    message: str,
) -> AkagiOnlineSettingsReport:
    issue = AkagiOnlineIssue(code=code, message=message)
    return AkagiOnlineSettingsReport(
        ok=False,
        path=str(path),
        online=False,
        server=None,
        api_key_present=False,
        api_key_redacted=None,
        redacted_settings={},
        issues=[issue],
    )


def _redact_api_key(value: str) -> str:
    if not value:
        return ""
    if value in API_KEY_PLACEHOLDERS:
        return "<placeholder>"
    if len(value) <= 8:
        return "***"
    return f"{value[:4]}...{value[-4:]}"
