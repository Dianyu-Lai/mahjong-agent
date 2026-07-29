from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.rules.discards import analyze_discards


SELFPLAY_MANIFEST_SCHEMA = "mahjong_selfplay_corpus_v1"
RIICHIENV_LICENSE = "Apache-2.0"


def generate_riichienv_selfplay(
    output_dir: str | Path,
    *,
    games: int,
    seed: int,
    game_mode: str = "4p-red-half",
    overwrite: bool = False,
) -> dict:
    if games <= 0:
        raise ValueError("games must be positive.")
    output = Path(output_dir).expanduser().resolve()
    manifest_path = output / "selfplay.manifest.json"
    if manifest_path.exists() and not overwrite:
        raise FileExistsError(
            f"Refusing to overwrite self-play corpus: {manifest_path}"
        )
    output.mkdir(parents=True, exist_ok=True)
    if overwrite and manifest_path.exists():
        _remove_previous_game_files(manifest_path, output)

    try:
        from riichienv import RiichiEnv
    except ImportError:
        raise RuntimeError(
            "RiichiEnv is optional. Install riichienv in the generation "
            "environment before running self-play."
        )
    try:
        riichienv_version = importlib.metadata.version("riichienv")
    except importlib.metadata.PackageNotFoundError:
        riichienv_version = "unknown"

    records = []
    totals: Counter[str] = Counter()
    for game_index in range(games):
        game_seed = seed + game_index
        env = RiichiEnv(
            game_mode=game_mode,
            skip_mjai_logging=False,
            seed=game_seed,
        )
        observations = env.reset(seed=game_seed)
        steps = 0
        while not env.done():
            actions = {
                player_id: _select_shape_action(observation)
                for player_id, observation in observations.items()
            }
            observations = env.step(actions)
            steps += 1
            if steps > 20_000:
                raise RuntimeError(
                    f"Self-play game {game_index} exceeded the step limit."
                )

        events = [_normalize_mjai_value(event) for event in env.mjai_log]
        if not events or events[0].get("type") != "start_game":
            raise RuntimeError("RiichiEnv did not emit a complete mjai game.")
        if events[-1].get("type") != "end_game":
            raise RuntimeError("RiichiEnv self-play ended without end_game.")
        path = output / f"game-{game_index:06d}.mjai.jsonl"
        if path.exists() and not overwrite:
            raise FileExistsError(f"Refusing to overwrite game log: {path}")
        _atomic_jsonl(path, events)
        event_types = Counter(event.get("type", "unknown") for event in events)
        totals.update(event_types)
        records.append(
            {
                "path": path.name,
                "sha256": _sha256_file(path),
                "seed": game_seed,
                "steps": steps,
                "event_count": len(events),
                "event_types": dict(sorted(event_types.items())),
            }
        )

    manifest = {
        "schema": SELFPLAY_MANIFEST_SCHEMA,
        "generator": {
            "name": "riichienv",
            "version": riichienv_version,
            "license": RIICHIENV_LICENSE,
            "game_mode": game_mode,
            "policy": "closed_shape_v1",
            "seed": seed,
        },
        "rights": {
            "status": "owned",
            "basis": (
                "Locally generated game records from an Apache-2.0 simulator; "
                "no third-party human platform logs are included."
            ),
            "intended_use": "research_training_and_evaluation",
        },
        "game_count": len(records),
        "event_count": sum(record["event_count"] for record in records),
        "event_types": dict(sorted(totals.items())),
        "games": records,
    }
    _atomic_json(manifest_path, manifest)
    return manifest


def _select_shape_action(observation):
    actions = list(observation.legal_actions())
    if not actions:
        raise RuntimeError("RiichiEnv observation has no legal action.")

    by_name: dict[str, list[Any]] = {}
    for action in actions:
        by_name.setdefault(_action_name(action), []).append(action)

    for win_name in ("TSUMO", "RON"):
        if by_name.get(win_name):
            return by_name[win_name][0]
    if by_name.get("RIICHI"):
        return by_name["RIICHI"][0]
    if by_name.get("DISCARD"):
        return _best_shape_discard(observation, by_name["DISCARD"])
    if by_name.get("PASS"):
        return by_name["PASS"][0]
    return actions[0]


