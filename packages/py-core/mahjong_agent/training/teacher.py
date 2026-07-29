from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mahjong_agent.engines.mjai_process import (
    MjaiProcessConfig,
    MjaiProcessError,
    PersistentMjaiBotProcess,
)
from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.training.benchmark import iter_policy_examples
from mahjong_agent.training.schema import (
    action_index_to_tile,
    tile_to_action_index,
)


TEACHER_CONFIG_SCHEMA = "mahjong_mjai_teacher_config_v1"
TEACHER_MANIFEST_SCHEMA = "mahjong_mjai_teacher_predictions_v1"
SUPPORTED_TEACHER_TILE_DIALECTS = {
    "mjai_zero_red",
    "suffix_r_red_fives",
}
TEACHER_TILE_VALUE_KEYS = {
    "consumed",
    "dora_marker",
    "pai",
    "tehais",
    "tile",
    "tiles",
    "ura_markers",
}


@dataclass(frozen=True, slots=True)
class TeacherExportResult:
    output_path: Path
    manifest_path: Path
    target_count: int
    prediction_count: int
    skipped: dict[str, int]


def export_mjai_teacher_predictions(
    corpus_manifest_path: str | Path,
    config_path: str | Path,
    output_path: str | Path,
    *,
    split: str = "test",
    overwrite: bool = False,
) -> TeacherExportResult:
    corpus_path = Path(corpus_manifest_path).expanduser().resolve()
    corpus = json.loads(corpus_path.read_text(encoding="utf-8"))
    if corpus.get("schema") != "mahjong_policy_corpus_v1":
        raise ValueError("Teacher export requires a policy corpus manifest.")
    config_file = Path(config_path).expanduser().resolve()
    runtime = _load_teacher_config(config_file)
    output = Path(output_path).expanduser().resolve()
    manifest_path = output.with_suffix(output.suffix + ".manifest.json")
    if not overwrite:
        for path in (output, manifest_path):
            if path.exists():
                raise FileExistsError(
                    f"Refusing to overwrite teacher output: {path}"
                )
    output.parent.mkdir(parents=True, exist_ok=True)

    examples = [
        example
        for example in iter_policy_examples(corpus_path)
        if split == "all" or example.get("split") == split
    ]
    if not examples:
        raise ValueError(f"No examples found for split {split!r}.")
    files_by_sha = _corpus_files_by_sha(corpus)
    targets_by_sha: dict[str, list[dict]] = defaultdict(list)
    for example in examples:
        source = example.get("source")
        if not isinstance(source, dict):
            raise ValueError("Policy example requires source metadata.")
        source_sha256 = source.get("sha256")
        if source_sha256 not in files_by_sha:
            raise ValueError(
                "Policy example source hash is absent from corpus manifest."
            )
        targets_by_sha[source_sha256].append(example)

    temporary = output.with_name(f".{output.name}.tmp")
    skipped: Counter[str] = Counter()
    action_depths: Counter[int] = Counter()
    prediction_count = 0
    source_records = []
    try:
        with temporary.open("w", encoding="utf-8", newline="\n") as sink:
            for source_sha256, targets in sorted(targets_by_sha.items()):
                source_path = files_by_sha[source_sha256]
                if _sha256_file(source_path) != source_sha256:
                    raise ValueError(
                        f"Corpus source hash mismatch: {source_path}"
                    )
                records, source_skipped = _predict_source_file(
                    source_path,
                    targets,
                    runtime=runtime,
                )
                skipped.update(source_skipped)
                source_action_depths = Counter(
                    len(record["actions"]) for record in records
                )
                action_depths.update(source_action_depths)
                for record in records:
                    sink.write(_canonical_json(record) + "\n")
                    prediction_count += 1
                source_records.append(
                    {
                        "path": str(source_path),
                        "sha256": source_sha256,
                        "target_count": len(targets),
                        "prediction_count": len(records),
                        "action_depth_counts": dict(
                            sorted(source_action_depths.items())
                        ),
                        "skipped": dict(sorted(source_skipped.items())),
                    }
                )
        output_sha256 = _sha256_file(temporary)
        manifest = {
            "schema": TEACHER_MANIFEST_SCHEMA,
            "teacher": {
                "name": runtime["name"],
                "lifecycle": "persistent_per_actor_per_source_file",
                "executable": Path(runtime["command"][0]).name,
                "command_sha256": _sha256_json(runtime["command"]),
                "config_sha256": _sha256_file(config_file),
                "cwd": str(runtime["cwd"]) if runtime["cwd"] else None,
                "env_keys": sorted(runtime["env"]),
                "tile_dialect": runtime["tile_dialect"],
                "provenance": runtime["provenance"],
            },
            "corpus": {
                "path": str(corpus_path),
                "sha256": _sha256_file(corpus_path),
                "split": split,
            },
            "sources": source_records,
            "target_count": len(examples),
            "prediction_count": prediction_count,
            "coverage": prediction_count / len(examples),
            "action_depth_counts": dict(sorted(action_depths.items())),
            "skipped": dict(sorted(skipped.items())),
            "output": {
                "path": str(output),
                "sha256": output_sha256,
            },
        }
        temporary_manifest = manifest_path.with_name(
            f".{manifest_path.name}.tmp"
        )
        temporary_manifest.write_text(
            json.dumps(
                manifest,
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        temporary.replace(output)
        temporary_manifest.replace(manifest_path)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return TeacherExportResult(
        output_path=output,
        manifest_path=manifest_path,
        target_count=len(examples),
        prediction_count=prediction_count,
        skipped=dict(sorted(skipped.items())),
    )


def _predict_source_file(
    source_path: Path,
    targets: list[dict],
    *,
    runtime: dict[str, Any],
) -> tuple[list[dict], Counter[str]]:
    targets_by_line: dict[int, list[dict]] = defaultdict(list)
    actors = set()
    for example in targets:
        line = example["source"].get("line")
        actor = example.get("actor")
        if (
            isinstance(line, bool)
            or not isinstance(line, int)
            or isinstance(actor, bool)
            or not isinstance(actor, int)
            or actor not in range(4)
        ):
            raise ValueError("Teacher target requires valid source line and actor.")
        targets_by_line[line].append(example)
        actors.add(actor)

    processes = {
        actor: PersistentMjaiBotProcess(
            MjaiProcessConfig(
                command=_actor_command(runtime["command"], actor),
                cwd=runtime["cwd"],
                env=runtime["env"],
                actor=actor,
                timeout_seconds=runtime["timeout_seconds"],
                lifecycle="persistent",
            )
        )
        for actor in actors
    }
    last_reactions: dict[int, dict[str, Any]] = {}
    records = []
    skipped: Counter[str] = Counter()
    seen_example_ids = set()
    try:
        with source_path.open("r", encoding="utf-8-sig") as source:
            for line_number, line in enumerate(source, start=1):
                if not line.strip():
                    continue
                raw = json.loads(line)
                event = _event_mapping(raw)
                targets_here = targets_by_line.get(line_number, [])
                if targets_here and event.get("type") != "dahai":
                    raise ValueError(
                        f"Teacher target is not a dahai at "
                        f"{source_path}:{line_number}."
                    )
                for example in targets_here:
                    example_id = example["example_id"]
                    seen_example_ids.add(example_id)
                    reaction = last_reactions.get(example["actor"])
                    actions, reason = _reaction_actions(
                        reaction,
                        example,
                        tile_dialect=runtime["tile_dialect"],
                    )
                    if actions is None:
                        skipped[reason or "missing_reaction"] += 1
                        continue
                    records.append(
                        {
                            "example_id": example_id,
                            "actions": actions,
                            "teacher": runtime["name"],
                            "reaction": reaction,
                        }
                    )

                for actor, process in processes.items():
                    actor_event = _event_for_actor(
                        event,
                        actor,
                        tile_dialect=runtime["tile_dialect"],
                    )
                    try:
                        result = process.send_events([actor_event])
                    except MjaiProcessError as exc:
                        detail = (
                            f"Teacher process failed at {source_path}:"
                            f"{line_number} for actor {actor} while replaying "
                            f"{event.get('type', '<missing>')!r}: "
                            f"{exc.code}: {exc.message}"
                        )
                        if exc.stderr:
                            detail += (
                                "\nTeacher stderr tail:\n"
                                + exc.stderr.rstrip()[-4000:]
                            )
                        raise RuntimeError(detail) from exc
                    last_reactions[actor] = result.reaction
    finally:
        for process in processes.values():
            process.close()

    for example in targets:
        if example["example_id"] not in seen_example_ids:
            skipped["source_line_not_found"] += 1
    return records, skipped


def _actor_command(command: tuple[str, ...], actor: int) -> tuple[str, ...]:
    return tuple(item.replace("{actor}", str(actor)) for item in command)


def _event_for_actor(
    event: dict[str, Any],
    actor: int,
    *,
    tile_dialect: str = "mjai_zero_red",
) -> dict[str, Any]:
    value = dict(event)
    if value.get("type") == "start_game":
        value["id"] = actor
        value.setdefault(
            "names",
            ["player0", "player1", "player2", "player3"],
        )
        value.setdefault("num_players", 4)
    elif value.get("type") == "start_kyoku":
        hands = value.get("tehais")
        if not isinstance(hands, list) or len(hands) != 4:
            raise ValueError("start_kyoku requires four hands for teacher export.")
        value["tehais"] = [
            list(hand)
            if seat == actor
            else ["?"] * len(hand)
            for seat, hand in enumerate(hands)
        ]
    elif (
        value.get("type") == "tsumo"
        and value.get("actor") != actor
    ):
        value["pai"] = "?"
    return _encode_teacher_tile_dialect(value, tile_dialect)


def _reaction_action(
    reaction: dict[str, Any] | None,
    example: dict,
    *,
    tile_dialect: str = "mjai_zero_red",
) -> tuple[int | None, str | None]:
    if reaction is None:
        return None, "missing_reaction"
    if reaction.get("type") not in {"dahai", "discard"}:
        return None, "teacher_non_discard"
    tile_text = reaction.get("pai", reaction.get("tile"))
    if not isinstance(tile_text, str):
        return None, "teacher_missing_tile"
    tile_text = _decode_teacher_tile_text(tile_text, tile_dialect)
    try:
        tile = Tile.from_mjai(tile_text)
    except ValueError:
        return None, "teacher_invalid_tile"
    action = tile_to_action_index(tile)
    legal_actions = example.get("legal_actions", [])
    if action in legal_actions:
        return action, None
    same_kind_actions = [
        candidate
        for candidate in legal_actions
        if action_index_to_tile(candidate).same_kind(tile)
    ]
    if len(same_kind_actions) == 1:
        return same_kind_actions[0], None
    return None, "teacher_illegal_discard"


def _reaction_actions(
    reaction: dict[str, Any] | None,
    example: dict,
    *,
    tile_dialect: str = "mjai_zero_red",
    top_k: int = 3,
) -> tuple[list[int] | None, str | None]:
    primary, reason = _reaction_action(
        reaction,
        example,
        tile_dialect=tile_dialect,
    )
    if primary is None:
        return None, reason
    actions = [primary]
    if top_k <= 1 or reaction is None:
        return actions, None
    meta = reaction.get("meta")
    show = meta.get("show") if isinstance(meta, dict) else None
    items = show.get("items") if isinstance(show, dict) else None
    if not isinstance(items, list):
        return actions, None
    for item in items:
        if len(actions) >= top_k:
            break
        if not isinstance(item, dict):
            continue
        label = item.get("label")
        pais = item.get("pais")
        if (
            not isinstance(label, str)
            or not label.startswith("Dahai ")
            or not isinstance(pais, list)
            or not pais
            or not isinstance(pais[0], str)
        ):
            continue
        candidate, _ = _reaction_action(
            {"type": "dahai", "pai": pais[0]},
            example,
            tile_dialect=tile_dialect,
        )
        if candidate is not None and candidate not in actions:
            actions.append(candidate)
    return actions, None


def _load_teacher_config(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if value.get("schema") != TEACHER_CONFIG_SCHEMA:
        raise ValueError(
            f"Teacher config schema must be {TEACHER_CONFIG_SCHEMA}."
        )
    command = value.get("command")
    if (
        not isinstance(command, list)
        or not command
        or not all(isinstance(item, str) and item for item in command)
    ):
        raise ValueError("Teacher config command must be a non-empty string list.")
    cwd_value = value.get("cwd")
    cwd = None
    if cwd_value is not None:
        cwd = Path(cwd_value).expanduser()
        if not cwd.is_absolute():
            cwd = (path.parent / cwd).resolve()
        if not cwd.is_dir():
            raise FileNotFoundError(f"Teacher cwd does not exist: {cwd}")
    env = value.get("env", {})
    if not isinstance(env, dict) or not all(
        isinstance(key, str) and isinstance(item, str)
        for key, item in env.items()
    ):
        raise ValueError("Teacher config env must map strings to strings.")
    timeout_seconds = float(value.get("timeout_seconds", 5.0))
    if timeout_seconds <= 0:
        raise ValueError("Teacher timeout_seconds must be positive.")
    tile_dialect = value.get("tile_dialect", "mjai_zero_red")
    if tile_dialect not in SUPPORTED_TEACHER_TILE_DIALECTS:
        raise ValueError(
            "Teacher tile_dialect must be one of "
            f"{sorted(SUPPORTED_TEACHER_TILE_DIALECTS)}."
        )
    name = value.get("name", "mortal")
    if not isinstance(name, str) or not name:
        raise ValueError("Teacher name must be a non-empty string.")
    provenance = _load_teacher_provenance(
        value.get("provenance"),
        config_path=path,
        runtime_cwd=cwd,
    )
    return {
        "name": name,
        "command": tuple(command),
        "cwd": cwd,
        "env": dict(env),
        "timeout_seconds": timeout_seconds,
        "tile_dialect": tile_dialect,
        "provenance": provenance,
    }


def _encode_teacher_tile_dialect(value: Any, tile_dialect: str) -> Any:
    if tile_dialect not in SUPPORTED_TEACHER_TILE_DIALECTS:
        raise ValueError(f"Unsupported teacher tile dialect: {tile_dialect}")
    if tile_dialect == "mjai_zero_red":
        return value
    if isinstance(value, dict):
        return {
            key: (
                _encode_teacher_tile_value(item)
                if key in TEACHER_TILE_VALUE_KEYS
                else item
            )
            for key, item in value.items()
        }
    return value


def _encode_teacher_tile_value(value: Any) -> Any:
    if isinstance(value, list):
        return [
            _encode_teacher_tile_value(item)
            for item in value
        ]
    if isinstance(value, str):
        return {
            "0m": "5mr",
            "0p": "5pr",
            "0s": "5sr",
        }.get(value, value)
    return value


def _decode_teacher_tile_text(value: str, tile_dialect: str) -> str:
    if tile_dialect not in SUPPORTED_TEACHER_TILE_DIALECTS:
        raise ValueError(f"Unsupported teacher tile dialect: {tile_dialect}")
    if tile_dialect == "mjai_zero_red":
        return value
    return {
        "5mr": "0m",
        "5pr": "0p",
        "5sr": "0s",
    }.get(value, value)


def _load_teacher_provenance(
    value: Any,
    *,
    config_path: Path,
    runtime_cwd: Path | None,
) -> dict[str, Any] | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValueError("Teacher provenance must be an object.")
    metadata = {}
    for key in ("source", "revision", "license", "usage"):
        item = value.get(key)
        if not isinstance(item, str) or not item.strip():
            raise ValueError(
                f"Teacher provenance {key} must be a non-empty string."
            )
        metadata[key] = item.strip()

    artifacts = value.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        raise ValueError(
            "Teacher provenance artifacts must be a non-empty list."
        )
    base = runtime_cwd or config_path.parent
    seen_roles = set()
    records = []
    for artifact in artifacts:
        if not isinstance(artifact, dict):
            raise ValueError("Teacher provenance artifact must be an object.")
        role = artifact.get("role")
        path_value = artifact.get("path")
        if not isinstance(role, str) or not role.strip():
            raise ValueError(
                "Teacher provenance artifact role must be a non-empty string."
            )
        role = role.strip()
        if role in seen_roles:
            raise ValueError(
                f"Teacher provenance artifact role is duplicated: {role}"
            )
        seen_roles.add(role)
        if not isinstance(path_value, str) or not path_value:
            raise ValueError(
                "Teacher provenance artifact path must be a non-empty string."
            )
        resolved = Path(path_value).expanduser()
        if not resolved.is_absolute():
            resolved = (base / resolved).resolve()
        if not resolved.is_file():
            raise FileNotFoundError(
                f"Teacher provenance artifact does not exist: {resolved}"
            )
        actual_sha256 = _sha256_file(resolved)
        declared_sha256 = artifact.get("sha256")
        if declared_sha256 is not None:
            if (
                not isinstance(declared_sha256, str)
                or len(declared_sha256) != 64
                or any(
                    character not in "0123456789abcdefABCDEF"
                    for character in declared_sha256
                )
            ):
                raise ValueError(
                    "Teacher provenance artifact sha256 must be 64 hex "
                    "characters."
                )
            if actual_sha256 != declared_sha256.lower():
                raise ValueError(
                    f"Teacher provenance artifact hash mismatch: {resolved}"
                )
        records.append(
            {
                "role": role,
                "path": path_value,
                "bytes": resolved.stat().st_size,
                "sha256": actual_sha256,
            }
        )
    return {
        **metadata,
        "artifacts": records,
    }


def _corpus_files_by_sha(corpus: dict) -> dict[str, Path]:
    result = {}
    for source in corpus.get("sources", []):
        for record in source.get("files", []):
            path = record.get("path")
            sha256 = record.get("sha256")
            if not isinstance(path, str) or not isinstance(sha256, str):
                raise ValueError("Corpus source file requires path and sha256.")
            resolved = Path(path).expanduser().resolve()
            if sha256 in result and result[sha256] != resolved:
                raise ValueError("Corpus manifest has duplicate source hashes.")
            result[sha256] = resolved
    return result


def _event_mapping(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError("mjai log line must be an object.")
    nested = value.get("event")
    if isinstance(nested, dict):
        return dict(nested)
    return dict(value)


def _canonical_json(value: Any) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _sha256_json(value: Any) -> str:
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Export frozen-example discard predictions from a persistent "
            "mjai/Mortal teacher."
        )
    )
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--split", default="test")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    result = export_mjai_teacher_predictions(
        args.dataset,
        args.config,
        args.output,
        split=args.split,
        overwrite=args.overwrite,
    )
    print(
        json.dumps(
            {
                "output": str(result.output_path),
                "manifest": str(result.manifest_path),
                "target_count": result.target_count,
                "prediction_count": result.prediction_count,
                "skipped": result.skipped,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
