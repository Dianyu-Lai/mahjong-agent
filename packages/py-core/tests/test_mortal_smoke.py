import json
import os
import sys
from pathlib import Path

import pytest

from mahjong_agent.engines.config import parse_engine_command
from mahjong_agent.engines.mortal_smoke import (
    MORTAL_SMOKE_COMMAND_ENV,
    MORTAL_SMOKE_CWD_ENV,
    MORTAL_SMOKE_LIFECYCLE_ENV,
    MORTAL_SMOKE_REPLAY_ENV,
    MORTAL_SMOKE_TIMEOUT_ENV,
    MortalSmokeConfig,
    mortal_smoke_config_from_env,
    run_mortal_smoke,
)
from mahjong_agent.engines.mortal_smoke_cli import main as smoke_cli_main


BOT_DIR = Path(__file__).parent / "fixtures" / "mjai_bots"
REPLAY_PATH = Path("examples/simple_round.jsonl")
AKAGI_MORTAL4P_REPLAY_PATH = Path("examples/akagi_mortal4p_start_game.jsonl")


def bot_command(name: str) -> tuple[str, str]:
    return (sys.executable, str(BOT_DIR / name))


def bot_command_text(name: str) -> str:
    return f'"{sys.executable}" "{(BOT_DIR / name).as_posix()}"'


def quoted_command(*parts: str | Path) -> str:
    return " ".join(f'"{str(part)}"' for part in parts)


def smoke_config(
    bot_name: str,
    *,
    lifecycle: str = "one-shot",
    timeout_seconds: float = 1.0,
    engine_kind: str = "mjai-process",
) -> MortalSmokeConfig:
    return MortalSmokeConfig(
        command=bot_command(bot_name),
        replay_path=REPLAY_PATH,
        actor=0,
        engine_kind=engine_kind,
        lifecycle=lifecycle,  # type: ignore[arg-type]
        timeout_seconds=timeout_seconds,
    )


def test_smoke_module_works_with_one_shot_valid_fake_bot() -> None:
    result = run_mortal_smoke(smoke_config("discard_bot.py"))

    data = result.to_dict()
    assert data["ok"] is True
    assert data["events_applied"] == 8
    assert data["predictions_attempted"] == 8
    assert data["usable_decisions"] == 8
    assert data["invalid_decisions"] == 0
    json.dumps(data)


def test_smoke_module_works_with_persistent_valid_fake_bot() -> None:
    result = run_mortal_smoke(
        smoke_config("persistent_discard_bot.py", lifecycle="persistent")
    )

    assert result.ok is True
    assert result.engine_status["lifecycle"] == "persistent"
    assert result.usable_decisions == result.predictions_attempted


def test_smoke_result_records_invalid_decision_count() -> None:
    result = run_mortal_smoke(smoke_config("illegal_discard_bot.py"))

    assert result.ok is False
    assert result.invalid_decisions == result.predictions_attempted
    assert result.latest_engine_validation_status == "illegal"
    assert "does not have" in (result.latest_engine_diagnostic or "")


def test_smoke_result_records_unsupported_decision_count() -> None:
    result = run_mortal_smoke(smoke_config("unsupported_action_bot.py"))

    assert result.ok is False
    assert result.unsupported_decisions == result.predictions_attempted
    assert result.validation_status_counts["unsupported"] == result.predictions_attempted


def test_smoke_result_handles_timeout_cleanly() -> None:
    result = run_mortal_smoke(
        smoke_config("slow_bot.py", timeout_seconds=0.1)
    )

    assert result.ok is False
    assert result.unavailable_decisions == result.predictions_attempted
    assert result.latest_engine_validation_status == "unavailable"
    assert "timed out" in (result.latest_engine_diagnostic or "")


def test_smoke_result_handles_missing_command_cleanly() -> None:
    result = run_mortal_smoke(
        MortalSmokeConfig(command=(), replay_path=REPLAY_PATH)
    )

    assert result.ok is False
    assert result.configuration_error is not None
    assert "requires a non-empty command" in result.configuration_error["message"]
    assert result.events_applied == 0


def test_smoke_result_handles_malformed_output_cleanly() -> None:
    result = run_mortal_smoke(smoke_config("malformed_stdout_bot.py"))

    assert result.ok is False
    assert result.engine_error_decisions == result.predictions_attempted
    assert result.latest_engine_validation_status == "engine_error"
    assert "valid JSON" in (result.latest_engine_diagnostic or "")


def test_smoke_cli_prints_json_summary(capsys: pytest.CaptureFixture[str]) -> None:
    code = smoke_cli_main(
        [
            "--replay",
            str(REPLAY_PATH),
            "--actor",
            "0",
            "--command",
            bot_command_text("discard_bot.py"),
            "--engine-kind",
            "mjai-process",
            "--lifecycle",
            "one-shot",
            "--timeout",
            "1.0",
        ]
    )

    data = json.loads(capsys.readouterr().out)
    assert code == 0
    assert data["ok"] is True
    assert data["usable_decisions"] == data["predictions_attempted"]


