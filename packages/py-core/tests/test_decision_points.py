import json
import sys
from pathlib import Path

from mahjong_agent.engines import EXTERNAL_ENGINE_ENV
from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.engines.mortal_runtime import mortal_runtime_config_from_dict
from mahjong_agent.review.decision_points import (
    build_decision_point_index,
    build_decision_point_index_from_report,
)
from mahjong_agent.review.mortal_runtime_recording import (
    run_mortal_runtime_recording_review,
)


FIXTURE = Path(__file__).parent / "fixtures" / "engines" / "mock_mortal_process.py"


def write_replay(tmp_path: Path) -> Path:
    path = tmp_path / "simple_round.jsonl"
    path.write_text(json.dumps(start_event()) + "\n", encoding="utf-8")
    return path


def start_event() -> dict:
    return {
        "type": "start_kyoku",
        "bakaze": "E",
        "kyoku": 1,
        "honba": 0,
        "kyotaku": 0,
        "oya": 0,
        "scores": [25000, 25000, 25000, 25000],
        "tehais": [
            ["4m", "5m", "1p", "2p", "3p", "5p", "5p", "1s", "2s", "3s", "E", "E", "E"],
            [],
            [],
            [],
        ],
        "dora_marker": "4m",
    }


def runtime_config(mode: str = "mortal_raw_aliases"):
    return mortal_runtime_config_from_dict(
        {
            "kind": "mortal_subprocess",
            "executable": sys.executable,
            "args": [str(FIXTURE), "--mode", mode],
            "timeout_s": 1.0,
            "startup_timeout_s": 1.0,
            "engine_name": "decision-point-test-runtime",
        }
    )


def make_recording(tmp_path: Path, monkeypatch, mode: str = "mortal_raw_aliases") -> dict:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    result = run_mortal_runtime_recording_review(
        runtime_config(mode),
        replay_path=write_replay(tmp_path),
        recording_root=tmp_path / "recordings",
    )
    assert result.ok is True
    return result.to_dict()


def test_decision_point_index_from_recording(tmp_path: Path, monkeypatch) -> None:
    report = make_recording(tmp_path, monkeypatch)
    recording_dir = Path(report["recording"]["path"])

    index = build_decision_point_index(recording_dir)

    point = index["decision_points"][0]
    assert index["schema"] == "decision_point_index_v2"
    assert index["summary"]["point_count"] == 1
    assert index["summary"]["usable_count"] == 1
    assert point["sequence"] == 1
    assert point["event_index"] == 0
    assert point["event_type"] == "start_kyoku"
    assert point["has_engine_result"] is True
    assert point["has_usable_recommendation"] is True
    assert point["engine_status"] == "ok"
    assert point["validation_status"] == "valid"
    assert point["recommended_action"]["action_type"] == "dahai"
    assert point["recommended_action"]["tile"] == "4m"
    assert point["snapshot"]["engine_result"]["ok"] is True
    assert point["has_shape_discard_options"] is False
    assert point["discard_option_count"] == 0


def test_decision_point_index_includes_bounded_draw_phase_options(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    replay_path = write_replay(tmp_path)
    with replay_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"type": "tsumo", "actor": 0, "pai": "9s"}) + "\n")
    result = run_mortal_runtime_recording_review(
        runtime_config("ok"),
        replay_path=replay_path,
        recording_root=tmp_path / "recordings",
    )

    index = build_decision_point_index_from_report(result.to_dict())
    point = index["decision_points"][1]

    assert index["summary"]["shape_candidate_point_count"] == 1
    assert point["has_shape_discard_options"] is True
    assert point["discard_option_count"] > 0
    assert len(point["discard_options"]) <= 8
    assert point["discard_options"][0]["rank"] == 1
    assert point["discard_options"][0]["tile"] == "9s"
    assert point["discard_options"][0]["total_effective_tiles"] == 8
    assert point["recommendation_shape_match"]["status"] == "exact"
    assert point["recommendation_shape_match"]["matched_option"]["tile"] == "4m"
    assert index["summary"]["shape_exact_match_count"] == 1
    assert index["summary"]["shape_kind_match_count"] == 0
    assert index["summary"]["shape_unmatched_count"] == 0


