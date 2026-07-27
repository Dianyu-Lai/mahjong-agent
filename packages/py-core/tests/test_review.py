import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mahjong_agent.api.app import create_app
from mahjong_agent.api.session_manager import SessionManager
from mahjong_agent.engines.config import EXTERNAL_ENGINE_ENV
from mahjong_agent.review import (
    ReviewError,
    collect_recording_issues,
    generate_recording_review,
    load_recording_artifacts,
    run_recording_regression,
)
from mahjong_agent.review.review_cli import main as review_cli_main


BOT_DIR = Path(__file__).parent / "fixtures" / "mjai_bots"


def bot_command(name: str) -> list[str]:
    return [sys.executable, str(BOT_DIR / name)]


def start_event(tehais: list[str] | None = None) -> dict:
    return {
        "type": "start_kyoku",
        "bakaze": "E",
        "kyoku": 1,
        "honba": 0,
        "kyotaku": 0,
        "oya": 0,
        "scores": [25000, 25000, 25000, 25000],
        "tehais": [
            tehais
            or [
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


def tenpai_event() -> dict:
    return start_event(
        [
            "1m",
            "2m",
            "3m",
            "8m",
            "9m",
            "2p",
            "3p",
            "4p",
            "5s",
            "6s",
            "7s",
            "E",
            "E",
        ]
    )


def create_recording(
    tmp_path: Path,
    *,
    engine: str | dict = "mock",
    event: dict | None = None,
) -> Path:
    manager = SessionManager()
    session_id = manager.create_session(
        actor=0,
        engine=engine,
        recording={"enabled": True, "directory": str(tmp_path)},
    )
    manager.apply_raw_event(session_id, event or start_event())
    return Path(manager.recording_info(session_id)["path"])


def test_load_valid_recording_artifacts(tmp_path: Path) -> None:
    recording_dir = create_recording(tmp_path)

    artifacts = load_recording_artifacts(recording_dir)

    assert artifacts.manifest["event_count"] == 1
    assert artifacts.events[0]["type"] == "start_kyoku"
    assert artifacts.steps[0]["sequence"] == 1


def test_missing_manifest_returns_clear_review_error(tmp_path: Path) -> None:
    recording_dir = create_recording(tmp_path)
    (recording_dir / "manifest.json").unlink()

    with pytest.raises(ReviewError, match="manifest.json"):
        load_recording_artifacts(recording_dir)


def test_malformed_steps_jsonl_returns_clear_review_error(tmp_path: Path) -> None:
    recording_dir = create_recording(tmp_path)
    (recording_dir / "steps.jsonl").write_text("{not-json\n", encoding="utf-8")

    with pytest.raises(ReviewError, match="Malformed steps.jsonl line 1"):
        load_recording_artifacts(recording_dir)


def test_review_report_includes_counts_and_shanten_summary(tmp_path: Path) -> None:
    recording_dir = create_recording(tmp_path)

    report = generate_recording_review(recording_dir).to_dict()

    assert report["event_count"] == 1
    assert report["step_count"] == 1
    assert isinstance(report["shanten"]["last"], int)


def test_review_report_includes_latest_waits_when_available(tmp_path: Path) -> None:
    recording_dir = create_recording(tmp_path, event=tenpai_event())

    report = generate_recording_review(recording_dir).to_dict()

    assert report["shanten"]["last"] == 0
    assert report["waits"]["first_tenpai_step"] == 1
    assert report["waits"]["latest"]


def test_review_report_includes_bounded_discard_option_summary(tmp_path: Path) -> None:
    manager = SessionManager()
    session_id = manager.create_session(
        actor=0,
        engine="mock",
        recording={"enabled": True, "directory": str(tmp_path)},
    )
    manager.apply_raw_event(session_id, start_event())
    manager.apply_raw_event(session_id, {"type": "tsumo", "actor": 0, "pai": "9s"})
    recording_dir = Path(manager.recording_info(session_id)["path"])

    report = generate_recording_review(recording_dir).to_dict()

    draw_step = report["steps"][1]
    assert draw_step["discard_option_count"] > 0
    assert len(draw_step["discard_options"]) <= 8
    assert draw_step["discard_options"][0]["tile"] == "9s"
    assert draw_step["discard_options"][0]["wait_count"] == 2
    assert report["discard_options"]["draw_phase_step_count"] == 1
    assert report["discard_options"]["latest_sequence"] == 2
    assert report["discard_options"]["latest_top_options"][0]["tile"] == "9s"
    assert draw_step["recommendation_shape_match"]["status"] == "exact"
    assert draw_step["recommendation_shape_match"]["matched_option"]["tile"] == "4m"
    assert report["recommendation_shape"]["evaluated_count"] == 1
    assert report["recommendation_shape"]["exact_count"] == 1
    assert report["recommendation_shape"]["not_available_count"] == 1
    assert report["recommendation_shape"]["latest_evaluated"]["status"] == "exact"


def test_shape_match_uses_candidates_beyond_bounded_review_list(tmp_path: Path) -> None:
    recording_dir = create_recording(tmp_path)
    steps_path = recording_dir / "steps.jsonl"
    step = json.loads(steps_path.read_text(encoding="utf-8"))
    labels = ["1m", "2m", "3m", "4m", "5m", "6m", "7m", "8m", "9m"]
    step["result"]["agent_analysis"]["rule_analysis"]["discard_options"] = [
        {
            "tile": tile,
            "tile_kind": index,
            "resulting_shanten": 1,
            "best_types": ["normal"],
            "waits": [],
            "ukeire": [],
            "total_effective_tiles": 4,
        }
        for index, tile in enumerate(labels)
    ]
    step["result"]["agent_analysis"]["recommended_action"] = {
        "action_type": "dahai",
        "tile": "9m",
        "tile_kind": 8,
    }
    steps_path.write_text(json.dumps(step) + "\n", encoding="utf-8")

    report = generate_recording_review(recording_dir).to_dict()
    summary = report["steps"][0]

    assert summary["discard_option_count"] == 9
    assert len(summary["discard_options"]) == 8
    assert summary["recommendation_shape_match"]["status"] == "exact"
    assert summary["recommendation_shape_match"]["matched_option"]["rank"] == 9


def test_review_flags_malformed_discard_option(tmp_path: Path) -> None:
    recording_dir = create_recording(tmp_path)
    steps_path = recording_dir / "steps.jsonl"
    step = json.loads(steps_path.read_text(encoding="utf-8"))
    step["result"]["agent_analysis"]["rule_analysis"]["discard_options"] = [
        {"tile": "9s"}
    ]
    steps_path.write_text(json.dumps(step) + "\n", encoding="utf-8")

    report = generate_recording_review(recording_dir).to_dict()

    assert report["steps"][0]["discard_option_count"] == 0
    assert any(issue["code"] == "invalid_discard_option" for issue in report["issues"])
    assert any(
        issue.code == "review.invalid_discard_option"
        for issue in collect_recording_issues(recording_dir)
    )


def test_review_retains_normalized_actual_discard_action(tmp_path: Path) -> None:
    manager = SessionManager()
    session_id = manager.create_session(
        actor=0,
        engine="mock",
        recording={"enabled": True, "directory": str(tmp_path)},
    )
    manager.apply_raw_event(session_id, start_event())
    manager.apply_raw_event(session_id, {"type": "tsumo", "actor": 0, "pai": "9s"})
    manager.apply_raw_event(
        session_id,
        {"type": "dahai", "actor": 0, "pai": "9s", "tsumogiri": True},
    )
    recording_dir = Path(manager.recording_info(session_id)["path"])

    report = generate_recording_review(recording_dir).to_dict()
    action = report["steps"][2]["event_action"]

    assert action == {
        "action_type": "dahai",
        "actor": 0,
        "tile": "9s",
        "tile_kind": 26,
        "sequence": 3,
        "event_index": 2,
        "tsumogiri": True,
    }
    assert report["actual_actions"] == {
        "discard_count": 1,
        "latest": action,
    }


def test_review_report_includes_engine_validation_counts(tmp_path: Path) -> None:
    recording_dir = create_recording(tmp_path)

    report = generate_recording_review(recording_dir).to_dict()

    assert report["engine_decisions"]["usable_count"] == 1
    assert report["engine_decisions"]["latest_recommendation"]["action_type"] == "dahai"


def test_invalid_engine_recording_produces_issue_summary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    recording_dir = create_recording(
        tmp_path,
        engine={
            "kind": "mjai-process",
            "command": bot_command("illegal_discard_bot.py"),
            "timeout_seconds": 1.0,
        },
    )

    report = generate_recording_review(recording_dir).to_dict()

    assert report["engine_decisions"]["invalid_count"] == 1
    assert any(issue["code"] == "engine_validation_illegal" for issue in report["issues"])


def test_manifest_count_mismatch_is_reported(tmp_path: Path) -> None:
    recording_dir = create_recording(tmp_path)
    manifest_path = recording_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["event_count"] = 99
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    report = generate_recording_review(recording_dir).to_dict()

    assert any(
        issue["code"] == "manifest_event_count_mismatch"
        for issue in report["issues"]
    )


def test_events_jsonl_replay_regression_passes_for_valid_recording(
    tmp_path: Path,
) -> None:
    recording_dir = create_recording(tmp_path)

    result = run_recording_regression(recording_dir).to_dict()

    assert result["passed"] is True
    assert result["replayed_event_count"] == 1
    assert result["replayed_step_count"] == 1


def test_regression_failure_is_structured_for_malformed_events(
    tmp_path: Path,
) -> None:
    recording_dir = create_recording(tmp_path)
    (recording_dir / "events.jsonl").write_text("{not-json\n", encoding="utf-8")

    result = run_recording_regression(recording_dir).to_dict()

    assert result["passed"] is False
    assert result["issues"][0]["code"] == "recording_load_failed"
    assert "Malformed events.jsonl line 1" in result["error"]


def test_review_cli_outputs_json_and_pretty_json(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    recording_dir = create_recording(tmp_path)

    assert review_cli_main(["summarize", str(recording_dir)]) == 0
    compact = capsys.readouterr().out
    assert json.loads(compact)["event_count"] == 1

    assert review_cli_main(["summarize", str(recording_dir), "--pretty"]) == 0
    pretty = capsys.readouterr().out
    assert "\n  " in pretty
    assert json.loads(pretty)["step_count"] == 1


def test_recording_review_api_endpoint_returns_summary(tmp_path: Path) -> None:
    api = TestClient(create_app())
    session_id = api.post(
        "/sessions",
        json={
            "actor": 0,
            "engine": "mock",
            "recording": {"enabled": True, "directory": str(tmp_path)},
        },
    ).json()["session_id"]
    api.post(f"/sessions/{session_id}/events", json={"event": start_event()})

    response = api.get(f"/sessions/{session_id}/recording/review")

    assert response.status_code == 200
    assert response.json()["event_count"] == 1


def test_recording_regression_api_endpoint_returns_result(tmp_path: Path) -> None:
    api = TestClient(create_app())
    session_id = api.post(
        "/sessions",
        json={
            "actor": 0,
            "engine": "mock",
            "recording": {"enabled": True, "directory": str(tmp_path)},
        },
    ).json()["session_id"]
    api.post(f"/sessions/{session_id}/events", json={"event": start_event()})

    response = api.get(f"/sessions/{session_id}/recording/regression")

    assert response.status_code == 200
    assert response.json()["passed"] is True
