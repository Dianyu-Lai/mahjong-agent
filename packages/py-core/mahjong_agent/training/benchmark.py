from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Iterable

from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.rules.discards import analyze_discards
from mahjong_agent.training.predict import predict_examples
from mahjong_agent.training.schema import (
    RED_FIVE_KINDS,
    action_index_to_tile,
    tile_to_action_index,
)


def benchmark_policies(
    dataset_path: str | Path,
    *,
    split: str = "test",
    checkpoint_path: str | Path | None = None,
    teacher_paths: dict[str, str | Path] | None = None,
    device: str = "auto",
    top_k: int = 3,
) -> dict:
    examples = [
        example
        for example in iter_policy_examples(dataset_path)
        if split == "all" or example.get("split") == split
    ]
    if not examples:
        raise ValueError(f"No examples found for split {split!r}.")

    reports = {
        "rule_shape": _evaluate_predictions(
            examples,
            {
                example["example_id"]: _shape_actions(example)
                for example in examples
            },
            top_k=top_k,
        )
    }
    if checkpoint_path is not None:
        resolved_checkpoint = Path(checkpoint_path).expanduser().resolve()
        predictions = predict_examples(
            resolved_checkpoint,
            examples,
            device=device,
            top_k=top_k,
        )
        reports["trained_policy"] = _evaluate_predictions(
            examples,
            predictions,
            top_k=top_k,
        )
        reports["trained_policy"]["audit"] = {
            "checkpoint": str(resolved_checkpoint),
            "checkpoint_sha256": _sha256_file(resolved_checkpoint),
        }
    for name, path in (teacher_paths or {}).items():
        predictions, audit = _load_teacher_predictions(
            path,
            dataset_path=dataset_path,
            split=split,
            expected_target_count=len(examples),
        )
        reports[name] = _evaluate_predictions(
            examples,
            predictions,
            top_k=top_k,
        )
        reports[name]["audit"] = audit
    return {
        "schema": "mahjong_policy_benchmark_v1",
        "dataset": str(Path(dataset_path).expanduser().resolve()),
        "dataset_sha256": _sha256_file(
            Path(dataset_path).expanduser().resolve()
        ),
        "split": split,
        "example_count": len(examples),
        "target": "recorded_source_discard",
        "policies": reports,
    }


def iter_policy_examples(path: str | Path) -> Iterable[dict]:
    resolved = Path(path).expanduser().resolve()
    if resolved.suffix.lower() == ".json":
        manifest = json.loads(resolved.read_text(encoding="utf-8"))
        if manifest.get("schema") == "mahjong_policy_corpus_v1":
            for shard in manifest.get("shards", []):
                yield from _read_jsonl(resolved.parent / shard["path"])
            return
    yield from _read_jsonl(resolved)


def _shape_actions(example: dict) -> list[int]:
    features = example["features"]
    counts = list(features["hand_counts34"])
    red_counts = list(features["hand_red_fives"])
    hand = []
    for red_count, kind in zip(red_counts, RED_FIVE_KINDS, strict=True):
        for _ in range(red_count):
            tile = action_index_to_tile(
                34 + RED_FIVE_KINDS.index(kind)
            )
            hand.append(tile)
            counts[kind] -= 1
    for kind, count in enumerate(counts):
        hand.extend(action_index_to_tile(kind) for _ in range(count))
    fixed_melds = (14 - len(hand)) // 3
    if not 0 <= fixed_melds <= 4 or len(hand) + 3 * fixed_melds != 14:
        return []
    ranked = [
        tile_to_action_index(option.tile)
        for option in analyze_discards(hand, fixed_melds=fixed_melds)
    ]
    legal = set(example["legal_actions"])
    return [action for action in ranked if action in legal]


def _evaluate_predictions(
    examples: list[dict],
    predictions: dict[str, list[int]],
    *,
    top_k: int,
) -> dict:
    covered = 0
    legal = 0
    top1 = 0
    topk = 0
    misses: Counter[str] = Counter()
    for example in examples:
        actions = predictions.get(example["example_id"], [])
        if not actions:
            misses["missing_prediction"] += 1
            continue
        covered += 1
        if actions[0] in example["legal_actions"]:
            legal += 1
        if actions[0] == example["action"]:
            top1 += 1
        if example["action"] in actions[:top_k]:
            topk += 1
    return {
        "coverage": covered / len(examples),
        "covered_examples": covered,
        "legal_action_rate": legal / covered if covered else None,
        "top1_accuracy": top1 / covered if covered else None,
        f"top{top_k}_accuracy": topk / covered if covered else None,
        "missing": dict(sorted(misses.items())),
    }


