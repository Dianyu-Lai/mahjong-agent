import json
import hashlib
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from mahjong_agent.engines.trained_policy import TrainedPolicyEngine
from mahjong_agent.engines.config import build_decision_engine
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.state.table_state import TableState
from mahjong_agent.training.dataset import build_policy_dataset
from mahjong_agent.training.benchmark import _write_report, benchmark_policies
from mahjong_agent.training.corpus import (
    CORPUS_SCHEMA,
    build_policy_corpus,
    frozen_game_split,
)
from mahjong_agent.training.model import SmallPolicyResNetConfig
from mahjong_agent.training.predict import predict_example
from mahjong_agent.training.schema import (
    ACTION_SIZE,
    FEATURE_CHANNELS,
    POLICY_SCHEMA,
    action_index_to_tile,
    encode_feature_planes,
    feature_schema_to_dict,
    table_to_policy_features,
    tile_to_action_index,
)
from mahjong_agent.training.selfplay import (
    _normalize_mjai_value,
    _normalize_red_tile_text,
    _own_fixed_melds,
)
from mahjong_agent.training.train import TrainingConfig, train_policy
from mahjong_agent.training.teacher import (
    TEACHER_CONFIG_SCHEMA,
    _actor_command,
    _event_for_actor,
    _load_teacher_config,
    _reaction_action,
    _reaction_actions,
    export_mjai_teacher_predictions,
)


EXAMPLE_LOG = (
    Path(__file__).parents[1] / "examples" / "simple_round.jsonl"
)
TRAINING_SMOKE_LOG = (
    Path(__file__).parents[1] / "examples" / "training_smoke.mjai.jsonl"
)
TSUMOGIRI_BOT = (
    Path(__file__).parent
    / "fixtures"
    / "mjai_bots"
    / "persistent_tsumogiri_bot.py"
)


def test_action_space_round_trips_all_tiles_including_red_fives() -> None:
    tiles = [
        action_index_to_tile(action) for action in range(ACTION_SIZE)
    ]

    assert len({tile.to_mjai() for tile in tiles}) == ACTION_SIZE
    assert [tile.to_mjai() for tile in tiles[-3:]] == ["0m", "0p", "0s"]
    assert [
        tile_to_action_index(tile) for tile in tiles
    ] == list(range(ACTION_SIZE))


def test_feature_encoder_has_versioned_stable_shape() -> None:
    table = TableState()
    first_event = json.loads(
        EXAMPLE_LOG.read_text(encoding="utf-8").splitlines()[0]
    )
    table.update(MjaiEvent.from_dict(first_event))

    features = table_to_policy_features(table, 0)
    planes = encode_feature_planes(features)
    schema = feature_schema_to_dict()

    assert len(planes) == FEATURE_CHANNELS == 66
    assert all(len(plane) == 34 for plane in planes)
    assert schema["name"] == POLICY_SCHEMA
    assert schema["action_size"] == 37
    assert schema["feature_channel_names"][0] == "hand_copy_1"
    assert schema["feature_channel_names"][-1] == "turn"


def test_dataset_builder_extracts_known_draw_phase_discard(tmp_path: Path) -> None:
    output = tmp_path / "examples.jsonl"

    result = build_policy_dataset([EXAMPLE_LOG], output)
    examples = [
        json.loads(line)
        for line in output.read_text(encoding="utf-8").splitlines()
    ]
    manifest = json.loads(
        result.manifest_path.read_text(encoding="utf-8")
    )

    assert result.example_count == 1
    assert result.skipped == {"not_draw_phase": 1}
    assert examples[0]["schema"] == POLICY_SCHEMA
    assert examples[0]["action_tile"] == "0m"
    assert examples[0]["action"] == 34
    assert examples[0]["action"] in examples[0]["legal_actions"]
    assert examples[0]["game_id"]
    assert manifest["example_count"] == 1
    assert manifest["output"]["sha256"]
    assert manifest["feature_schema"]["feature_channels"] == 66