def _best_shape_discard(observation, actions: list[Any]):
    hand = [
        Tile.from_mjai(_normalize_red_tile_text(tile_text))
        for tile_text in _tid_to_mjai_list(observation.hand)
    ]
    fixed_melds = _own_fixed_melds(observation)
    options = analyze_discards(hand, fixed_melds=fixed_melds)
    if not options:
        return actions[0]
    rank = {
        (option.tile.kind_index(), option.tile.red): index
        for index, option in enumerate(options)
    }
    return min(
        actions,
        key=lambda action: rank.get(
            _action_tile_key(action),
            len(rank),
        ),
    )


def _own_fixed_melds(observation: Any) -> int:
    player_id = observation.player_id
    melds_by_player = observation.melds
    if (
        isinstance(player_id, bool)
        or not isinstance(player_id, int)
        or player_id not in range(4)
        or not isinstance(melds_by_player, list)
        or len(melds_by_player) != 4
        or not isinstance(melds_by_player[player_id], list)
    ):
        raise RuntimeError("RiichiEnv observation has invalid meld data.")
    return len(melds_by_player[player_id])


def _action_name(action: Any) -> str:
    value = str(action.action_type)
    return value.rsplit(".", 1)[-1].upper()


def _action_tile_key(action: Any) -> tuple[int, bool]:
    raw = json.loads(action.to_mjai())
    tile = Tile.from_mjai(_normalize_red_tile_text(raw["pai"]))
    return tile.kind_index(), tile.red


def _tid_to_mjai_list(tile_ids: Iterable[int]) -> list[str]:
    try:
        from riichienv.convert import tid_to_mjai_list
    except ImportError as exc:
        raise RuntimeError("RiichiEnv conversion helpers are unavailable.") from exc
    return list(tid_to_mjai_list(list(tile_ids)))


def _normalize_mjai_value(value: Any) -> Any:
    if isinstance(value, str):
        return _normalize_red_tile_text(value)
    if isinstance(value, list):
        return [_normalize_mjai_value(item) for item in value]
    if isinstance(value, dict):
        return {
            key: _normalize_mjai_value(item)
            for key, item in value.items()
        }
    return value


def _normalize_red_tile_text(value: str) -> str:
    if (
        len(value) == 3
        and value[0] == "5"
        and value[1] in {"m", "p", "s"}
        and value[2] == "r"
    ):
        return f"0{value[1]}"
    return value


def _remove_previous_game_files(manifest_path: Path, output: Path) -> None:
    previous = json.loads(manifest_path.read_text(encoding="utf-8"))
    for record in previous.get("games", []):
        name = record.get("path")
        if not isinstance(name, str):
            continue
        target = (output / name).resolve()
        if target.parent != output:
            raise ValueError("Self-play manifest contains an unsafe game path.")
        target.unlink(missing_ok=True)


def _atomic_jsonl(path: Path, values: Iterable[dict]) -> None:
    temporary = path.with_name(f".{path.name}.tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as sink:
        for value in values:
            sink.write(
                json.dumps(
                    value,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                )
                + "\n"
            )
    temporary.replace(path)


def _atomic_json(path: Path, value: dict) -> None:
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
        description="Generate rights-audited RiichiEnv self-play mjai games."
    )
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--games", type=int, default=64)
    parser.add_argument("--seed", type=int, default=20260729)
    parser.add_argument("--game-mode", default="4p-red-half")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    manifest = generate_riichienv_selfplay(
        args.output_dir,
        games=args.games,
        seed=args.seed,
        game_mode=args.game_mode,
        overwrite=args.overwrite,
    )
    print(json.dumps(manifest, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
