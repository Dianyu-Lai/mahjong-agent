from __future__ import annotations

import argparse
import hashlib
import json
import random
from dataclasses import asdict, dataclass
from pathlib import Path

from mahjong_agent.training.model import (
    SmallPolicyResNetConfig,
    build_policy_model,
    model_parameter_count,
    require_torch,
    resolve_torch_device,
)
from mahjong_agent.training.schema import (
    ACTION_SIZE,
    POLICY_SCHEMA,
    encode_feature_planes,
)


CHECKPOINT_FORMAT = "mahjong_policy_checkpoint_v0"


@dataclass(frozen=True, slots=True)
class TrainingConfig:
    epochs: int = 5
    batch_size: int = 64
    learning_rate: float = 1e-3
    weight_decay: float = 1e-4
    validation_fraction: float = 0.1
    gradient_accumulation_steps: int = 4
    amp: bool = True
    num_workers: int = 0
    seed: int = 20260727
    device: str = "auto"

    def __post_init__(self) -> None:
        if self.epochs <= 0:
            raise ValueError("epochs must be positive.")
        if self.batch_size <= 0:
            raise ValueError("batch_size must be positive.")
        if self.learning_rate <= 0:
            raise ValueError("learning_rate must be positive.")
        if self.weight_decay < 0:
            raise ValueError("weight_decay must be non-negative.")
        if not 0 < self.validation_fraction < 1:
            raise ValueError("validation_fraction must be between 0 and 1.")
        if self.gradient_accumulation_steps <= 0:
            raise ValueError(
                "gradient_accumulation_steps must be positive."
            )
        if self.num_workers < 0:
            raise ValueError("num_workers must be non-negative.")
        if self.device not in {"auto", "cpu", "cuda"}:
            raise ValueError("device must be auto, cpu, or cuda.")


class JsonlPolicyDataset:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path).expanduser().resolve()
        if not self.path.is_file():
            raise FileNotFoundError(f"Dataset or corpus manifest not found: {self.path}")
        self.entries, self.game_ids, self.split_labels = _dataset_index(self.path)
        if not self.entries:
            raise ValueError(f"Dataset has no examples: {self.path}")
        self._handles = {}

    def __len__(self) -> int:
        return len(self.entries)

    def __getitem__(self, index: int):
        path, offset = self.entries[index]
        if path not in self._handles:
            self._handles[path] = path.open("rb")
        handle = self._handles[path]
        handle.seek(offset)
        line = handle.readline()
        example = json.loads(line)
        _validate_example(example, index)
        torch = require_torch()
        features = torch.tensor(
            encode_feature_planes(example["features"]),
            dtype=torch.float32,
        )
        legal_mask = torch.zeros(ACTION_SIZE, dtype=torch.bool)
        legal_mask[example["legal_actions"]] = True
        target = torch.tensor(
            int(example["action"]),
            dtype=torch.long,
        )
        return features, legal_mask, target

    def __getstate__(self):
        state = dict(self.__dict__)
        state["_handles"] = {}
        return state

    def close(self) -> None:
        for handle in self._handles.values():
            handle.close()
        self._handles = {}


