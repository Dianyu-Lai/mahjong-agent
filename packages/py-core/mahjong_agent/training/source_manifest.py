from __future__ import annotations

import argparse
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.training.dataset import _sha256_file


GAME_SOURCE_MANIFEST_SCHEMA = "mahjong_game_source_manifest_v1"
MJAI_JSONL_FORMAT = "mjai_jsonl_v1"
ONE_GAME_PER_FILE = "one_game_per_file"
ALLOWED_RIGHTS = {"owned", "permitted", "redistributable", "synthetic"}


@dataclass(frozen=True, slots=True)
class GameSourceManifestResult:
    manifest_path: Path
    game_count: int
    event_count: int


def build_game_source_manifest(
    input_paths: Sequence[str | Path],
    output_path: str | Path,
    *,
    source: str,
    revision: str,
    selection: str,
    rights: str,
    rights_basis: str,
    intended_use: str,
    overwrite: bool = False,
) -> GameSourceManifestResult:
    inputs = _resolve_input_paths(input_paths)
    output = Path(output_path).expanduser().resolve()
    if output.exists() and not overwrite:
        raise FileExistsError(
            f"Refusing to overwrite source manifest: {output}"
        )
    if rights not in ALLOWED_RIGHTS:
        raise ValueError(
            f"rights must be one of {sorted(ALLOWED_RIGHTS)}."
        )

    provenance = {
        "source": _required_text(source, "source"),
        "revision": _required_text(revision, "revision"),
        "selection": _required_text(selection, "selection"),
    }
    rights_record = {
        "status": rights,
        "basis": _required_text(rights_basis, "rights_basis"),
        "intended_use": _required_text(intended_use, "intended_use"),
    }

    output.parent.mkdir(parents=True, exist_ok=True)
    records = []
    total_events = 0
    for path in inputs:
        try:
            relative_path = path.relative_to(output.parent)
        except ValueError as exc:
            raise ValueError(
                "Every source game must be inside the manifest directory."
            ) from exc
        audit = audit_mjai_game_file(path)
        total_events += audit["event_count"]
        records.append(
            {
                "path": relative_path.as_posix(),
                "sha256": _sha256_file(path),
                "event_count": audit["event_count"],
                "round_count": audit["round_count"],
            }
        )

    manifest = {
        "schema": GAME_SOURCE_MANIFEST_SCHEMA,
        "format": {
            "name": MJAI_JSONL_FORMAT,
            "encoding": "utf-8",
            "game_boundary": ONE_GAME_PER_FILE,
        },
        "provenance": provenance,
        "rights": rights_record,
        "game_count": len(records),
        "event_count": total_events,
        "games": records,
    }
    _atomic_json(output, manifest)
    return GameSourceManifestResult(
        manifest_path=output,
        game_count=len(records),
        event_count=total_events,
    )


def audit_mjai_game_file(path: str | Path) -> dict[str, int | str]:
    source_path = Path(path).expanduser().resolve()
    event_types: Counter[str] = Counter()
    first_type: str | None = None
    last_type: str | None = None
    event_count = 0

    with source_path.open("r", encoding="utf-8-sig") as source:
        for line_number, line in enumerate(source, start=1):
            if not line.strip():
                continue
            try:
                raw = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"{source_path}:{line_number}: invalid JSON: {exc.msg}"
                ) from exc
            event_raw = _event_mapping(raw, source_path, line_number)
            try:
                event = MjaiEvent.from_dict(dict(event_raw))
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"{source_path}:{line_number}: invalid mjai event: {exc}"
                ) from exc
            event_count += 1
            event_types[event.type] += 1
            first_type = first_type or event.type
            last_type = event.type

    if event_count == 0:
        raise ValueError(f"{source_path}: source game is empty.")
    if first_type != "start_game":
        raise ValueError(
            f"{source_path}: first event must be start_game."
        )
    if event_types["start_game"] != 1:
        raise ValueError(
            f"{source_path}: expected exactly one start_game event."
        )
    if event_types["start_kyoku"] < 1:
        raise ValueError(
            f"{source_path}: expected at least one start_kyoku event."
        )
    if event_types["end_game"] != 1 or last_type != "end_game":
        raise ValueError(
            f"{source_path}: expected exactly one final end_game event."
        )
    return {
        "event_count": event_count,
        "round_count": event_types["start_kyoku"],
        "first_event": first_type,
        "last_event": last_type,
    }


def _resolve_input_paths(
    input_paths: Sequence[str | Path],
) -> list[Path]:
    if not input_paths:
        raise ValueError("At least one source path is required.")
    files = []
    for value in input_paths:
        path = Path(value).expanduser().resolve()
        if path.is_file():
            files.append(path)
        elif path.is_dir():
            files.extend(
                sorted(candidate.resolve() for candidate in path.glob("*.jsonl"))
            )
        else:
            raise FileNotFoundError(f"Source path not found: {path}")
    result = sorted(set(files))
    if not result:
        raise FileNotFoundError("Source paths matched no JSONL game files.")
    return result


def _event_mapping(
    value: object,
    path: Path,
    line_number: int,
) -> Mapping:
    if not isinstance(value, Mapping):
        raise ValueError(
            f"{path}:{line_number}: each JSONL line must be an mjai object."
        )
    nested = value.get("event")
    if isinstance(nested, Mapping):
        return nested
    return value


def _required_text(value: object, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string.")
    return value.strip()


def _atomic_json(path: Path, value: dict) -> None:
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Create a rights-audited manifest for complete mjai game files."
        )
    )
    parser.add_argument(
        "inputs",
        nargs="+",
        help="Complete mjai JSONL files or directories containing them.",
    )
    parser.add_argument("--output", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--selection", required=True)
    parser.add_argument(
        "--rights",
        required=True,
        choices=sorted(ALLOWED_RIGHTS),
    )
    parser.add_argument("--rights-basis", required=True)
    parser.add_argument("--intended-use", required=True)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    result = build_game_source_manifest(
        args.inputs,
        args.output,
        source=args.source,
        revision=args.revision,
        selection=args.selection,
        rights=args.rights,
        rights_basis=args.rights_basis,
        intended_use=args.intended_use,
        overwrite=args.overwrite,
    )
    print(
        json.dumps(
            {
                "manifest": str(result.manifest_path),
                "game_count": result.game_count,
                "event_count": result.event_count,
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