def test_recorded_draw_and_discard_are_temporally_linked(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    replay_path = write_replay(tmp_path)
    with replay_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"type": "tsumo", "actor": 0, "pai": "9s"}) + "\n")
        handle.write(
            json.dumps(
                {
                    "type": "dahai",
                    "actor": 0,
                    "pai": "9s",
                    "tsumogiri": True,
                }
            )
            + "\n"
        )
    result = run_mortal_runtime_recording_review(
        runtime_config("ok"),
        replay_path=replay_path,
        recording_root=tmp_path / "recordings",
    )

    index = build_decision_point_index_from_report(result.to_dict())
    draw_point = index["decision_points"][1]

    assert draw_point["actual_action"]["tile"] == "9s"
    assert draw_point["actual_action"]["tsumogiri"] is True
    assert draw_point["actual_shape_match"]["status"] == "exact"
    assert index["summary"]["actual_action_link_count"] == 1


def test_decision_point_index_accepts_pre_m41_report() -> None:
    index = build_decision_point_index_from_report(
        {
            "review": {
                "steps": [
                    {
                        "sequence": 1,
                        "event_type": "start_kyoku",
                        "shanten": 0,
                        "waits": [],
                    }
                ]
            }
        }
    )

    point = index["decision_points"][0]
    assert index["schema"] == "decision_point_index_v2"
    assert point["has_shape_discard_options"] is False
    assert point["discard_option_count"] == 0
    assert point["discard_options"] == []
    assert point["recommendation_shape_match"] is None


def test_decision_point_falls_back_for_pre_m43_shape_report() -> None:
    index = build_decision_point_index_from_report(
        {
            "review": {
                "steps": [
                    {
                        "sequence": 1,
                        "event_type": "tsumo",
                        "recommendation": {
                            "action_type": "dahai",
                            "tile": "1m",
                        },
                        "discard_option_count": 1,
                        "discard_options": [
                            {
                                "rank": 1,
                                "tile": "9s",
                                "tile_kind": 26,
                                "resulting_shanten": 0,
                                "best_types": ["normal"],
                                "total_effective_tiles": 8,
                                "wait_count": 2,
                                "ukeire_kind_count": 0,
                            }
                        ],
                    }
                ]
            }
        }
    )

    point = index["decision_points"][0]
    assert point["recommendation_shape_match"]["status"] == "unmatched"
    assert index["summary"]["shape_unmatched_count"] == 1


def test_decision_point_index_from_mortal_recording_report(
    tmp_path: Path,
    monkeypatch,
) -> None:
    report = make_recording(tmp_path, monkeypatch, mode="ok")

    index = build_decision_point_index_from_report(report)

    point = index["decision_points"][0]
    assert index["summary"]["usable_count"] == 1
    assert point["recommended_action"]["tile"] == "4m"
    assert point["issue_codes"] == []


