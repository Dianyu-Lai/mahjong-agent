import sys
from pathlib import Path

import pytest

from mahjong_agent.agent.realtime_agent import RealtimeAgent
from mahjong_agent.engines.mjai_process import (
    MjaiBotDecisionEngine,
    MjaiBotProcess,
    MjaiProcessConfig,
    MjaiProcessError,
    PersistentMjaiBotProcess,
    mjai_reaction_to_engine_decision,
)
from mahjong_agent.engines.mock_engine import MockDecisionEngine
from mahjong_agent.engines.mortal_client import MortalClient, MortalClientError
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.services.session_service import MahjongSession


BOT_DIR = Path(__file__).parent / "fixtures" / "mjai_bots"


def command(name: str) -> tuple[str, str]:
    return (sys.executable, str(BOT_DIR / name))


def start_kyoku_raw() -> dict:
    return {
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


def session_after_start_kyoku(engine=None) -> MahjongSession:
    session = MahjongSession(actor=0, agent=RealtimeAgent(engine=engine))
    session.apply_raw_event(start_kyoku_raw())
    return session


def process(name: str, *, timeout_seconds: float = 1.0, actor: int = 0) -> MjaiBotProcess:
    return MjaiBotProcess(
        MjaiProcessConfig(
            command=command(name),
            actor=actor,
            timeout_seconds=timeout_seconds,
        )
    )


def persistent_process(
    name: str,
    *,
    timeout_seconds: float = 1.0,
    actor: int = 0,
) -> PersistentMjaiBotProcess:
    return PersistentMjaiBotProcess(
        MjaiProcessConfig(
            command=command(name),
            actor=actor,
            timeout_seconds=timeout_seconds,
            lifecycle="persistent",
        )
    )


def test_mjai_process_returns_successful_reaction() -> None:
    result = process("discard_bot.py", actor=2).send_events(
        [MjaiEvent.from_dict(start_kyoku_raw())]
    )

    assert result.reaction == {"type": "dahai", "actor": 2, "pai": "5m"}
    assert result.stderr == ""
    assert result.returncode == 0


def test_mjai_process_config_defaults_to_one_shot_lifecycle() -> None:
    assert MjaiProcessConfig(command=command("discard_bot.py")).lifecycle == "one-shot"


def test_mjai_process_returns_none_reaction() -> None:
    result = process("none_bot.py").send_events([start_kyoku_raw()])

    decision = mjai_reaction_to_engine_decision(result.reaction, actor=0)

    assert result.reaction == {"type": "none"}
    assert decision.candidates == []
    assert decision.raw == {"reaction": {"type": "none"}, "stderr": ""}


def test_mjai_process_rejects_malformed_stdout() -> None:
    with pytest.raises(MjaiProcessError) as exc_info:
        process("malformed_stdout_bot.py").send_events([start_kyoku_raw()])

    assert exc_info.value.code == "malformed_stdout"
    assert "{not-json" in (exc_info.value.stdout or "")


def test_mjai_process_timeout_is_clear_error() -> None:
    with pytest.raises(MjaiProcessError) as exc_info:
        process("slow_bot.py", timeout_seconds=0.1).send_events([start_kyoku_raw()])

    assert exc_info.value.code == "timeout"


def test_mjai_process_nonzero_exit_captures_stderr() -> None:
    with pytest.raises(MjaiProcessError) as exc_info:
        process("exit_nonzero_bot.py").send_events([start_kyoku_raw()])

    assert exc_info.value.code == "nonzero_exit"
    assert "intentional failure" in (exc_info.value.stderr or "")


def test_mjai_process_empty_stdout_is_clear_error() -> None:
    with pytest.raises(MjaiProcessError) as exc_info:
        process("empty_stdout_bot.py").send_events([start_kyoku_raw()])

    assert exc_info.value.code == "empty_stdout"


def test_mjai_process_stderr_does_not_corrupt_protocol() -> None:
    result = process("stderr_bot.py").send_events([start_kyoku_raw()])

    assert result.reaction == {"type": "dahai", "pai": "1p"}
    assert "diagnostic line" in result.stderr


def test_mjai_process_missing_binary_is_clear_error() -> None:
    missing = MjaiBotProcess(
        MjaiProcessConfig(command=("definitely-not-a-real-mjai-bot",))
    )

    with pytest.raises(MjaiProcessError) as exc_info:
        missing.send_events([start_kyoku_raw()])

    assert exc_info.value.code == "missing_binary"


def test_mjai_reaction_maps_to_engine_decision() -> None:
    decision = mjai_reaction_to_engine_decision(
        {"type": "dahai", "actor": 0, "pai": "5m"},
        actor=0,
    )

    assert decision.actor == 0
    assert decision.candidates[0].action_type == "dahai"
    assert decision.candidates[0].tile == "5m"
    assert decision.candidates[0].tile_kind == 4
    assert decision.candidates[0].source == "mjai-process"


def test_mjai_bot_decision_engine_uses_session_event_history() -> None:
    engine = MjaiBotDecisionEngine(
        MjaiProcessConfig(command=command("discard_bot.py"), actor=0)
    )
    session = session_after_start_kyoku(engine=engine)

    result = session.apply_raw_event({"type": "tsumo", "actor": 0, "pai": "6m"})

    assert result.agent_analysis is not None
    assert result.agent_analysis.engine_decision is not None
    assert result.agent_analysis.engine_decision.candidates[0].tile == "5m"


def test_mjai_process_invalid_tile_reaches_guardrail() -> None:
    engine = MjaiBotDecisionEngine(
        MjaiProcessConfig(command=command("invalid_tile_bot.py"), actor=0)
    )
    session = session_after_start_kyoku(engine=engine)

    result = session.apply_raw_event({"type": "tsumo", "actor": 0, "pai": "6m"})

    assert result.agent_analysis is not None
    assert result.agent_analysis.engine_decision is not None
    assert result.agent_analysis.engine_validation is not None
    assert result.agent_analysis.engine_validation.status == "illegal"
    assert result.agent_analysis.engine_validation.issues[0].code == "invalid_tile"
    assert result.agent_analysis.recommended_action is None


def test_mjai_process_reach_discard_reaches_guardrail() -> None:
    engine = MjaiBotDecisionEngine(
        MjaiProcessConfig(command=command("reach_discard_bot.py"), actor=0)
    )
    session = session_after_start_kyoku(engine=engine)

    result = session.apply_raw_event({"type": "tsumo", "actor": 0, "pai": "6m"})

    assert result.agent_analysis is not None
    assert result.agent_analysis.engine_validation is not None
    assert result.agent_analysis.engine_validation.status == "valid"
    assert result.agent_analysis.recommended_action is not None
    assert result.agent_analysis.recommended_action.action_type == "reach"


def test_persistent_mjai_process_answers_multiple_requests_with_one_process() -> None:
    bot = persistent_process("persistent_counting_bot.py")
    try:
        first = bot.send_events([start_kyoku_raw()])
        second = bot.send_events(
            [start_kyoku_raw(), {"type": "tsumo", "actor": 0, "pai": "6m"}]
        )
    finally:
        bot.close()

    assert first.reaction["count"] == 1
    assert first.reaction["event_count"] == 1
    assert second.reaction["count"] == 2
    assert second.reaction["event_count"] == 2
    assert second.reaction["pid"] == first.reaction["pid"]


def test_persistent_mjai_reaction_maps_to_engine_decision() -> None:
    engine = MjaiBotDecisionEngine(
        MjaiProcessConfig(
            command=command("persistent_counting_bot.py"),
            actor=0,
            lifecycle="persistent",
        )
    )
    try:
        session = session_after_start_kyoku(engine=engine)
        assert session.event_index == 1
        decision = session.apply_raw_event({"type": "tsumo", "actor": 0, "pai": "6m"})
    finally:
        engine.close()

    assert decision.agent_analysis is not None
    assert decision.agent_analysis.engine_decision is not None
    assert decision.agent_analysis.engine_decision.candidates[0].tile == "5m"
    assert decision.agent_analysis.engine_decision.raw["reaction"]["count"] == 2


def test_persistent_none_reaction_maps_safely() -> None:
    engine = MjaiBotDecisionEngine(
        MjaiProcessConfig(
            command=command("persistent_none_bot.py"),
            actor=0,
            lifecycle="persistent",
        )
    )
    try:
        session = session_after_start_kyoku(engine=engine)
        assert session.event_index == 1
        result = session.apply_raw_event({"type": "tsumo", "actor": 0, "pai": "6m"})
    finally:
        engine.close()

    assert result.agent_analysis is not None
    assert result.agent_analysis.engine_decision is not None
    assert result.agent_analysis.engine_decision.candidates == []


def test_persistent_process_exit_is_clear_error() -> None:
    bot = persistent_process("persistent_exit_after_one_bot.py")
    try:
        bot.send_events([start_kyoku_raw()])
        with pytest.raises(MjaiProcessError) as exc_info:
            bot.send_events([start_kyoku_raw()])
    finally:
        bot.close()

    assert exc_info.value.code in {"process_exited", "broken_pipe"}


def test_persistent_process_timeout_is_clear_error() -> None:
    bot = persistent_process("persistent_slow_second_response_bot.py", timeout_seconds=0.1)
    try:
        bot.send_events([start_kyoku_raw()])
        with pytest.raises(MjaiProcessError) as exc_info:
            bot.send_events([start_kyoku_raw()])
        with pytest.raises(MjaiProcessError) as unavailable_info:
            bot.send_events([start_kyoku_raw()])
    finally:
        bot.close()

    assert exc_info.value.code == "timeout"
    assert unavailable_info.value.code == "unavailable"
    assert bot.status_summary()["status"] == "closed"


def test_persistent_process_close_is_idempotent() -> None:
    bot = persistent_process("persistent_counting_bot.py")
    bot.send_events([start_kyoku_raw()])

    bot.close()
    bot.close()

    assert bot.status_summary()["status"] == "closed"


def test_session_reset_closes_and_restarts_persistent_engine() -> None:
    engine = MjaiBotDecisionEngine(
        MjaiProcessConfig(
            command=command("persistent_counting_bot.py"),
            actor=0,
            lifecycle="persistent",
        )
    )
    session = session_after_start_kyoku(engine=engine)
    first_status = session.engine_status()

    session.reset()
    reset_status = session.engine_status()
    result = session.apply_raw_event(start_kyoku_raw())
    session.close()

    assert first_status["status"] == "running"
    assert reset_status["status"] == "closed"
    assert result.agent_analysis is not None
    assert result.agent_analysis.engine_decision is not None
    assert result.agent_analysis.engine_decision.raw["reaction"]["count"] == 1


def test_mortal_client_default_remains_safe_and_does_not_launch() -> None:
    session = session_after_start_kyoku()

    with pytest.raises(NotImplementedError, match="external command"):
        MortalClient().predict(session.table, actor=0)


def test_mortal_client_can_delegate_to_mjai_process_adapter() -> None:
    session = session_after_start_kyoku()
    client = MortalClient(command("discard_bot.py"), actor=0)

    decision = client.predict_with_events(
        session.table,
        actor=0,
        event_history=session.event_history,
    )

    assert decision.candidates[0].source == "mortal"
    assert decision.candidates[0].tile == "5m"


def test_mortal_client_missing_binary_wraps_process_error() -> None:
    session = session_after_start_kyoku()
    client = MortalClient(("definitely-not-a-real-mjai-bot",))

    with pytest.raises(MortalClientError) as exc_info:
        client.predict_with_events(session.table, actor=0, event_history=session.event_history)

    assert exc_info.value.code == "missing_binary"


def test_mock_decision_engine_behavior_remains_unchanged() -> None:
    session = session_after_start_kyoku()

    decision = MockDecisionEngine().predict(session.table, actor=0)

    assert decision.candidates[0].action_type == "dahai"
    assert decision.candidates[0].tile == "4m"
    assert decision.candidates[0].source == "mock"