def train_policy(
    dataset_path: str | Path,
    output_dir: str | Path,
    *,
    model_config: SmallPolicyResNetConfig | None = None,
    training_config: TrainingConfig | None = None,
    dataset_manifest_path: str | Path | None = None,
    overwrite: bool = False,
) -> dict:
    torch = require_torch()
    model_config = model_config or SmallPolicyResNetConfig()
    training_config = training_config or TrainingConfig()
    output = Path(output_dir).expanduser().resolve()
    checkpoint_path = output / "model.pth"
    artifact_paths = [
        checkpoint_path,
        output / "config.json",
        output / "metrics.json",
        output / "dataset_manifest.json",
    ]
    if not overwrite:
        existing = next((path for path in artifact_paths if path.exists()), None)
        if existing is not None:
            raise FileExistsError(
                f"Refusing to overwrite training artifact: {existing}"
            )
    output.mkdir(parents=True, exist_ok=True)

    _seed_everything(torch, training_config.seed)
    device = resolve_torch_device(torch, training_config.device)
    dataset = JsonlPolicyDataset(dataset_path)
    try:
        (
            train_dataset,
            validation_dataset,
            split_strategy,
        ) = _split_dataset(
            torch,
            dataset,
            training_config.validation_fraction,
            training_config.seed,
        )
        train_loader = torch.utils.data.DataLoader(
            train_dataset,
            batch_size=training_config.batch_size,
            shuffle=True,
            num_workers=training_config.num_workers,
            pin_memory=device.type == "cuda",
        )
        validation_loader = torch.utils.data.DataLoader(
            validation_dataset,
            batch_size=training_config.batch_size,
            shuffle=False,
            num_workers=training_config.num_workers,
            pin_memory=device.type == "cuda",
        )

        model = build_policy_model(model_config).to(device)
        optimizer = torch.optim.AdamW(
            model.parameters(),
            lr=training_config.learning_rate,
            weight_decay=training_config.weight_decay,
        )
        loss_function = torch.nn.CrossEntropyLoss()
        use_amp = training_config.amp and device.type == "cuda"
        scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

        history = []
        best = None
        for epoch in range(1, training_config.epochs + 1):
            train_metrics = _run_epoch(
                torch,
                model,
                train_loader,
                device=device,
                loss_function=loss_function,
                optimizer=optimizer,
                scaler=scaler,
                use_amp=use_amp,
                gradient_accumulation_steps=(
                    training_config.gradient_accumulation_steps
                ),
            )
            validation_metrics = _run_epoch(
                torch,
                model,
                validation_loader,
                device=device,
                loss_function=loss_function,
            )
            epoch_metrics = {
                "epoch": epoch,
                "train": train_metrics,
                "validation": validation_metrics,
            }
            history.append(epoch_metrics)
            if _is_better(validation_metrics, best):
                best = validation_metrics
                _save_checkpoint(
                    torch,
                    checkpoint_path,
                    model,
                    model_config,
                    training_config,
                    epoch=epoch,
                    metrics=validation_metrics,
                )

        summary = {
            "checkpoint_format": CHECKPOINT_FORMAT,
            "policy_schema": POLICY_SCHEMA,
            "dataset": {
                "path": str(Path(dataset_path).expanduser().resolve()),
                "sha256": _sha256_file(
                    Path(dataset_path).expanduser().resolve()
                ),
                "examples": len(dataset),
                "train_examples": len(train_dataset),
                "validation_examples": len(validation_dataset),
                "split_strategy": split_strategy,
            },
            "device": str(device),
            "amp_enabled": use_amp,
            "model_config": model_config.to_dict(),
            "parameter_count": model_parameter_count(model),
            "training_config": asdict(training_config),
            "history": history,
            "best_validation": best,
            "checkpoint": str(checkpoint_path),
        }
        _write_json(output / "config.json", {
            "model": model_config.to_dict(),
            "training": asdict(training_config),
        })
        _write_json(output / "metrics.json", summary)
        _write_dataset_manifest(
            output / "dataset_manifest.json",
            dataset_path=Path(dataset_path).expanduser().resolve(),
            source_manifest_path=(
                Path(dataset_manifest_path).expanduser().resolve()
                if dataset_manifest_path is not None
                else None
            ),
        )
        return summary
    finally:
        dataset.close()


def _run_epoch(
    torch,
    model,
    loader,
    *,
    device,
    loss_function,
    optimizer=None,
    scaler=None,
    use_amp: bool = False,
    gradient_accumulation_steps: int = 1,
) -> dict:
    training = optimizer is not None
    model.train(training)
    if training:
        optimizer.zero_grad(set_to_none=True)

    total_loss = 0.0
    total_examples = 0
    top1_correct = 0
    top3_correct = 0
    legal_predictions = 0
    batches = len(loader)
    for batch_index, (features, legal_mask, targets) in enumerate(
        loader,
        start=1,
    ):
        features = features.to(device, non_blocking=True)
        legal_mask = legal_mask.to(device, non_blocking=True)
        targets = targets.to(device, non_blocking=True)
        context = (
            torch.autocast(
                device_type="cuda",
                dtype=torch.float16,
                enabled=use_amp,
            )
            if training
            else torch.no_grad()
        )
        with context:
            logits = model(features, legal_mask)
            loss = loss_function(logits, targets)

        if training:
            scaled_loss = loss / gradient_accumulation_steps
            scaler.scale(scaled_loss).backward()
            should_step = (
                batch_index % gradient_accumulation_steps == 0
                or batch_index == batches
            )
            if should_step:
                scaler.step(optimizer)
                scaler.update()
                optimizer.zero_grad(set_to_none=True)

        batch_size = targets.shape[0]
        total_loss += float(loss.detach().item()) * batch_size
        total_examples += batch_size
        predictions = logits.detach().topk(
            min(3, logits.shape[1]),
            dim=1,
        ).indices
        top1_correct += int((predictions[:, 0] == targets).sum().item())
        top3_correct += int(
            (predictions == targets.unsqueeze(1)).any(dim=1).sum().item()
        )
        legal_predictions += int(
            legal_mask.gather(1, predictions[:, :1]).sum().item()
        )

    return {
        "loss": total_loss / total_examples,
        "top1_accuracy": top1_correct / total_examples,
        "top3_accuracy": top3_correct / total_examples,
        "legal_action_rate": legal_predictions / total_examples,
        "examples": total_examples,
    }


