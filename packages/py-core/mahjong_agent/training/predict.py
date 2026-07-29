from __future__ import annotations

import argparse
import json
from pathlib import Path

from mahjong_agent.training.model import (
    SmallPolicyResNetConfig,
    build_policy_model,
    require_torch,
    resolve_torch_device,
)
from mahjong_agent.training.schema import (
    ACTION_SIZE,
    POLICY_SCHEMA,
    action_index_to_tile,
    encode_feature_planes,
)
from mahjong_agent.training.train import CHECKPOINT_FORMAT


def load_policy_checkpoint(
    checkpoint_path: str | Path,
    *,
    device: str = "auto",
):
    torch = require_torch()
    resolved_device = resolve_torch_device(torch, device)
    path = Path(checkpoint_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Policy checkpoint not found: {path}")
    checkpoint = torch.load(
        path,
        map_location=resolved_device,
        weights_only=True,
    )
    if checkpoint.get("format") != CHECKPOINT_FORMAT:
        raise ValueError("Unsupported policy checkpoint format.")
    if checkpoint.get("policy_schema") != POLICY_SCHEMA:
        raise ValueError("Policy checkpoint schema is incompatible.")
    config = SmallPolicyResNetConfig.from_dict(
        checkpoint["model_config"]
    )
    model = build_policy_model(config).to(resolved_device)
    model.load_state_dict(checkpoint["model_state_dict"], strict=True)
    model.eval()
    return model, resolved_device, checkpoint


def predict_example(
    checkpoint_path: str | Path,
    example: dict,
    *,
    device: str = "auto",
    top_k: int = 5,
) -> dict:
    torch = require_torch()
    if top_k <= 0:
        raise ValueError("top_k must be positive.")
    legal_actions = _validated_legal_actions(example)

    model, resolved_device, checkpoint = load_policy_checkpoint(
        checkpoint_path,
        device=device,
    )
    features = torch.tensor(
        [encode_feature_planes(example["features"])],
        dtype=torch.float32,
        device=resolved_device,
    )
    legal_mask = torch.zeros(
        (1, ACTION_SIZE),
        dtype=torch.bool,
        device=resolved_device,
    )
    legal_mask[0, legal_actions] = True
    with torch.no_grad():
        logits = model(features, legal_mask)
        probabilities = torch.softmax(logits, dim=1)
    count = min(top_k, len(set(legal_actions)))
    values, indices = probabilities.topk(count, dim=1)
    candidates = [
        {
            "rank": rank,
            "action": int(action),
            "tile": action_index_to_tile(int(action)).to_mjai(),
            "probability": float(probability),
        }
        for rank, (action, probability) in enumerate(
            zip(indices[0].tolist(), values[0].tolist(), strict=True),
            start=1,
        )
    ]
    target = example.get("action")
    return {
        "policy_schema": POLICY_SCHEMA,
        "checkpoint_epoch": checkpoint.get("epoch"),
        "device": str(resolved_device),
        "candidates": candidates,
        "target_action": target,
        "target_tile": (
            action_index_to_tile(target).to_mjai()
            if isinstance(target, int) and 0 <= target < ACTION_SIZE
            else None
        ),
        "target_rank": next(
            (
                candidate["rank"]
                for candidate in candidates
                if candidate["action"] == target
            ),
            None,
        ),
    }


def predict_examples(
    checkpoint_path: str | Path,
    examples: list[dict],
    *,
    device: str = "auto",
    top_k: int = 5,
    batch_size: int = 256,
) -> dict[str, list[int]]:
    if top_k <= 0:
        raise ValueError("top_k must be positive.")
    if batch_size <= 0:
        raise ValueError("batch_size must be positive.")
    torch = require_torch()
    model, resolved_device, _ = load_policy_checkpoint(
        checkpoint_path,
        device=device,
    )
    predictions: dict[str, list[int]] = {}
    for start in range(0, len(examples), batch_size):
        batch = examples[start : start + batch_size]
        legal_actions_by_example = [
            _validated_legal_actions(example) for example in batch
        ]
        features = torch.tensor(
            [
                encode_feature_planes(example["features"])
                for example in batch
            ],
            dtype=torch.float32,
            device=resolved_device,
        )
        legal_mask = torch.zeros(
            (len(batch), ACTION_SIZE),
            dtype=torch.bool,
            device=resolved_device,
        )
        for row, legal_actions in enumerate(legal_actions_by_example):
            legal_mask[row, legal_actions] = True
        with torch.no_grad():
            logits = model(features, legal_mask)
            indices = logits.topk(
                min(top_k, ACTION_SIZE),
                dim=1,
            ).indices
        for example, legal_actions, row in zip(
            batch,
            legal_actions_by_example,
            indices.tolist(),
            strict=True,
        ):
            example_id = example.get("example_id")
            if not isinstance(example_id, str) or not example_id:
                raise ValueError("Example requires a non-empty example_id.")
            count = min(top_k, len(set(legal_actions)))
            predictions[example_id] = row[:count]
    return predictions


def _validated_legal_actions(example: dict) -> list[int]:
    if example.get("schema") != POLICY_SCHEMA:
        raise ValueError("Example schema is incompatible.")
    legal_actions = example.get("legal_actions")
    if (
        not isinstance(legal_actions, list)
        or not legal_actions
        or any(
            isinstance(action, bool)
            or not isinstance(action, int)
            or not 0 <= action < ACTION_SIZE
            for action in legal_actions
        )
    ):
        raise ValueError("Example legal_actions are invalid.")
    return legal_actions


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run T1 checkpoint inference on one policy example."
    )
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--example", required=True)
    parser.add_argument("--line", type=int, default=1)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument(
        "--device",
        choices=("auto", "cpu", "cuda"),
        default="auto",
    )
    args = parser.parse_args()

    example_path = Path(args.example).expanduser().resolve()
    lines = [
        line
        for line in example_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not 1 <= args.line <= len(lines):
        raise ValueError(
            f"--line must be in [1, {len(lines)}], got {args.line}."
        )
    result = predict_example(
        args.checkpoint,
        json.loads(lines[args.line - 1]),
        device=args.device,
        top_k=args.top_k,
    )
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
