from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mahjong_agent.training.dataset import _examples_from_path, _sha256_file
from mahjong_agent.training.schema import POLICY_SCHEMA, feature_schema_to_dict
from mahjong_agent.training.source_manifest import (
    GAME_SOURCE_MANIFEST_SCHEMA,
    MJAI_JSONL_FORMAT,
    ONE_GAME_PER_FILE,
    audit_mjai_game_file,
)


CORPUS_SCHEMA = "mahjong_policy_corpus_v1"
ALLOWED_RIGHTS = {"owned", "permitted", "redistributable", "synthetic"}
SPLITS = ("train", "validation", "test")
SELFPLAY_MANIFEST_SCHEMA = "mahjong_selfplay_corpus_v1"
SOURCE_MANIFEST_SCHEMAS = {
    SELFPLAY_MANIFEST_SCHEMA,
    GAME_SOURCE_MANIFEST_SCHEMA,
}


@dataclass(frozen=True, slots=True)
class CorpusBuildResult:
    manifest_path: Path
    example_count: int
    game_count: int
    shard_count: int


def build_policy_corpus(
    config_path: str | Path,
    output_dir: str | Path,
    *,
    overwrite: bool = False,
    allow_unknown_rights: bool = False,
) -> CorpusBuildResult:
    config_file = Path(config_path).expanduser().resolve()
    config = json.loads(config_file.read_text(encoding="utf-8"))
    if config.get("schema") != CORPUS_SCHEMA:
        raise ValueError(f"Corpus config schema must be {CORPUS_SCHEMA}.")
    seed = int(config.get("seed", 20260727))
    split_fractions = _split_fractions(config.get("splits"))
    shard_size = int(config.get("shard_size", 100_000))
    if shard_size <= 0:
        raise ValueError("shard_size must be positive.")

    output = Path(output_dir).expanduser().resolve()
    manifest_path = output / "corpus.manifest.json"
    if manifest_path.exists():
        if not overwrite:
            raise FileExistsError(f"Refusing to overwrite corpus: {manifest_path}")
        _clean_manifest_outputs(manifest_path, output)
    output.mkdir(parents=True, exist_ok=True)

    sources = _resolve_sources(
        config_file.parent,
        config.get("sources"),
        allow_unknown_rights=allow_unknown_rights,
    )
    shard_writer = _ShardWriter(output, shard_size)
    skipped: Counter[str] = Counter()
    action_counts: Counter[str] = Counter()
    split_examples: Counter[str] = Counter()
    split_games: dict[str, set[str]] = {name: set() for name in SPLITS}
    source_reports = []
    seen_hashes: set[str] = set()
    duplicate_files = 0
    try:
        for source in sources:
            source_skipped: Counter[str] = Counter()
            source_examples = 0
            file_records = []
            for path in source["files"]:
                sha256 = _sha256_file(path)
                duplicate = sha256 in seen_hashes
                if duplicate:
                    duplicate_files += 1
                    continue
                seen_hashes.add(sha256)
                file_records.append(
                    {"path": str(path), "sha256": sha256}
                )
                before = sum(source_skipped.values())
                for example in _examples_from_path(path, sha256, source_skipped):
                    split = frozen_game_split(
                        example["game_id"],
                        seed=seed,
                        fractions=split_fractions,
                    )
                    example["split"] = split
                    example["source"]["corpus_source_id"] = source["id"]
                    shard_writer.write(split, example)
                    split_examples[split] += 1
                    split_games[split].add(example["game_id"])
                    action_counts[example["action_tile"]] += 1
                    source_examples += 1
                _ = before
            skipped.update(source_skipped)
            source_reports.append(
                {
                    "id": source["id"],
                    "rights": source["rights"],
                    "usage": source["usage"],
                    "provenance": source.get("provenance"),
                    "source_manifest": source.get("source_manifest_report"),
                    "files": file_records,
                    "example_count": source_examples,
                    "skipped": dict(sorted(source_skipped.items())),
                }
            )
        shards = shard_writer.close()
    except Exception:
        shard_writer.abort()
        raise

    example_count = sum(split_examples.values())
    if example_count == 0:
        raise ValueError("Corpus produced no policy examples.")
    game_ids = set().union(*split_games.values())
    manifest = {
        "schema": CORPUS_SCHEMA,
        "policy_schema": POLICY_SCHEMA,
        "feature_schema": feature_schema_to_dict(),
        "seed": seed,
        "split_method": "sha256_game_id_threshold_v1",
        "split_fractions": split_fractions,
        "sources": source_reports,
        "shards": shards,
        "quality": {
            "example_count": example_count,
            "game_count": len(game_ids),
            "shard_count": len(shards),
            "duplicate_input_files_skipped": duplicate_files,
            "examples_by_split": dict(sorted(split_examples.items())),
            "games_by_split": {
                name: len(split_games[name]) for name in SPLITS
            },
            "skipped": dict(sorted(skipped.items())),
            "action_tile_distribution": dict(sorted(action_counts.items())),
            "game_split_overlap": any(
                split_games[left] & split_games[right]
                for index, left in enumerate(SPLITS)
                for right in SPLITS[index + 1 :]
            ),
        },
    }
    _atomic_json(manifest_path, manifest)
    return CorpusBuildResult(
        manifest_path=manifest_path,
        example_count=example_count,
        game_count=len(game_ids),
        shard_count=len(shards),
    )