def _load_teacher_predictions(
    path: str | Path,
    *,
    dataset_path: str | Path,
    split: str,
    expected_target_count: int,
) -> tuple[dict[str, list[int]], dict]:
    resolved = Path(path).expanduser().resolve()
    result = {}
    record_count = 0
    for record in _read_jsonl(resolved):
        example_id = record.get("example_id")
        actions = record.get("actions")
        if actions is None and "action" in record:
            actions = [record["action"]]
        if not isinstance(example_id, str) or not isinstance(actions, list):
            raise ValueError(
                "Teacher records require example_id and actions (or action)."
            )
        if example_id in result:
            raise ValueError(
                f"Teacher predictions duplicate example_id: {example_id}"
            )
        parsed = []
        for action in actions:
            if isinstance(action, str):
                action = tile_to_action_index(Tile.from_mjai(action))
            if isinstance(action, bool) or not isinstance(action, int):
                raise ValueError("Teacher actions must be indices or mjai tiles.")
            parsed.append(action)
        result[example_id] = parsed
        record_count += 1

    manifest_path = resolved.with_suffix(resolved.suffix + ".manifest.json")
    if not manifest_path.exists():
        return result, {
            "status": "manifest_absent",
            "prediction_sha256": _sha256_file(resolved),
        }
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema") != "mahjong_mjai_teacher_predictions_v1":
        raise ValueError("Teacher prediction manifest schema is incompatible.")
    output = manifest.get("output")
    if not isinstance(output, dict):
        raise ValueError("Teacher prediction manifest is missing output audit.")
    actual_output_sha256 = _sha256_file(resolved)
    if output.get("sha256") != actual_output_sha256:
        raise ValueError("Teacher prediction output hash mismatch.")
    corpus = manifest.get("corpus")
    if not isinstance(corpus, dict):
        raise ValueError("Teacher prediction manifest is missing corpus audit.")
    resolved_dataset = Path(dataset_path).expanduser().resolve()
    if corpus.get("sha256") != _sha256_file(resolved_dataset):
        raise ValueError("Teacher prediction corpus hash mismatch.")
    if corpus.get("split") != split:
        raise ValueError("Teacher prediction split does not match benchmark.")
    if manifest.get("target_count") != expected_target_count:
        raise ValueError("Teacher prediction target count does not match benchmark.")
    if manifest.get("prediction_count") != record_count:
        raise ValueError("Teacher prediction record count mismatch.")
    expected_coverage = (
        record_count / expected_target_count if expected_target_count else 0.0
    )
    if manifest.get("coverage") != expected_coverage:
        raise ValueError("Teacher prediction coverage does not match records.")
    teacher = manifest.get("teacher")
    if not isinstance(teacher, dict):
        raise ValueError("Teacher prediction manifest is missing teacher audit.")
    return result, {
        "status": "verified",
        "manifest": str(manifest_path),
        "manifest_sha256": _sha256_file(manifest_path),
        "prediction_sha256": actual_output_sha256,
        "teacher": {
            "name": teacher.get("name"),
            "tile_dialect": teacher.get("tile_dialect"),
            "provenance": teacher.get("provenance"),
        },
    }


def _read_jsonl(path: Path) -> Iterable[dict]:
    with path.open("r", encoding="utf-8-sig") as source:
        for line_number, line in enumerate(source, start=1):
            if not line.strip():
                continue
            value = json.loads(line)
            if not isinstance(value, dict):
                raise ValueError(f"{path}:{line_number}: expected an object.")
            yield value


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_report(
    report: dict,
    path: str | Path,
    *,
    overwrite: bool,
) -> Path:
    resolved = Path(path).expanduser().resolve()
    if resolved.exists() and not overwrite:
        raise FileExistsError(f"Refusing to overwrite benchmark report: {resolved}")
    resolved.parent.mkdir(parents=True, exist_ok=True)
    temporary = resolved.with_name(f".{resolved.name}.tmp")
    try:
        temporary.write_text(
            json.dumps(
                report,
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        temporary.replace(resolved)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return resolved


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compare rule, Mortal/teacher, and trained policy outputs."
    )
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--split", default="test")
    parser.add_argument("--checkpoint")
    parser.add_argument(
        "--teacher",
        action="append",
        default=[],
        metavar="NAME=JSONL",
    )
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument("--output")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    teachers = {}
    for item in args.teacher:
        if "=" not in item:
            raise ValueError("--teacher must use NAME=JSONL.")
        name, path = item.split("=", 1)
        teachers[name] = path
    result = benchmark_policies(
        args.dataset,
        split=args.split,
        checkpoint_path=args.checkpoint,
        teacher_paths=teachers,
        device=args.device,
        top_k=args.top_k,
    )
    if args.output:
        _write_report(result, args.output, overwrite=args.overwrite)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
