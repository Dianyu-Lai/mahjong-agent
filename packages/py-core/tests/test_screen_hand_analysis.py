from __future__ import annotations

import argparse
import json

import pytest

from mahjong_agent.sources.screen_hand_analysis import (
    analyze_recognized_hand,
    infer_fixed_melds,
    valid_concealed_tile_counts,
)
from mahjong_agent.sources.screen_observation_recording import (
    ObservationRecorder,
    verify_observation_recording,
)
from mahjong_agent.sources.screen_recognizer import (
    Rect,
    RecognizedTile,
    ScreenRecognitionConfig,
    TileMatch,
)
from mahjong_agent.sources.screen_recognizer_cli import (
    ObservationStabilizer,
    _build_payload,
    _compact_payload,
    _human_payload,
    _parse_fixed_melds,
    _observation_key,
)


def test_stabilizer_requires_consecutive_reliable_frames() -> None:
    observation = (("1m",), ())
    stabilizer = ObservationStabilizer(required_frames=2)

    assert stabilizer.observe(observation) is False
    assert stabilizer.candidate_frames == 1
    assert stabilizer.observe(observation) is True
    assert stabilizer.candidate_frames == 2
    assert stabilizer.observe(observation) is False


def test_stabilizer_emits_failure_immediately_and_recovery_is_debounced() -> None:
    reliable = (("1m",), ())
    failed = (("1m",), (0,))
    stabilizer = ObservationStabilizer(required_frames=2)

    assert stabilizer.observe(reliable) is False
    assert stabilizer.observe(reliable) is True
    assert stabilizer.observe(failed) is True
    assert stabilizer.candidate_frames == 1
    assert stabilizer.observe(failed) is False
    assert stabilizer.observe(reliable) is False
    assert stabilizer.observe(reliable) is True


def test_stabilizer_rejects_invalid_frame_threshold() -> None:
    with pytest.raises(ValueError, match="at least 1"):
        ObservationStabilizer(required_frames=0)


def test_draw_phase_returns_ranked_discard_options() -> None:
    result = analyze_recognized_hand(
        ["1m", "1m", "2m", "3m", "4m", "5m", "6m", "7p", "8p", "9p", "E", "E", "C", "C"],
        top_discard_options=3,
    )

    assert result["status"] == "ready"
    assert result["phase"] == "draw"
    assert result["visibility"] == "own_hand_only"
    assert result["discard_option_count"] > 3
    assert len(result["discard_options"]) == 3
    assert [option["rank"] for option in result["discard_options"]] == [1, 2, 3]
    assert all("discard" in option for option in result["discard_options"])


def test_waiting_phase_returns_waits() -> None:
    result = analyze_recognized_hand(
        ["1m", "2m", "3m", "4m", "5m", "6m", "7m", "8m", "9m", "2p", "3p", "E", "E"]
    )

    assert result["status"] == "ready"
    assert result["phase"] == "waiting"
    assert result["shanten"]["best"] == 0
    assert {wait["tile"] for wait in result["waits"]} == {"1p", "4p"}


def test_open_hand_expected_counts_follow_fixed_melds() -> None:
    result = analyze_recognized_hand(
        ["1m", "2m", "3m", "4p", "5p", "6p", "7s", "8s", "9s", "E", "E"],
        fixed_melds=1,
    )

    assert result["status"] == "ready"
    assert result["phase"] == "draw"
    assert result["tile_count"] == 11


@pytest.mark.parametrize(
    ("tile_count", "expected"),
    [
        (14, 0),
        (13, 0),
        (11, 1),
        (10, 1),
        (8, 2),
        (7, 2),
        (5, 3),
        (4, 3),
        (2, 4),
        (1, 4),
    ],
)
def test_fixed_melds_are_inferred_from_stable_concealed_counts(
    tile_count: int, expected: int
) -> None:
    assert infer_fixed_melds(tile_count) == expected


def test_auto_fixed_melds_keeps_open_hand_analysis_ready() -> None:
    result = analyze_recognized_hand(
        ["1m", "2m", "3m", "4p", "5p", "6p", "7s", "8s", "9s", "E", "E"],
        fixed_melds=None,
    )

    assert result["status"] == "ready"
    assert result["phase"] == "draw"
    assert result["fixed_melds"] == 1
    assert result["fixed_melds_source"] == "inferred_from_concealed_tile_count"


def test_auto_fixed_melds_reports_transient_count_as_unresolved() -> None:
    result = analyze_recognized_hand(["1m", "2m", "3m"], fixed_melds=None)

    assert result["status"] == "not_ready"
    assert result["reason"] == "cannot_infer_fixed_melds"
    assert result["fixed_melds"] is None
    assert result["fixed_melds_source"] == "unresolved"
    assert result["expected_tile_counts"] == valid_concealed_tile_counts()


def test_fixed_meld_cli_value_supports_auto_and_explicit_override() -> None:
    assert _parse_fixed_melds("auto") is None
    assert _parse_fixed_melds("AUTO") is None
    assert _parse_fixed_melds("2") == 2

    with pytest.raises(
        argparse.ArgumentTypeError, match="auto or an integer from 0 to 4"
    ):
        _parse_fixed_melds("5")