def frozen_game_split(
    game_id: str,
    *,
    seed: int,
    fractions: dict[str, float],
) -> str:
    digest = hashlib.sha256(f"{seed}|{game_id}".encode()).digest()
    value = int.from_bytes(digest[:8], "big") / 2**64
    train_limit = fractions["train"]
    validation_limit = train_limit + fractions["validation"]
    if value < train_limit:
        return "train"
    if value < validation_limit:
        return "validation"
    return "test"


class _ShardWriter:
    def __init__(self, output: Path, shard_size: int) -> None:
        self.output = output
        self.shard_size = shard_size
        self.handles: dict[str, Any] = {}
        self.paths: dict[str, Path] = {}
        self.counts: Counter[str] = Counter()
        self.indices: Counter[str] = Counter()
        self.records: list[dict] = []

    def write(self, split: str, example: dict) -> None:
        if split not in self.handles:
            self._open(split)
        handle = self.handles[split]
        handle.write(
            json.dumps(
                example,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            )
            + "\n"
        )
        self.counts[split] += 1
        if self.counts[split] >= self.shard_size:
            self._finish(split)

    def close(self) -> list[dict]:
        for split in list(self.handles):
            self._finish(split)
        return sorted(
            self.records,
            key=lambda item: (item["split"], item["path"]),
        )

    def abort(self) -> None:
        for handle in self.handles.values():
            handle.close()
        for path in self.paths.values():
            path.unlink(missing_ok=True)

    def _open(self, split: str) -> None:
        index = self.indices[split]
        path = self.output / f"{split}-{index:05d}.jsonl"
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite shard: {path}")
        self.handles[split] = path.open("w", encoding="utf-8", newline="\n")
        self.paths[split] = path
        self.counts[split] = 0

    def _finish(self, split: str) -> None:
        handle = self.handles.pop(split)
        path = self.paths.pop(split)
        handle.close()
        count = self.counts.pop(split)
        self.records.append(
            {
                "path": path.name,
                "split": split,
                "example_count": count,
                "sha256": _sha256_file(path),
            }
        )
        self.indices[split] += 1


