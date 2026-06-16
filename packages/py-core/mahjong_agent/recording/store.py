from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class RecordingError(RuntimeError):
    pass


class RecordingStore:
    def __init__(self, root: str | Path = "recordings"):
        self.root = Path(root)

    def recording_dir(self, recording_id: str) -> Path:
        return self.root / recording_id

    def create_recording_dir(self, recording_id: str) -> Path:
        path = self.recording_dir(recording_id)
        try:
            path.mkdir(parents=True, exist_ok=False)
        except OSError as exc:
            raise RecordingError(f"Failed to create recording directory: {exc}") from exc
        return path

    @staticmethod
    def write_json(path: Path, data: dict[str, Any]) -> None:
        try:
            path.write_text(
                json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            raise RecordingError(f"Failed to write {path.name}: {exc}") from exc

    @staticmethod
    def append_jsonl(path: Path, data: dict[str, Any]) -> None:
        try:
            with path.open("a", encoding="utf-8") as handle:
                handle.write(
                    json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                    + "\n"
                )
        except OSError as exc:
            raise RecordingError(f"Failed to append {path.name}: {exc}") from exc

    @staticmethod
    def read_text(path: Path) -> str:
        try:
            return path.read_text(encoding="utf-8")
        except OSError as exc:
            raise RecordingError(f"Failed to read {path.name}: {exc}") from exc

    @staticmethod
    def read_json(path: Path) -> dict[str, Any]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RecordingError(f"Failed to read {path.name}: {exc}") from exc
        if not isinstance(data, dict):
            raise RecordingError(f"{path.name} must contain a JSON object.")
        return data