def test_unexpected_tile_count_is_explicitly_not_ready() -> None:
    result = analyze_recognized_hand(["1m", "2m", "3m"])

    assert result["status"] == "not_ready"
    assert result["hand"] == ["1m", "2m", "3m"]
    assert result["tile_count"] == 3
    assert result["fixed_melds"] == 0
    assert result["visibility"] == "own_hand_only"
    assert result["reason"] == "unexpected_concealed_tile_count"
    assert result["expected_tile_counts"] == [13, 14]
    audit = result["context_audit"]
    assert audit["combined_recommendation"] == "shape_only"
    assert audit["capabilities"]["scoring"]["status"] == "unavailable"
    assert audit["capabilities"]["defense"]["status"] == "unavailable"


def test_invalid_recognition_with_five_same_tile_fails() -> None:
    with pytest.raises(ValueError, match="more than four"):
        analyze_recognized_hand(["1m"] * 5 + ["2m"] * 9)


def test_explicit_full_table_observation_unlocks_scoring_and_defense() -> None:
    context = {
        "schema": "passive_table_observation_v1",
        "coverage": {
            "round_context": True,
            "scores": True,
            "dora": True,
            "public_events": True,
        },
        "round": {
            "bakaze": "E",
            "kyoku": 1,
            "honba": 0,
            "kyotaku": 0,
            "oya": 0,
            "wall_remaining": 50,
        },
        "scores": [25000, 25000, 25000, 25000],
        "dora_indicators": ["4m"],
        "players": [
            {"seat": 0, "discards": [], "melds": [], "riichi": False},
            {"seat": 1, "discards": ["9s"], "melds": [], "riichi": True},
            {"seat": 2, "discards": [], "melds": [], "riichi": False},
            {"seat": 3, "discards": [], "melds": [], "riichi": False},
        ],
    }

    result = analyze_recognized_hand(
        [
            "4m", "5m", "1p", "2p", "3p", "5p", "5p",
            "1s", "2s", "3s", "E", "E", "E", "9s",
        ],
        observed_context=context,
    )

    assert result["visibility"] == "own_hand_plus_observed_context"
    assert result["context_audit"]["combined_recommendation"] == "full"
    assert result["table_analysis"]["discard_safety"]
    assert result["table_analysis"]["discard_advice"]["available_metrics"] == [
        "shanten",
        "effective_tiles",
        "wait_value",
        "safety",
    ]


def test_payload_blocks_analysis_when_any_region_is_low_confidence() -> None:
    config = ScreenRecognitionConfig.from_dict(
        {"template_dir": "templates", "min_confidence": 0.9, "hand_regions": []}
    )
    recognized = [
        RecognizedTile(
            region_index=0,
            region=Rect(x=0, y=0, width=1, height=1),
            best=TileMatch(tile="1m", confidence=0.5, distance=0.5),
        )
    ]

    payload = _build_payload(
        recognized=recognized,
        config=config,
        as_start_kyoku=False,
        dora_marker=None,
        analyze_hand=True,
    )

    assert payload["analysis"] == {
        "status": "blocked",
        "reason": "low_confidence_recognition",
        "low_confidence_region_indices": [0],
    }


def test_compact_payload_keeps_live_smoke_fields() -> None:
    payload = {
        "hand": ["1m"],
        "low_confidence": [],
        "frame": 4,
        "changed": True,
        "analysis": {"status": "not_ready"},
        "recognized": [{"large": "debug payload"}],
    }

    assert _compact_payload(payload) == {
        "hand": ["1m"],
        "recognition_gate": {"passed": True, "failed_region_indices": []},
        "frame": 4,
        "changed": True,
        "analysis": {"status": "not_ready"},
    }


def test_compact_payload_summarizes_discard_options() -> None:
    payload = {
        "hand": ["1m"] * 14,
        "low_confidence": [],
        "analysis": {
            "status": "ready",
            "phase": "draw",
            "tile_count": 14,
            "best_shanten": 1,
            "discard_option_count": 1,
            "discard_options": [
                {
                    "rank": 1,
                    "discard": "1m",
                    "shanten": {"best": 1, "normal": 1},
                    "waits": [],
                    "ukeire": [
                        {"tile": "2m", "remaining": 4, "resulting_shanten": 0}
                    ],
                    "total_effective_tiles": 4,
                }
            ],
        },
    }

    compact = _compact_payload(payload)

    assert compact["analysis"]["discard_options"] == [
        {
            "rank": 1,
            "discard": "1m",
            "shanten": 1,
            "effective_tiles": ["2m"],
            "total_effective_tiles": 4,
        }
    ]


