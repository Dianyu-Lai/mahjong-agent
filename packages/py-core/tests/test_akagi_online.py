import json
from pathlib import Path

from mahjong_agent.engines.akagi_online import (
    AKAGI_BOT_CONFIG_ENV,
    DEFAULT_AKAGI_ONLINE_SERVER,
    check_akagi_online_settings,
)


def write_settings(path: Path, data: dict) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_check_akagi_online_settings_redacts_real_key(tmp_path: Path) -> None:
    path = write_settings(
        tmp_path / "settings.json",
        {
            "online": True,
            "server": DEFAULT_AKAGI_ONLINE_SERVER,
            "api_key": "test-api-key-1234",
        },
    )

    report = check_akagi_online_settings(path)
    data = report.to_dict()

    assert report.ok is True
    assert data["api_key_present"] is True
    assert data["api_key_redacted"] == "test...1234"
    assert data["redacted_settings"]["api_key"] == "test...1234"
    assert "test-api-key-1234" not in json.dumps(data)


def test_check_akagi_online_settings_rejects_placeholder_key(tmp_path: Path) -> None:
    path = write_settings(
        tmp_path / "settings.json",
        {
            "online": True,
            "server": DEFAULT_AKAGI_ONLINE_SERVER,
            "api_key": "REPLACE_WITH_DISCORD_API_KEY",
        },
    )

    report = check_akagi_online_settings(path)

    assert report.ok is False
    assert report.api_key_present is False
    assert report.redacted_settings["api_key"] == "<placeholder>"
    assert [issue.code for issue in report.issues] == ["api_key_missing"]


def test_check_akagi_online_settings_allows_offline_placeholder(tmp_path: Path) -> None:
    path = write_settings(
        tmp_path / "settings.json",
        {
            "online": False,
            "server": DEFAULT_AKAGI_ONLINE_SERVER,
            "api_key": "",
        },
    )

    report = check_akagi_online_settings(path)

    assert report.ok is True
    assert report.online is False
    assert report.api_key_present is False


def test_check_akagi_online_settings_reports_missing_file(tmp_path: Path) -> None:
    report = check_akagi_online_settings(tmp_path / "missing.json")

    assert report.ok is False
    assert report.issues[0].code == "settings_missing"


def test_check_akagi_online_settings_reports_type_errors(tmp_path: Path) -> None:
    path = write_settings(
        tmp_path / "settings.json",
        {
            "online": "yes",
            "server": 10,
            "api_key": ["secret"],
        },
    )

    report = check_akagi_online_settings(path)

    assert report.ok is False
    assert [issue.code for issue in report.issues] == [
        "online_not_boolean",
        "server_not_string",
        "api_key_not_string",
    ]


def test_akagi_bot_config_env_constant_matches_bot_contract() -> None:
    assert AKAGI_BOT_CONFIG_ENV == "AKAGI_BOT_CONFIG"
