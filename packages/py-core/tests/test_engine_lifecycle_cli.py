import json
import sys
from pathlib import Path

from mahjong_agent.replay.agent_analyze import main as agent_analyze_main


ROOT = Path(__file__).parents[1]
BOT_DIR = Path(__file__).parent / "fixtures" / "mjai_bots"


def test_agent_analyze_cli_accepts_persistent_engine_lifecycle(capsys) -> None:
    exit_code = agent_analyze_main(
        [
            str(ROOT / "examples" / "simple_round.jsonl"),
            "--actor",
            "0",
            "--engine",
            "mjai-process",
            "--engine-command",
            f"{sys.executable} {BOT_DIR / 'persistent_discard_bot.py'}",
            "--engine-lifecycle",
            "persistent",
            "--engine-timeout",
            "1.0",
        ]
    )

    output = json.loads(capsys.readouterr().out)

    assert exit_code == 0
    assert output