def test_human_payload_summarizes_draw_recommendations_on_one_line() -> None:
    payload = {
        "hand": ["1m", "2m", "3m"],
        "low_confidence": [],
        "frame": 7,
        "analysis": {
            "status": "ready",
            "phase": "draw",
            "fixed_melds": 1,
            "best_shanten": 2,
            "discard_options": [
                {
                    "discard": "E",
                    "shanten": {"best": 2},
                    "total_effective_tiles": 31,
                },
                {
                    "discard": "9m",
                    "shanten": {"best": 2},
                    "total_effective_tiles": 28,
                },
            ],
        },
    }

    assert _human_payload(payload) == (
        "frame=7 gate=passed hand=1m 2m 3m | "
        "phase=draw melds=1 shanten=2 | discard E(s2,u31), 9m(s2,u28)"
    )


def test_human_payload_keeps_gate_failure_explicit() -> None:
    payload = {
        "hand": ["1m"],
        "low_confidence": [{"region_index": 2}, {"region_index": 4}],
        "analysis": {
            "status": "blocked",
            "reason": "low_confidence_recognition",
        },
    }

    assert _human_payload(payload) == (
        "gate=blocked regions=2,4 hand=1m | "
        "analysis=blocked(low_confidence_recognition)"
    )


def test_human_payload_summarizes_waiting_phase() -> None:
    payload = {
        "hand": ["1m", "2m"],
        "low_confidence": [],
        "analysis": {
            "status": "ready",
            "phase": "waiting",
            "fixed_melds": 0,
            "shanten": {"best": 0},
            "waits": [
                {"tile": "3m", "remaining": 4},
                {"tile": "6m", "remaining": 2},
            ],
        },
    }

    assert _human_payload(payload) == (
        "gate=passed hand=1m 2m | phase=waiting melds=0 shanten=0 | "
        "waits 3m:4 6m:2"
    )


def test_observation_key_changes_when_gate_fails_even_if_best_hand_is_same() -> None:
    config = ScreenRecognitionConfig.from_dict(
        {
            "template_dir": "templates",
            "min_confidence": 0.9,
            "min_margin": 0.02,
            "hand_regions": [],
        }
    )
    region = Rect(x=0, y=0, width=1, height=1)
    reliable = [
        RecognizedTile(
            region_index=0,
            region=region,
            best=TileMatch(tile="1m", confidence=0.99, distance=0.01),
            candidates=[
                TileMatch(tile="1m", confidence=0.99, distance=0.01),
                TileMatch(tile="2m", confidence=0.90, distance=0.10),
            ],
        )
    ]
    ambiguous = [
        RecognizedTile(
            region_index=0,
            region=region,
            best=TileMatch(tile="1m", confidence=0.95, distance=0.05),
            candidates=[
                TileMatch(tile="1m", confidence=0.95, distance=0.05),
                TileMatch(tile="2m", confidence=0.945, distance=0.055),
            ],
        )
    ]

    assert _observation_key(reliable, config=config) == (("1m",), ())
    assert _observation_key(ambiguous, config=config) == (("1m",), (0,))


def test_observation_recording_replays_shape_only_analysis(
    tmp_path,
) -> None:
    config = ScreenRecognitionConfig.from_dict(
        {
            "template_dir": "templates",
            "actor": 0,
            "hand_regions": [],
        }
    )
    hand = [
        "1m", "1m", "2m", "3m", "4m", "5m", "6m",
        "7p", "8p", "9p", "E", "E", "C", "C",
    ]
    payload = {
        "hand": hand,
        "low_confidence": [],
        "analysis": analyze_recognized_hand(
            hand,
            fixed_melds=0,
            top_discard_options=3,
        ),
    }
    recording = tmp_path / "observations.jsonl"

    with ObservationRecorder(
        recording,
        config=config,
        observed_context=None,
        analyze_hand=True,
        fixed_melds=0,
        top_discard_options=3,
    ) as recorder:
        recorder.record(payload)

    report = verify_observation_recording(recording)

    assert report["verified"] is True
    assert report["observation_count"] == 1
    assert report["analysis_verified"] == 1
    assert report["context_confidence"] == {"shape_only": 1}


def test_observation_recording_detects_payload_tampering(tmp_path) -> None:
    config = ScreenRecognitionConfig.from_dict(
        {"template_dir": "templates", "hand_regions": []}
    )
    recording = tmp_path / "observations.jsonl"
    with ObservationRecorder(
        recording,
        config=config,
        observed_context=None,
        analyze_hand=False,
        fixed_melds=None,
        top_discard_options=5,
    ) as recorder:
        recorder.record(
            {
                "hand": ["1m"],
                "low_confidence": [{"region_index": 0}],
            }
        )
    lines = recording.read_text(encoding="utf-8").splitlines()
    record = json.loads(lines[1])
    record["payload"]["hand"] = ["9m"]
    lines[1] = json.dumps(record)
    recording.write_text("\n".join(lines) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="payload hash mismatch"):
        verify_observation_recording(recording)


def test_table_observation_rejects_non_boolean_coverage() -> None:
    context = {
        "schema": "passive_table_observation_v1",
        "coverage": {"round_context": "yes"},
    }

    with pytest.raises(ValueError, match="coverage values must be booleans"):
        analyze_recognized_hand(
            [
                "1m", "1m", "2m", "3m", "4m", "5m", "6m",
                "7p", "8p", "9p", "E", "E", "C", "C",
            ],
            observed_context=context,
        )
