from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.state.table_state import TableState
from mahjong_agent.training.schema import (
    POLICY_SCHEMA,
    encode_feature_planes,
    feature_schema_to_dict,
    legal_discard_actions,
    table_to_policy_features,
    tile_to_action_index,
)


@dataclass(frozen=True, slots=True)
class DatasetBuildResult:
    output_path: Path
    manifest_path: Path
    example_count: int
    skipped: dict[str, int]


def build_policy_dataset(
    input_paths: Sequence[str | Path],
    output_path: str | Path,
    *,
    manifest_path: str | Path | None = None,
    overwrite: bool = False,
) -> DatasetBuildResult:
    inputs = [Path(path).expanduser().resolve() for path in input_paths]
    if not inputs:
        raise ValueError("At least one input path is required.")
    for path in inputs:
        if not path.is_file():
            raise FileNotFoundError(f"Input mjai JSONL file not found: {path}")

    output = Path(output_path).expanduser().resolve()
    manifest = (
        Path(manifest_path).expanduser().resolve()
        if manifest_path is not None
        else output.with_suffix(output.suffix + ".manifest.json")
    )
    if not overwrite:
        for path in (output, manifest):
            if path.exists():
                raise FileExistsError(
                    f"Refusing to overwrite existing output: {path}"
                )
    output.parent.mkdir(parents=True, exist_ok=True)
    manifest.parent.mkdir(parents=True, exist_ok=True)

    temporary_output = output.with_name(f".{output.name}.tmp")
    temporary_manifest = manifest.with_name(f".{manifest.name}.tmp")
    skipped: Counter[str] = Counter()
    example_count = 0
    input_records = []
    try:
        with temporary_output.open("w", encoding="utf-8", newline="\n") as sink:
            for input_path in inputs:
                input_sha256 = _sha256_file(input_path)
                input_records.append(
                    {
                        "path": str(input_path),
                        "sha256": input_sha256,
                    }
                )
                for example in _examples_from_path(
                    input_path,
                    input_sha256,
                    skipped,
                ):
                    sink.write(
                        json.dumps(
                            example,
                            ensure_ascii=False,
                            sort_keys=True,
                            separators=(",", ":"),
                        )
                    )
                    sink.write("\n")
                    example_count += 1

        output_sha256 = _sha256_file(temporary_output)
        manifest_data = {
            "schema": POLICY_SCHEMA,
            "feature_schema": feature_schema_to_dict(),
            "inputs": input_records,
            "output": {
                "path": str(output),
                "sha256": output_sha256,
                "format": "jsonl",
            },
            "example_count": example_count,
            "skipped": dict(sorted(skipped.items())),
        }
        temporary_manifest.write_text(
            json.dumps(
                manifest_data,
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        temporary_output.replace(output)
        temporary_manifest.replace(manifest)
    except Exception:
        temporary_output.unlink(missing_ok=True)
        temporary_manifest.unlink(missing_ok=True)
        raise

    return DatasetBuildResult(
        output_path=output,
        manifest_path=manifest,
        example_count=example_count,
        skipped=dict(sorted(skipped.items())),
    )


def _examples_from_path(
    path: Path,
    source_sha256: str,
    skipped: Counter[str],
) -> Iterable[dict]:
    table = TableState()
    game_index = 0
    with path.open("r", encoding="utf-8-sig") as source:
        for line_number, line in enumerate(source, start=1):
            if not line.strip():
                continue
            try:
                raw = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"{path}:{line_number}: invalid JSON: {exc.msg}"
                ) from exc
            try:
                event_raw = _event_mapping(raw)
                event = MjaiEvent.from_dict(dict(event_raw))
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"{path}:{line_number}: invalid mjai event: {exc}"
                ) from exc

            if event.type == "start_game":
                game_index += 1
            if event.type == "dahai":
                example, reason = _discard_example(
                    table,
                    event,
                    source_path=path,
                    source_sha256=source_sha256,
                    game_index=game_index,
                    line_number=line_number,
                )
                if example is not None:
                    yield example
                elif reason is not None:
                    skipped[reason] += 1
            table.update(event)


def _discard_example(
    table: TableState,
    event: MjaiEvent,
    *,
    source_path: Path,
    source_sha256: str,
    game_index: int,
    line_number: int,
) -> tuple[dict | None, str | None]:
    if event.actor is None or not 0 <= event.actor < len(table.players):
        return None, "missing_or_invalid_actor"
    if event.pai is None:
        return None, "missing_discard_tile"

    player = table.players[event.actor]
    if not player.hand:
        return None, "unknown_actor_hand"
    effective_count = len(player.hand) + 3 * len(player.melds)
    if effective_count % 3 != 2:
        return None, "not_draw_phase"

    physical_tile = _resolve_physical_tile(player.hand, event.pai)
    if physical_tile is None:
        return None, "action_not_in_known_hand"
    legal_actions = _state_legal_discard_actions(player)
    action = tile_to_action_index(physical_tile)
    if action not in legal_actions:
        return None, "action_not_legal"

    features = table_to_policy_features(table, event.actor)
    encode_feature_planes(features)
    return (
        {
            "schema": POLICY_SCHEMA,
            "example_id": _example_id(
                source_sha256,
                line_number,
                event.actor,
            ),
            "source": {
                "file": source_path.name,
                "sha256": source_sha256,
                "line": line_number,
            },
            "actor": event.actor,
            "game_id": _game_id(source_sha256, game_index),
            "features": features,
            "legal_actions": legal_actions,
            "action": action,
            "action_tile": physical_tile.to_mjai(),
        },
        None,
    )


def _state_legal_discard_actions(player) -> list[int]:
    if player.riichi_accepted:
        if player.drawn_tile is None:
            return []
        physical_draw = _resolve_physical_tile(
            player.hand,
            player.drawn_tile,
        )
        return (
            [tile_to_action_index(physical_draw)]
            if physical_draw is not None
            else []
        )
    return legal_discard_actions(player.hand)


def _resolve_physical_tile(
    hand: Sequence[Tile],
    requested: Tile,
) -> Tile | None:
    exact = next((tile for tile in hand if tile == requested), None)
    if exact is not None:
        return exact
    return next((tile for tile in hand if tile.same_kind(requested)), None)


def _event_mapping(value) -> Mapping:
    if not isinstance(value, Mapping):
        raise ValueError("Each JSONL line must be an mjai object.")
    nested = value.get("event")
    if isinstance(nested, Mapping):
        return nested
    return value


def _example_id(source_sha256: str, line_number: int, actor: int) -> str:
    value = f"{source_sha256}|{line_number}|{actor}".encode()
    return hashlib.sha256(value).hexdigest()[:24]


def _game_id(source_sha256: str, game_index: int) -> str:
    value = f"{source_sha256}|game|{game_index}".encode()
    return hashlib.sha256(value).hexdigest()[:24]


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build discard-policy examples from mjai JSONL logs."
    )
    parser.add_argument("inputs", nargs="+", help="Input mjai JSONL paths.")
    parser.add_argument("--output", required=True, help="Output example JSONL.")
    parser.add_argument("--manifest", help="Optional manifest JSON path.")
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace existing output and manifest.",
    )
    args = parser.parse_args()

    result = build_policy_dataset(
        args.inputs,
        args.output,
        manifest_path=args.manifest,
        overwrite=args.overwrite,
    )
    print(
        json.dumps(
            {
                "output": str(result.output_path),
                "manifest": str(result.manifest_path),
                "example_count": result.example_count,
                "skipped": result.skipped,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