def _split_dataset(torch, dataset, fraction: float, seed: int):
    if len(dataset) < 2:
        raise ValueError("Training requires at least two examples.")
    frozen = _frozen_split_indices(dataset.split_labels)
    if frozen is not None:
        train_indices, validation_indices = frozen
        return (
            torch.utils.data.Subset(dataset, train_indices),
            torch.utils.data.Subset(dataset, validation_indices),
            "frozen_game_hash_v1",
        )
    groups: dict[str, list[int]] = {}
    for index, game_id in enumerate(dataset.game_ids):
        groups.setdefault(game_id, []).append(index)
    if len(groups) >= 2:
        group_ids = list(groups)
        random.Random(seed).shuffle(group_ids)
        target = max(1, round(len(dataset) * fraction))
        validation_indices = []
        for game_id in group_ids:
            group = groups[game_id]
            if len(validation_indices) + len(group) >= len(dataset):
                continue
            validation_indices.extend(group)
            if len(validation_indices) >= target:
                break
        validation_set = set(validation_indices)
        train_indices = [
            index
            for index in range(len(dataset))
            if index not in validation_set
        ]
        return (
            torch.utils.data.Subset(dataset, train_indices),
            torch.utils.data.Subset(dataset, validation_indices),
            "game_group",
        )

    validation_count = max(1, round(len(dataset) * fraction))
    validation_count = min(validation_count, len(dataset) - 1)
    train_count = len(dataset) - validation_count
    train, validation = torch.utils.data.random_split(
        dataset,
        [train_count, validation_count],
        generator=torch.Generator().manual_seed(seed),
    )
    return train, validation, "example_fallback_single_game"


def _is_better(metrics: dict, best: dict | None) -> bool:
    if best is None:
        return True
    return (
        metrics["top1_accuracy"],
        -metrics["loss"],
    ) > (
        best["top1_accuracy"],
        -best["loss"],
    )


def _save_checkpoint(
    torch,
    path: Path,
    model,
    model_config: SmallPolicyResNetConfig,
    training_config: TrainingConfig,
    *,
    epoch: int,
    metrics: dict,
) -> None:
    temporary = path.with_name(f".{path.name}.tmp")
    torch.save(
        {
            "format": CHECKPOINT_FORMAT,
            "policy_schema": POLICY_SCHEMA,
            "model_config": model_config.to_dict(),
            "training_config": asdict(training_config),
            "epoch": epoch,
            "metrics": metrics,
            "model_state_dict": model.state_dict(),
        },
        temporary,
    )
    temporary.replace(path)


def _seed_everything(torch, seed: int) -> None:
    random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
        torch.backends.cudnn.benchmark = False
        torch.backends.cudnn.deterministic = True


def _dataset_index(
    path: Path,
) -> tuple[list[tuple[Path, int]], list[str], list[str | None]]:
    if path.suffix.lower() == ".json":
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if manifest.get("schema") == "mahjong_policy_corpus_v1":
            if manifest.get("policy_schema") != POLICY_SCHEMA:
                raise ValueError("Corpus policy schema is incompatible.")
            entries = []
            game_ids = []
            split_labels = []
            for shard in manifest.get("shards", []):
                shard_path = (path.parent / shard["path"]).resolve()
                if shard_path.parent != path.parent:
                    raise ValueError("Corpus manifest contains an unsafe shard path.")
                if not shard_path.is_file():
                    raise FileNotFoundError(f"Corpus shard not found: {shard_path}")
                if _sha256_file(shard_path) != shard.get("sha256"):
                    raise ValueError(f"Corpus shard hash mismatch: {shard_path}")
                shard_entries, shard_games, shard_splits = _jsonl_index(shard_path)
                if len(shard_entries) != shard.get("example_count"):
                    raise ValueError(f"Corpus shard count mismatch: {shard_path}")
                entries.extend((shard_path, offset) for offset in shard_entries)
                game_ids.extend(shard_games)
                split_labels.extend(shard_splits)
            return entries, game_ids, split_labels
    offsets, game_ids, split_labels = _jsonl_index(path)
    return [(path, offset) for offset in offsets], game_ids, split_labels