def test_smoke_cli_passes_cwd_to_directory_based_bot(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    bot_path = tmp_path / "cwd_required_bot.py"
    marker_path = tmp_path / "marker.txt"
    marker_path.write_text("ok", encoding="utf-8")
    bot_path.write_text(
        "\n".join(
            [
                "import json",
                "from pathlib import Path",
                "import sys",
                "json.loads(sys.stdin.readline())",
                "if not Path('marker.txt').is_file():",
                "    print('missing marker', file=sys.stderr)",
                "    raise SystemExit(3)",
                "print(json.dumps({'type': 'dahai', 'actor': 0, 'pai': '4m'}), flush=True)",
            ]
        ),
        encoding="utf-8",
    )

    code = smoke_cli_main(
        [
            "--replay",
            str(REPLAY_PATH),
            "--actor",
            "0",
            "--command",
            quoted_command(sys.executable, bot_path),
            "--cwd",
            str(tmp_path),
            "--engine-kind",
            "mjai-process",
            "--timeout",
            "1.0",
        ]
    )

    data = json.loads(capsys.readouterr().out)
    assert code == 0
    assert data["ok"] is True
    assert data["usable_decisions"] == data["predictions_attempted"]


def test_smoke_accepts_start_game_bootstrap_fixture(
    tmp_path: Path,
) -> None:
    bot_path = tmp_path / "start_game_required_bot.py"
    bot_path.write_text(
        "\n".join(
            [
                "import json",
                "import sys",
                "events = json.loads(sys.stdin.readline())",
                "if not events or events[0].get('type') != 'start_game':",
                "    print('missing start_game', file=sys.stderr)",
                "    raise SystemExit(4)",
                "if events[-1].get('type') == 'start_game':",
                "    print(json.dumps({'type': 'none'}), flush=True)",
                "else:",
                "    print(json.dumps({'type': 'dahai', 'actor': 0, 'pai': '1m'}), flush=True)",
            ]
        ),
        encoding="utf-8",
    )

    result = run_mortal_smoke(
        MortalSmokeConfig(
            command=(sys.executable, str(bot_path)),
            replay_path=AKAGI_MORTAL4P_REPLAY_PATH,
            actor=0,
            engine_kind="mjai-process",
            lifecycle="one-shot",
            timeout_seconds=1.0,
        )
    )

    assert result.ok is True
    assert result.events_applied == 9
    assert result.predictions_attempted == 8
    assert result.usable_decisions == 8
    assert result.analysis_errors == []


def test_smoke_cli_returns_nonzero_for_configuration_error(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = smoke_cli_main(
        [
            "--replay",
            str(REPLAY_PATH),
            "--command",
            "",
            "--engine-kind",
            "mjai-process",
        ]
    )

    data = json.loads(capsys.readouterr().out)
    assert code == 2
    assert data["configuration_error"]["code"] == "engine_config_error"


def test_parse_engine_command_handles_quotes() -> None:
    command = parse_engine_command('"python executable" "path with spaces/bot.py"')

    assert command == ("python executable", "path with spaces/bot.py")


def test_mortal_smoke_env_helper_uses_env_vars(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(MORTAL_SMOKE_COMMAND_ENV, bot_command_text("discard_bot.py"))
    monkeypatch.setenv(MORTAL_SMOKE_LIFECYCLE_ENV, "one-shot")
    monkeypatch.setenv(MORTAL_SMOKE_TIMEOUT_ENV, "1.5")
    monkeypatch.setenv(MORTAL_SMOKE_REPLAY_ENV, str(REPLAY_PATH))
    monkeypatch.setenv(MORTAL_SMOKE_CWD_ENV, str(BOT_DIR))

    config = mortal_smoke_config_from_env(actor=2)

    assert config is not None
    assert config.actor == 2
    assert config.lifecycle == "one-shot"
    assert config.timeout_seconds == 1.5
    assert config.replay_path == str(REPLAY_PATH)
    assert config.cwd == str(BOT_DIR)


def test_optional_real_mortal_smoke_is_skipped_when_env_absent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(MORTAL_SMOKE_COMMAND_ENV, raising=False)

    config = mortal_smoke_config_from_env()

    assert config is None


@pytest.mark.mortal_smoke_real
def test_optional_real_mortal_smoke_from_env() -> None:
    config = mortal_smoke_config_from_env()
    if config is None:
        pytest.skip(f"Set {MORTAL_SMOKE_COMMAND_ENV} to run real Mortal smoke.")

    result = run_mortal_smoke(config)

    assert result.events_applied > 0, result.to_dict()
    assert result.predictions_attempted > 0, result.to_dict()
    assert result.latest_engine_validation_status is not None, result.to_dict()
    assert result.configuration_error is None, result.to_dict()