def test_dataset_builder_refuses_accidental_overwrite(tmp_path: Path) -> None:
    output = tmp_path / "examples.jsonl"
    build_policy_dataset([EXAMPLE_LOG], output)

    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        build_policy_dataset([EXAMPLE_LOG], output)


def test_training_smoke_fixture_preserves_four_game_groups(
    tmp_path: Path,
) -> None:
    output = tmp_path / "smoke.jsonl"

    result = build_policy_dataset([TRAINING_SMOKE_LOG], output)
    examples = [
        json.loads(line)
        for line in output.read_text(encoding="utf-8").splitlines()
    ]

    assert result.example_count == 4
    assert len({example["game_id"] for example in examples}) == 4


def test_dataset_restricts_post_riichi_discard_to_drawn_tile(
    tmp_path: Path,
) -> None:
    events = [
        {"type": "start_game"},
        {
            "type": "start_kyoku",
            "bakaze": "E",
            "kyoku": 1,
            "honba": 0,
            "kyotaku": 0,
            "oya": 0,
            "scores": [25000] * 4,
            "dora_marker": "1p",
            "tehais": [
                [
                    "1m", "2m", "3m", "4m", "5m", "6m", "7m",
                    "8m", "9m", "1p", "2p", "3p", "E",
                ],
                ["1s"] * 13,
                ["2s"] * 13,
                ["3s"] * 13,
            ],
        },
        {"type": "tsumo", "actor": 0, "pai": "C"},
        {"type": "reach", "actor": 0},
        {"type": "dahai", "actor": 0, "pai": "E", "tsumogiri": False},
        {"type": "reach_accepted", "actor": 0},
        {"type": "tsumo", "actor": 1, "pai": "4s"},
        {"type": "dahai", "actor": 1, "pai": "4s", "tsumogiri": True},
        {"type": "tsumo", "actor": 2, "pai": "5s"},
        {"type": "dahai", "actor": 2, "pai": "5s", "tsumogiri": True},
        {"type": "tsumo", "actor": 3, "pai": "6s"},
        {"type": "dahai", "actor": 3, "pai": "6s", "tsumogiri": True},
        {"type": "tsumo", "actor": 0, "pai": "9p"},
        {"type": "dahai", "actor": 0, "pai": "9p", "tsumogiri": True},
    ]
    source = tmp_path / "riichi.jsonl"
    source.write_text(
        "\n".join(json.dumps(event) for event in events) + "\n",
        encoding="utf-8",
    )
    output = tmp_path / "examples.jsonl"

    build_policy_dataset([source], output)
    examples = [
        json.loads(line)
        for line in output.read_text(encoding="utf-8").splitlines()
    ]
    accepted_riichi = examples[-1]

    assert accepted_riichi["actor"] == 0
    assert accepted_riichi["action_tile"] == "9p"
    assert accepted_riichi["legal_actions"] == [
        tile_to_action_index(Tile.from_mjai("9p"))
    ]


def test_model_and_training_configs_match_rtx4060_baseline() -> None:
    model = SmallPolicyResNetConfig()
    training = TrainingConfig()

    assert model.channels == 64
    assert model.blocks == 8
    assert model.input_channels == FEATURE_CHANNELS
    assert training.batch_size == 64
    assert training.gradient_accumulation_steps == 4
    assert training.amp