def _resolve_sources(
    base: Path,
    value: Any,
    *,
    allow_unknown_rights: bool,
) -> list[dict]:
    if not isinstance(value, list) or not value:
        raise ValueError("Corpus config requires a non-empty sources list.")
    result = []
    seen_ids = set()
    for item in value:
        if not isinstance(item, dict):
            raise ValueError("Each corpus source must be an object.")
        source_id = item.get("id")
        if not isinstance(source_id, str) or not source_id or source_id in seen_ids:
            raise ValueError("Corpus source ids must be non-empty and unique.")
        seen_ids.add(source_id)
        rights = item.get("rights", "unknown")
        if rights not in ALLOWED_RIGHTS and not allow_unknown_rights:
            raise ValueError(
                f"Source {source_id!r} rights={rights!r} is not allowed; "
                "use --allow-unknown-rights only for a deliberate local audit."
            )
        patterns = item.get("paths")
        if not isinstance(patterns, list) or not patterns:
            raise ValueError(f"Source {source_id!r} requires paths.")
        files = []
        for pattern in patterns:
            candidate = base / str(pattern)
            if candidate.is_file():
                files.append(candidate.resolve())
            elif candidate.is_dir():
                files.extend(
                    sorted(
                        path.resolve()
                        for path in candidate.glob("*.jsonl")
                    )
                )
            else:
                files.extend(
                    sorted(
                        path.resolve()
                        for path in base.glob(str(pattern))
                        if path.is_file()
                    )
                )
        if not files:
            raise FileNotFoundError(f"Source {source_id!r} matched no files.")
        unique_files = sorted(set(files))
        source_manifest_report = _verify_source_manifest(
            base,
            item.get("source_manifest"),
            source_id=source_id,
            rights=rights,
            files=unique_files,
        )
        if (
            rights in {"permitted", "redistributable"}
            and source_manifest_report is None
        ):
            raise ValueError(
                f"Source {source_id!r} rights={rights!r} requires "
                "source_manifest."
            )
        result.append(
            {
                **item,
                "id": source_id,
                "rights": rights,
                "usage": item.get("usage", "research"),
                "files": unique_files,
                "source_manifest_report": source_manifest_report,
            }
        )
    return result


def _verify_source_manifest(
    base: Path,
    value: Any,
    *,
    source_id: str,
    rights: str,
    files: list[Path],
) -> dict | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value:
        raise ValueError(
            f"Source {source_id!r} source_manifest must be a path string."
        )
    path = (base / value).resolve()
    if not path.is_file():
        raise FileNotFoundError(
            f"Source {source_id!r} manifest does not exist: {path}"
        )
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest_schema = manifest.get("schema")
    if manifest_schema not in SOURCE_MANIFEST_SCHEMAS:
        raise ValueError(
            f"Source {source_id!r} manifest schema must be one of "
            f"{sorted(SOURCE_MANIFEST_SCHEMAS)}."
        )
    generic_manifest = manifest_schema == GAME_SOURCE_MANIFEST_SCHEMA
    if generic_manifest:
        _validate_generic_source_metadata(manifest, source_id=source_id)
    manifest_rights = manifest.get("rights", {}).get("status")
    if manifest_rights != rights:
        raise ValueError(
            f"Source {source_id!r} rights {rights!r} do not match "
            f"manifest rights {manifest_rights!r}."
        )
    records = manifest.get("games")
    if not isinstance(records, list) or not records:
        raise ValueError(f"Source {source_id!r} manifest has no games.")
    manifest_files: dict[Path, str] = {}
    manifest_dir = path.parent.resolve()
    for record in records:
        if not isinstance(record, dict):
            raise ValueError(
                f"Source {source_id!r} manifest game must be an object."
            )
        name = record.get("path")
        sha256 = record.get("sha256")
        if not isinstance(name, str) or not isinstance(sha256, str):
            raise ValueError(
                f"Source {source_id!r} manifest game requires path and sha256."
            )
        relative_name = Path(name)
        game_path = (manifest_dir / relative_name).resolve()
        if (
            relative_name.is_absolute()
            or not game_path.is_relative_to(manifest_dir)
        ):
            raise ValueError(
                f"Source {source_id!r} manifest contains an unsafe game path."
            )
        if game_path in manifest_files:
            raise ValueError(
                f"Source {source_id!r} manifest contains duplicate game paths."
            )
        manifest_files[game_path] = sha256
    file_set = set(files)
    manifest_file_set = set(manifest_files)
    if file_set != manifest_file_set:
        missing = sorted(str(item) for item in manifest_file_set - file_set)
        extra = sorted(str(item) for item in file_set - manifest_file_set)
        raise ValueError(
            f"Source {source_id!r} files do not match its manifest; "
            f"missing_count={len(missing)}, extra_count={len(extra)}, "
            f"missing_sample={missing[:3]}, extra_sample={extra[:3]}."
        )
    for game_path, expected_sha256 in manifest_files.items():
        actual_sha256 = _sha256_file(game_path)
        if actual_sha256 != expected_sha256:
            raise ValueError(
                f"Source {source_id!r} hash mismatch for {game_path.name}."
            )
    boundary_audit = None
    if generic_manifest:
        boundary_audit = _verify_generic_game_boundaries(
            manifest,
            manifest_dir=manifest_dir,
            source_id=source_id,
        )
    declared_game_count = manifest.get("game_count")
    if declared_game_count != len(records):
        raise ValueError(
            f"Source {source_id!r} manifest game_count does not match games."
        )
    return {
        "path": str(path),
        "sha256": _sha256_file(path),
        "schema": manifest["schema"],
        "generator": manifest.get("generator"),
        "provenance": manifest.get("provenance"),
        "format": manifest.get("format"),
        "rights": manifest.get("rights"),
        "game_count": declared_game_count,
        "event_count": manifest.get("event_count"),
        "boundary_audit": boundary_audit,
    }