def test_decision_point_index_tracks_engine_errors(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    result = run_mortal_runtime_recording_review(
        runtime_config("malformed"),
        replay_path=write_replay(tmp_path),
        recording_root=tmp_path / "recordings",
    )
    assert result.ok is False

    index = build_decision_point_index_from_report(result.to_dict())
    point = index["decision_points"][0]

    assert index["summary"]["error_count"] == 1
    assert point["has_engine_result"] is True
    assert point["has_usable_recommendation"] is False
    assert point["engine_status"] == "engine_error"
    assert "engine.invalid_response" in point["issue_codes"]


def temporal_report(
    *,
    recommendation_tile: str = "4m",
    actual_tile: str = "9s",
    actual_actor: int = 0,
    intermediate_steps: list[dict] | None = None,
    options: list[dict] | None = None,
    option_keys: list[dict] | None = None,
) -> dict:
    shape_options = options or [
        {
            "rank": 1,
            "tile": "9s",
            "tile_kind": 26,
            "resulting_shanten": 0,
            "best_types": ["normal"],
            "total_effective_tiles": 8,
            "wait_count": 2,
            "ukeire_kind_count": 0,
        },
        {
            "rank": 2,
            "tile": "4m",
            "tile_kind": 3,
            "resulting_shanten": 1,
            "best_types": ["normal"],
            "total_effective_tiles": 4,
            "wait_count": 0,
            "ukeire_kind_count": 4,
        },
    ]
    steps = [
        {
            "sequence": 1,
            "event_type": "tsumo",
            "actor": 0,
            "recommendation": {
                "action_type": "dahai",
                "tile": recommendation_tile,
            },
            "discard_option_count": len(option_keys or shape_options),
            "discard_options": shape_options,
            "discard_option_keys": option_keys or [
                {
                    "rank": option["rank"],
                    "tile": option["tile"],
                    "tile_kind": option["tile_kind"],
                }
                for option in shape_options
            ],
        }
    ]
    steps.extend(intermediate_steps or [])
    sequence = len(steps) + 1
    steps.append(
        {
            "sequence": sequence,
            "event_type": "dahai",
            "actor": 0,
            "event_action": {
                "action_type": "dahai",
                "actor": actual_actor,
                "tile": actual_tile,
                "tile_kind": Tile.from_mjai(actual_tile).kind_index(),
                "sequence": sequence,
                "event_index": sequence - 1,
            },
        }
    )
    return {"review": {"steps": steps}}


def test_decision_point_links_actual_discard_without_grading() -> None:
    index = build_decision_point_index_from_report(temporal_report())
    point = index["decision_points"][0]

    assert index["schema"] == "decision_point_index_v2"
    assert point["actual_action"]["tile"] == "9s"
    assert point["actual_shape_match"]["status"] == "exact"
    assert point["actual_shape_match"]["matched_option"]["rank"] == 1
    assert point["engine_actual_match"]["status"] == "different"
    assert index["summary"]["actual_action_link_count"] == 1
    assert index["summary"]["actual_shape_exact_count"] == 1
    assert index["summary"]["engine_actual_different_count"] == 1


def test_reach_between_decision_and_discard_preserves_link() -> None:
    report = temporal_report(
        intermediate_steps=[
            {"sequence": 2, "event_type": "reach", "actor": 0}
        ]
    )

    point = build_decision_point_index_from_report(report)["decision_points"][0]

    assert point["actual_action"]["tile"] == "9s"


def test_actor_mismatch_and_new_draw_stop_actual_link() -> None:
    actor_mismatch = build_decision_point_index_from_report(
        temporal_report(actual_actor=1)
    )["decision_points"][0]
    next_draw = build_decision_point_index_from_report(
        temporal_report(
            intermediate_steps=[
                {"sequence": 2, "event_type": "tsumo", "actor": 1}
            ]
        )
    )["decision_points"][0]

    assert actor_mismatch["actual_action"] is None
    assert next_draw["actual_action"] is None


def test_actual_red_five_and_rank_beyond_bounded_options() -> None:
    red_point = build_decision_point_index_from_report(
        temporal_report(
            recommendation_tile="5m",
            actual_tile="0m",
            options=[
                {
                    "rank": 1,
                    "tile": "0m",
                    "tile_kind": 4,
                    "resulting_shanten": 0,
                    "best_types": ["normal"],
                    "total_effective_tiles": 4,
                    "wait_count": 1,
                    "ukeire_kind_count": 0,
                }
            ],
        )
    )["decision_points"][0]
    keys = [
        {"rank": rank, "tile": f"{rank}m", "tile_kind": rank - 1}
        for rank in range(1, 10)
    ]
    rank_nine_point = build_decision_point_index_from_report(
        temporal_report(
            recommendation_tile="9m",
            actual_tile="9m",
            options=[
                {
                    **keys[0],
                    "resulting_shanten": 1,
                    "best_types": ["normal"],
                    "total_effective_tiles": 4,
                    "wait_count": 0,
                    "ukeire_kind_count": 4,
                }
            ],
            option_keys=keys,
        )
    )["decision_points"][0]

    assert red_point["actual_shape_match"]["status"] == "exact"
    assert red_point["engine_actual_match"]["status"] == "kind"
    assert rank_nine_point["actual_shape_match"]["matched_option"]["rank"] == 9