def _jsonl_index(
    path: Path,
) -> tuple[list[int], list[str], list[str | None]]:
    offsets = []
    game_ids = []
    split_labels = []
    with path.open("rb") as source:
        while True:
            offset = source.tell()
            line = source.readline()
            if not line:
                break
            if line.strip():
                offsets.append(offset)
                example = json.loads(line)
                game_id = example.get("game_id")
                if not isinstance(game_id, str) or not game_id:
                    raise ValueError(
                        "Every T1 example must contain a non-empty game_id."
                    )
                game_ids.append(game_id)
                split = example.get("split")
                split_labels.append(split if isinstance(split, str) else None)
    return offsets, game_ids, split_labels


def _frozen_split_indices(
    split_labels: list[str | None],
) -> tuple[list[int], list[int]] | None:
    if not split_labels or any(label is None for label in split_labels):
        return None
    train = [
        index for index, label in enumerate(split_labels) if label == "train"
    ]
    validation = [
        index
        for index, label in enumerate(split_labels)
        if label == "validation"
    ]
    unknown = {
        label
        for label in split_labels
        if label not in {"train", "validation", "test"}
    }
    if unknown:
        raise ValueError(f"Dataset contains unknown frozen splits: {sorted(unknown)}")
    if not train or not validation:
        raise ValueError(
            "Frozen corpus requires at least one train and validation example."
        )
    return train, validation


def _validate_example(example: dict, index: int) -> None:
    if example.get("schema") != POLICY_SCHEMA:
        raise ValueError(
            f"Example {index} has incompatible schema "
            f"{example.get('schema')!r}."
        )
    action = example.get("action")
    legal_actions = example.get("legal_actions")
    if (
        isinstance(action, bool)
        or not isinstance(action, int)
        or not 0 <= action < ACTION_SIZE
    ):
        raise ValueError(f"Example {index} has invalid action.")
    if (
        not isinstance(legal_actions, list)
        or action not in legal_actions
        or any(
            isinstance(item, bool)
            or not isinstance(item, int)
            or not 0 <= item < ACTION_SIZE
            for item in legal_actions
        )
    ):
        raise ValueError(f"Example {index} has invalid legal actions.")
    if not isinstance(example.get("features"), dict):
        raise ValueError(f"Example {index} has invalid features.")


def _write_dataset_manifest(
    path: Path,
    *,
    dataset_path: Path,
    source_manifest_path: Path | None,
) -> None:
    source_manifest = None
    if source_manifest_path is not None:
        source_manifest = json.loads(
            source_manifest_path.read_text(encoding="utf-8")
        )
        if source_manifest.get("schema") != POLICY_SCHEMA:
            raise ValueError("Dataset manifest schema does not match T1.")
    _write_json(
        path,
        {
            "schema": POLICY_SCHEMA,
            "dataset_path": str(dataset_path),
            "dataset_sha256": _sha256_file(dataset_path),
            "source_manifest": source_manifest,
        },
    )


def _write_json(path: Path, value: dict) -> None:
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Train the T1 small discard-policy ResNet."
    )
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--dataset-manifest")
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--channels", type=int, default=64)
    parser.add_argument("--blocks", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=1e-3)
    parser.add_argument("--weight-decay", type=float, default=1e-4)
    parser.add_argument("--validation-fraction", type=float, default=0.1)
    parser.add_argument("--gradient-accumulation-steps", type=int, default=4)
    parser.add_argument("--num-workers", type=int, default=0)
    parser.add_argument("--seed", type=int, default=20260727)
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    parser.add_argument("--no-amp", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    summary = train_policy(
        args.dataset,
        args.output_dir,
        model_config=SmallPolicyResNetConfig(
            channels=args.channels,
            blocks=args.blocks,
        ),
        training_config=TrainingConfig(
            epochs=args.epochs,
            batch_size=args.batch_size,
            learning_rate=args.learning_rate,
            weight_decay=args.weight_decay,
            validation_fraction=args.validation_fraction,
            gradient_accumulation_steps=args.gradient_accumulation_steps,
            amp=not args.no_amp,
            num_workers=args.num_workers,
            seed=args.seed,
            device=args.device,
        ),
        dataset_manifest_path=args.dataset_manifest,
        overwrite=args.overwrite,
    )
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