def _validate_generic_source_metadata(
    manifest: dict,
    *,
    source_id: str,
) -> None:
    provenance = manifest.get("provenance")
    if not isinstance(provenance, dict):
        raise ValueError(
            f"Source {source_id!r} manifest requires provenance."
        )
    for key in ("source", "revision", "selection"):
        value = provenance.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"Source {source_id!r} provenance requires {key}."
            )
    rights = manifest.get("rights")
    if not isinstance(rights, dict):
        raise ValueError(f"Source {source_id!r} manifest requires rights.")
    for key in ("status", "basis", "intended_use"):
        value = rights.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"Source {source_id!r} rights requires {key}."
            )
    expected_format = {
        "name": MJAI_JSONL_FORMAT,
        "encoding": "utf-8",
        "game_boundary": ONE_GAME_PER_FILE,
    }
    if manifest.get("format") != expected_format:
        raise ValueError(
            f"Source {source_id!r} manifest format must be "
            f"{expected_format}."
        )


def _verify_generic_game_boundaries(
    manifest: dict,
    *,
    manifest_dir: Path,
    source_id: str,
) -> dict:
    event_count = 0
    round_count = 0
    for record in manifest["games"]:
        path = (manifest_dir / record["path"]).resolve()
        audit = audit_mjai_game_file(path)
        if record.get("event_count") != audit["event_count"]:
            raise ValueError(
                f"Source {source_id!r} event_count mismatch for {path.name}."
            )
        if record.get("round_count") != audit["round_count"]:
            raise ValueError(
                f"Source {source_id!r} round_count mismatch for {path.name}."
            )
        event_count += int(audit["event_count"])
        round_count += int(audit["round_count"])
    if manifest.get("event_count") != event_count:
        raise ValueError(
            f"Source {source_id!r} manifest event_count does not match games."
        )
    return {
        "status": "verified",
        "mode": ONE_GAME_PER_FILE,
        "game_count": len(manifest["games"]),
        "event_count": event_count,
        "round_count": round_count,
    }


def _clean_manifest_outputs(manifest_path: Path, output: Path) -> None:
    previous = json.loads(manifest_path.read_text(encoding="utf-8"))
    for record in previous.get("shards", []):
        name = record.get("path")
        if not isinstance(name, str):
            continue
        target = (output / name).resolve()
        if target.parent != output.resolve():
            raise ValueError("Existing corpus manifest contains an unsafe shard path.")
        target.unlink(missing_ok=True)


def _split_fractions(value: Any) -> dict[str, float]:
    values = value or {"train": 0.8, "validation": 0.1, "test": 0.1}
    if not isinstance(values, dict) or set(values) != set(SPLITS):
        raise ValueError("splits must define train, validation, and test.")
    result = {name: float(values[name]) for name in SPLITS}
    if any(number <= 0 for number in result.values()):
        raise ValueError("Every split fraction must be positive.")
    if abs(sum(result.values()) - 1.0) > 1e-9:
        raise ValueError("Split fractions must sum to 1.")
    return result


def _atomic_json(path: Path, value: dict) -> None:
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build an audited, frozen-split, sharded policy corpus."
    )
    parser.add_argument("--config", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--allow-unknown-rights", action="store_true")
    args = parser.parse_args()
    result = build_policy_corpus(
        args.config,
        args.output_dir,
        overwrite=args.overwrite,
        allow_unknown_rights=args.allow_unknown_rights,
    )
    print(json.dumps({
        "manifest": str(result.manifest_path),
        "example_count": result.example_count,
        "game_count": result.game_count,
        "shard_count": result.shard_count,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
