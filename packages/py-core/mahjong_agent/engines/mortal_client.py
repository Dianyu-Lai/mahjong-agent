from __future__ import annotations

import json
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from mahjong_agent.engines.base import EngineDecision
from mahjong_agent.engines.mortal_protocol import (
    build_mortal_request,
    parse_engine_decision,
)
from mahjong_agent.state.table_state import TableState


class MortalClientError(RuntimeError):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


class MortalClient:
    def __init__(
        self,
        command: Sequence[str] = (),
        *,
        cwd: str | Path | None = None,
        timeout_seconds: float = 10.0,
    ):
        self.command = tuple(command)
        self.cwd = Path(cwd) if cwd is not None else None
        self.timeout_seconds = timeout_seconds

    def build_input(self, table: TableState, actor: int) -> dict:
        request = build_mortal_request(table, actor)
        payload = request.to_payload()
        observation = payload["observation"]
        # Preserve the original skeleton fields while exposing the explicit M11
        # protocol envelope for future real Mortal integration.
        return {
            **payload,
            "hand": observation["hand"],
            "discards": observation["discards"],
            "dora_indicators": observation["dora_indicators"],
            "round": observation["round"],
        }

    def parse_output(self, payload: dict, actor: int) -> EngineDecision:
        return parse_engine_decision(payload, actor=actor)

    def predict(self, table: TableState, actor: int) -> EngineDecision:
        if not self.command:
            raise NotImplementedError(
                "MortalClient.predict requires an external command. "
                "Real Mortal protocol adaptation will be implemented later."
            )

        # TODO: Adapt this generic JSON stdin/stdout boundary to the real Mortal
        # protocol once the model command and expected wire format are selected.
        try:
            completed = subprocess.run(
                self.command,
                input=json.dumps(self.build_input(table, actor)) + "\n",
                cwd=self.cwd,
                capture_output=True,
                text=True,
                check=False,
                timeout=self.timeout_seconds,
            )
        except FileNotFoundError as exc:
            raise MortalClientError(
                "missing_binary",
                f"Mortal command was not found: {self.command[0]}",
            ) from exc
        except subprocess.TimeoutExpired as exc:
            raise MortalClientError(
                "timeout",
                f"Mortal command timed out after {self.timeout_seconds} seconds.",
            ) from exc
        if completed.returncode != 0:
            raise MortalClientError(
                "subprocess_failed",
                "Mortal subprocess failed with exit code "
                f"{completed.returncode}: {completed.stderr.strip()}",
            )

        output = completed.stdout.strip()
        if not output:
            raise MortalClientError("empty_output", "Mortal subprocess produced no output.")
        try:
            payload: dict[str, Any] = json.loads(output)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Mortal subprocess output was not valid JSON: {exc}") from exc
        if not isinstance(payload, dict):
            raise ValueError("Mortal subprocess output must be a JSON object.")
        return self.parse_output(payload, actor)
