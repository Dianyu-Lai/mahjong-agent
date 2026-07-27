import json
from pathlib import Path

import pytest

from mahjong_agent.engines.trained_policy import TrainedPolicyEngine
from mahjong_agent.engines.config import build_decision_engine
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.state.table_state import TableState
from mahjong_agent.training.dataset import build_policy_dataset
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
from mahjong_agent.training.train import TrainingConfig, train_policy


EXAMPLE_LOG = (
    Path(__file__).parents[1] / "examples" / "simple_round.jsonl"
)
TRAINING_SMOKE_LOG = (
    Path(__file__).parents[1] / "examples" / "training_smoke.mjai.jsonl"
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


def test_model_and_training_configs_match_rtx4060_baseline() -> None:
    model = SmallPolicyResNetConfig()
    training = TrainingConfig()

    assert model.channels == 64
    assert model.blocks == 8
    assert model.input_channels == FEATURE_CHANNELS
    assert training.batch_size == 64
    assert training.gradient_accumulation_steps == 4
    assert training.amp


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