def test_corpus_builder_audits_sources_freezes_games_and_writes_shards(
    tmp_path: Path,
) -> None:
    config = tmp_path / "corpus.json"
    config.write_text(
        json.dumps(
            {
                "schema": CORPUS_SCHEMA,
                "seed": 7,
                "shard_size": 2,
                "splits": {
                    "train": 0.5,
                    "validation": 0.25,
                    "test": 0.25,
                },
                "sources": [
                    {
                        "id": "synthetic-smoke",
                        "rights": "synthetic",
                        "usage": "test_only",
                        "provenance": "committed project fixture",
                        "paths": [str(TRAINING_SMOKE_LOG)],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    result = build_policy_corpus(config, tmp_path / "corpus")
    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    examples = [
        json.loads(line)
        for shard in manifest["shards"]
        for line in (result.manifest_path.parent / shard["path"])
        .read_text(encoding="utf-8")
        .splitlines()
    ]

    assert result.example_count == 4
    assert result.game_count == 4
    assert result.shard_count >= 2
    assert manifest["quality"]["game_split_overlap"] is False
    assert manifest["sources"][0]["rights"] == "synthetic"
    assert all(example["split"] in {"train", "validation", "test"} for example in examples)
    assert all(
        example["source"]["corpus_source_id"] == "synthetic-smoke"
        for example in examples
    )
    by_game = {}
    for example in examples:
        by_game.setdefault(example["game_id"], set()).add(example["split"])
    assert all(len(splits) == 1 for splits in by_game.values())

    benchmark = benchmark_policies(result.manifest_path, split="all")
    assert benchmark["example_count"] == 4
    assert benchmark["policies"]["rule_shape"]["coverage"] == 1.0
    assert benchmark["policies"]["rule_shape"]["legal_action_rate"] == 1.0

    teacher = tmp_path / "mortal-teacher.jsonl"
    teacher.write_text(
        json.dumps(
            {
                "example_id": examples[0]["example_id"],
                "actions": [examples[0]["action_tile"]],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    with_teacher = benchmark_policies(
        result.manifest_path,
        split="all",
        teacher_paths={"mortal": teacher},
    )
    assert with_teacher["policies"]["mortal"]["coverage"] == 0.25
    assert with_teacher["policies"]["mortal"]["top1_accuracy"] == 1.0
    assert with_teacher["policies"]["mortal"]["audit"]["status"] == (
        "manifest_absent"
    )


def test_corpus_builder_rejects_unknown_source_rights(tmp_path: Path) -> None:
    config = tmp_path / "corpus.json"
    config.write_text(
        json.dumps(
            {
                "schema": CORPUS_SCHEMA,
                "sources": [
                    {
                        "id": "unreviewed",
                        "rights": "unknown",
                        "paths": [str(TRAINING_SMOKE_LOG)],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="rights=.*not allowed"):
        build_policy_corpus(config, tmp_path / "corpus")


def test_corpus_builder_verifies_selfplay_source_manifest(
    tmp_path: Path,
) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    game = raw / "game-000000.mjai.jsonl"
    game.write_bytes(TRAINING_SMOKE_LOG.read_bytes())
    digest = hashlib.sha256(game.read_bytes()).hexdigest()
    source_manifest = raw / "selfplay.manifest.json"
    source_manifest.write_text(
        json.dumps(
            {
                "schema": "mahjong_selfplay_corpus_v1",
                "generator": {
                    "name": "riichienv",
                    "version": "test",
                    "license": "Apache-2.0",
                },
                "rights": {"status": "owned"},
                "game_count": 1,
                "games": [{"path": game.name, "sha256": digest}],
            }
        ),
        encoding="utf-8",
    )
    config = tmp_path / "corpus.json"
    relative_raw = Path("raw")
    config.write_text(
        json.dumps(
            {
                "schema": CORPUS_SCHEMA,
                "sources": [
                    {
                        "id": "local-selfplay",
                        "rights": "owned",
                        "source_manifest": str(
                            Path("raw") / source_manifest.name
                        ),
                        "paths": [str(relative_raw)],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    result = build_policy_corpus(config, tmp_path / "corpus")
    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))

    audit = manifest["sources"][0]["source_manifest"]
    assert audit["schema"] == "mahjong_selfplay_corpus_v1"
    assert audit["game_count"] == 1
    assert audit["rights"]["status"] == "owned"
    assert audit["sha256"]

    game.write_text("{}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="hash mismatch"):
        build_policy_corpus(config, tmp_path / "tampered-corpus")


def test_frozen_game_split_is_order_independent() -> None:
    fractions = {"train": 0.8, "validation": 0.1, "test": 0.1}

    first = frozen_game_split("game-123", seed=9, fractions=fractions)
    second = frozen_game_split("game-123", seed=9, fractions=fractions)

    assert first == second


def test_mjai_teacher_export_replays_frozen_examples_persistently(
    tmp_path: Path,
) -> None:
    corpus_config = tmp_path / "corpus.json"
    corpus_config.write_text(
        json.dumps(
            {
                "schema": CORPUS_SCHEMA,
                "sources": [
                    {
                        "id": "teacher-smoke",
                        "rights": "synthetic",
                        "paths": [str(TRAINING_SMOKE_LOG)],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    corpus = build_policy_corpus(corpus_config, tmp_path / "corpus")
    teacher_config = tmp_path / "teacher.json"
    teacher_config.write_text(
        json.dumps(
            {
                "schema": TEACHER_CONFIG_SCHEMA,
                "name": "fixture-tsumogiri",
                "command": [sys.executable, str(TSUMOGIRI_BOT)],
                "timeout_seconds": 2,
                "provenance": {
                    "source": "local-test-fixture",
                    "revision": "test-suite",
                    "license": "project-test-fixture",
                    "usage": "protocol-regression-only",
                    "artifacts": [
                        {
                            "role": "bot_entrypoint",
                            "path": str(TSUMOGIRI_BOT),
                        }
                    ],
                },
            }
        ),
        encoding="utf-8",
    )

    result = export_mjai_teacher_predictions(
        corpus.manifest_path,
        teacher_config,
        tmp_path / "teacher.jsonl",
        split="all",
    )
    report = benchmark_policies(
        corpus.manifest_path,
        split="all",
        teacher_paths={"fixture_teacher": result.output_path},
    )
    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))

    assert result.target_count == 4
    assert result.prediction_count == 4
    assert result.skipped == {}
    assert manifest["coverage"] == 1.0
    assert manifest["teacher"]["lifecycle"] == (
        "persistent_per_actor_per_source_file"
    )
    assert manifest["action_depth_counts"] == {"1": 4}
    provenance = manifest["teacher"]["provenance"]
    assert provenance["source"] == "local-test-fixture"
    assert provenance["artifacts"] == [
        {
            "role": "bot_entrypoint",
            "path": str(TSUMOGIRI_BOT),
            "bytes": TSUMOGIRI_BOT.stat().st_size,
            "sha256": hashlib.sha256(TSUMOGIRI_BOT.read_bytes()).hexdigest(),
        }
    ]
    assert report["policies"]["fixture_teacher"]["coverage"] == 1.0
    assert report["policies"]["fixture_teacher"]["legal_action_rate"] == 1.0
    assert report["policies"]["fixture_teacher"]["audit"]["status"] == (
        "verified"
    )

    records = [
        json.loads(line)
        for line in result.output_path.read_text(encoding="utf-8").splitlines()
    ]
    records[0]["teacher"] = "tampered"
    result.output_path.write_text(
        "".join(
            json.dumps(record, separators=(",", ":")) + "\n"
            for record in records
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="output hash mismatch"):
        benchmark_policies(
            corpus.manifest_path,
            split="all",
            teacher_paths={"fixture_teacher": result.output_path},
        )


def test_mjai_teacher_provenance_rejects_artifact_hash_mismatch(
    tmp_path: Path,
) -> None:
    artifact = tmp_path / "model.pth"
    artifact.write_bytes(b"checkpoint")
    config = tmp_path / "teacher.json"
    config.write_text(
        json.dumps(
            {
                "schema": TEACHER_CONFIG_SCHEMA,
                "command": [sys.executable, str(TSUMOGIRI_BOT)],
                "provenance": {
                    "source": "https://example.invalid/mortal",
                    "revision": "fixture",
                    "license": "AGPL-3.0-or-later",
                    "usage": "test-only",
                    "artifacts": [
                        {
                            "role": "checkpoint",
                            "path": artifact.name,
                            "sha256": "0" * 64,
                        }
                    ],
                },
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="artifact hash mismatch"):
        _load_teacher_config(config)


def test_mjai_teacher_view_masks_opponent_private_tiles() -> None:
    start = _event_for_actor(
        {
            "type": "start_kyoku",
            "tehais": [
                ["1m", "2m"],
                ["3m", "4m"],
                ["5m", "6m"],
                ["7m", "8m"],
            ],
        },
        2,
    )
    opponent_draw = _event_for_actor(
        {"type": "tsumo", "actor": 1, "pai": "9m"},
        2,
    )
    own_draw = _event_for_actor(
        {"type": "tsumo", "actor": 2, "pai": "9p"},
        2,
    )

    assert start["tehais"] == [
        ["?", "?"],
        ["?", "?"],
        ["5m", "6m"],
        ["?", "?"],
    ]
    assert opponent_draw["pai"] == "?"
    assert own_draw["pai"] == "9p"


def test_mjai_teacher_suffix_r_red_dialect_round_trips() -> None:
    start_game = _event_for_actor(
        {"type": "start_game", "names": ["0m", "1", "2", "3"]},
        0,
        tile_dialect="suffix_r_red_fives",
    )
    start = _event_for_actor(
        {
            "type": "start_kyoku",
            "dora_marker": "0p",
            "tehais": [
                ["0m", "5m"],
                ["0p", "1p"],
                ["0s", "1s"],
                ["E", "S"],
            ],
        },
        0,
        tile_dialect="suffix_r_red_fives",
    )
    action = tile_to_action_index(Tile.from_mjai("0m"))

    assert start_game["names"][0] == "0m"
    assert start["dora_marker"] == "5pr"
    assert start["tehais"][0] == ["5mr", "5m"]
    assert start["tehais"][1:] == [["?", "?"], ["?", "?"], ["?", "?"]]
    assert _reaction_action(
        {"type": "dahai", "pai": "5mr"},
        {"legal_actions": [action]},
        tile_dialect="suffix_r_red_fives",
    ) == (action, None)


def test_mjai_teacher_extracts_ranked_discard_actions_from_meta_show() -> None:
    red_five = tile_to_action_index(Tile.from_mjai("0m"))
    east = tile_to_action_index(Tile.from_mjai("E"))
    south = tile_to_action_index(Tile.from_mjai("S"))

    actions, reason = _reaction_actions(
        {
            "type": "dahai",
            "pai": "5mr",
            "meta": {
                "show": {
                    "items": [
                        {"label": "Dahai 5mr", "pais": ["5mr"]},
                        {"label": "Reach", "pais": ["E"]},
                        {"label": "Dahai E", "pais": ["E"]},
                        {"label": "Dahai S", "pais": ["S"]},
                    ]
                }
            },
        },
        {"legal_actions": [red_five, east, south]},
        tile_dialect="suffix_r_red_fives",
    )

    assert reason is None
    assert actions == [red_five, east, south]


def test_mjai_teacher_expands_actor_command_placeholder() -> None:
    assert _actor_command(
        ("python", "bot.py", "{actor}", "--seat={actor}"),
        3,
    ) == ("python", "bot.py", "3", "--seat=3")


def test_riichienv_red_tiles_are_normalized_recursively() -> None:
    assert _normalize_red_tile_text("5mr") == "0m"
    assert _normalize_red_tile_text("5p") == "5p"
    assert _normalize_mjai_value(
        {
            "pai": "5pr",
            "tehais": [["5sr", "5m"]],
            "consumed": ["5mr"],
        }
    ) == {
        "pai": "0p",
        "tehais": [["0s", "5m"]],
        "consumed": ["0m"],
    }


def test_selfplay_counts_only_the_acting_players_melds() -> None:
    observation = SimpleNamespace(
        player_id=2,
        melds=[[], [{"type": "pon"}], [], [{"type": "chi"}]],
    )

    assert _own_fixed_melds(observation) == 0

    observation.melds[2].append({"type": "ankan"})
    assert _own_fixed_melds(observation) == 1


def test_tiny_torch_training_checkpoint_and_engine_smoke(
    tmp_path: Path,
) -> None:
    pytest.importorskip("torch")
    dataset = tmp_path / "examples.jsonl"
    build_policy_dataset([TRAINING_SMOKE_LOG], dataset)
    artifacts = tmp_path / "artifacts"

    summary = train_policy(
        dataset,
        artifacts,
        model_config=SmallPolicyResNetConfig(channels=8, blocks=1),
        training_config=TrainingConfig(
            epochs=1,
            batch_size=2,
            validation_fraction=0.25,
            gradient_accumulation_steps=1,
            amp=False,
            device="cpu",
        ),
    )
    example = json.loads(
        dataset.read_text(encoding="utf-8").splitlines()[0]
    )
    prediction = predict_example(
        artifacts / "model.pth",
        example,
        device="cpu",
        top_k=3,
    )
    benchmark = benchmark_policies(
        dataset,
        split="all",
        checkpoint_path=artifacts / "model.pth",
        device="cpu",
    )
    report_path = _write_report(
        benchmark,
        tmp_path / "benchmark.json",
        overwrite=False,
    )
    engine = TrainedPolicyEngine(
        artifacts / "model.pth",
        device="cpu",
        top_k=3,
    )
    configured_engine = build_decision_engine(
        {
            "kind": "trained-policy",
            "checkpoint": str(artifacts / "model.pth"),
            "device": "cpu",
            "top_k": 3,
        }
    )
    table = TableState()
    for raw_line in TRAINING_SMOKE_LOG.read_text(
        encoding="utf-8"
    ).splitlines()[:3]:
        table.update(MjaiEvent.from_dict(json.loads(raw_line)))
    engine_decision = engine.predict(table, 0)

    assert summary["parameter_count"] > 0
    assert summary["dataset"]["split_strategy"] == "game_group"
    assert summary["best_validation"]["legal_action_rate"] == 1.0
    assert (artifacts / "model.pth").is_file()
    assert (artifacts / "config.json").is_file()
    assert (artifacts / "dataset_manifest.json").is_file()
    assert (artifacts / "metrics.json").is_file()
    assert prediction["candidates"]
    assert benchmark["schema"] == "mahjong_policy_benchmark_v1"
    assert benchmark["dataset_sha256"] == hashlib.sha256(
        dataset.read_bytes()
    ).hexdigest()
    assert benchmark["policies"]["trained_policy"]["coverage"] == 1.0
    assert benchmark["policies"]["trained_policy"]["audit"][
        "checkpoint_sha256"
    ] == hashlib.sha256((artifacts / "model.pth").read_bytes()).hexdigest()
    assert json.loads(report_path.read_text(encoding="utf-8")) == benchmark
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        _write_report(benchmark, report_path, overwrite=False)
    assert (
        benchmark["policies"]["trained_policy"]["legal_action_rate"]
        == 1.0
    )
    assert all(
        item["action"] in example["legal_actions"]
        for item in prediction["candidates"]
    )
    assert engine.checkpoint["policy_schema"] == POLICY_SCHEMA
    assert isinstance(configured_engine, TrainedPolicyEngine)
    assert engine_decision.candidates
    assert all(
        any(
            Tile.from_mjai(candidate.tile) == hand_tile
            for hand_tile in table.players[0].hand
        )
        for candidate in engine_decision.candidates
    )
