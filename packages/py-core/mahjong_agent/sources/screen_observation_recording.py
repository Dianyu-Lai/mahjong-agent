from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from mahjong_agent.sources.screen_hand_analysis import analyze_recognized_hand
from mahjong_agent.sources.screen_recognizer import ScreenRecognitionConfig
from mahjong_agent.sources.screen_table_observation import (
    observed_table_from_dict,
)


RECORDING_SCHEMA = "passive_observation_recording_v1"


class ObservationRecorder:
    def __init__(
        self,
        path: str | Path,
        *,
        config: ScreenRecognitionConfig,
        observed_context: dict[str, Any] | None,
        analyze_hand: bool,
        fixed_melds: int | None,
        top_discard_options: int,
        overwrite: bool = False,
    ) -> None:
        self.path = Path(path).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists() and not overwrite:
            raise FileExistsError(
                f"Refusing to overwrite observation recording: {self.path}"
            )
        if observed_context is not None:
            observed_table_from_dict(
                observed_context,
                hand=[],
                actor=config.actor,
            )
        self._handle = self.path.open(
            "w" if overwrite else "x",
            encoding="utf-8",
            newline="\n",
        )
        self._sequence = 0
        header = {
            "schema": RECORDING_SCHEMA,
            "kind": "header",
            "recognizer_config": _config_snapshot(config),
            "observed_context": observed_context,
            "observed_context_sha256": (
                _sha256_json(observed_context)
                if observed_context is not None
                else None
            ),
            "analysis": {
                "enabled": analyze_hand,
                "fixed_melds": fixed_melds,
                "top_discard_options": top_discard_options,
                "actor": config.actor,
            },
        }
        header["header_sha256"] = _sha256_json(header)
        self._write(header)

    def record(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self._handle.closed:
            raise ValueError("Observation recording is already closed.")
        record = {
            "schema": RECORDING_SCHEMA,
            "kind": "observation",
            "sequence": self._sequence,
            "payload_sha256": _sha256_json(payload),
            "payload": payload,
        }
        self._write(record)
        self._handle.flush()
        self._sequence += 1
        return record

    def close(self) -> None:
        if not self._handle.closed:
            self._handle.close()

    def __enter__(self) -> ObservationRecorder:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _write(self, value: dict[str, Any]) -> None:
        self._handle.write(_canonical_json(value) + "\n")


def verify_observation_recording(path: str | Path) -> dict[str, Any]:
    recording_path = Path(path).expanduser().resolve()
    lines = [
        line
        for line in recording_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not lines:
        raise ValueError("Observation recording is empty.")
    values = [json.loads(line) for line in lines]
    header = values[0]
    _require_record_kind(header, "header")
    expected_header_sha256 = header.get("header_sha256")
    unsigned_header = {
        key: value
        for key, value in header.items()
        if key != "header_sha256"
    }
    if expected_header_sha256 != _sha256_json(unsigned_header):
        raise ValueError("Observation recording header hash mismatch.")

    analysis = header.get("analysis")
    if not isinstance(analysis, dict):
        raise ValueError("Observation recording header requires analysis options.")
    actor = analysis.get("actor")
    if isinstance(actor, bool) or not isinstance(actor, int):
        raise ValueError("Observation recording actor must be an integer.")
    observed_context = header.get("observed_context")
    context_sha256 = header.get("observed_context_sha256")
    if observed_context is None:
        if context_sha256 is not None:
            raise ValueError("Observation context hash exists without context.")
    else:
        if context_sha256 != _sha256_json(observed_context):
            raise ValueError("Observation context hash mismatch.")
        observed_table_from_dict(observed_context, hand=[], actor=actor)

    gate_passed = 0
    gate_blocked = 0
    analysis_verified = 0
    confidence_counts: dict[str, int] = {}
    for sequence, record in enumerate(values[1:]):
        _require_record_kind(record, "observation")
        if record.get("sequence") != sequence:
            raise ValueError(
                "Observation recording sequence is not contiguous."
            )
        payload = record.get("payload")
        if not isinstance(payload, dict):
            raise ValueError("Observation record payload must be an object.")
        if record.get("payload_sha256") != _sha256_json(payload):
            raise ValueError(
                f"Observation payload hash mismatch at sequence {sequence}."
            )
        recognition = payload.get("recognition", payload)
        if not isinstance(recognition, dict):
            raise ValueError("Observation recognition payload must be an object.")
        hand = recognition.get("hand")
        low_confidence = recognition.get("low_confidence")
        if not isinstance(hand, list) or not all(
            isinstance(tile, str) for tile in hand
        ):
            raise ValueError("Observation hand must be a list of tile strings.")
        if not isinstance(low_confidence, list):
            raise ValueError("Observation low_confidence must be a list.")
        if low_confidence:
            gate_blocked += 1
        else:
            gate_passed += 1

        if analysis.get("enabled"):
            expected = (
                {
                    "status": "blocked",
                    "reason": "low_confidence_recognition",
                    "low_confidence_region_indices": [
                        item.get("region_index")
                        for item in low_confidence
                    ],
                }
                if low_confidence
                else analyze_recognized_hand(
                    hand,
                    fixed_melds=analysis.get("fixed_melds"),
                    top_discard_options=int(
                        analysis.get("top_discard_options", 5)
                    ),
                    observed_context=observed_context,
                    actor=actor,
                )
            )
            if recognition.get("analysis") != expected:
                raise ValueError(
                    f"Observation analysis mismatch at sequence {sequence}."
                )
            analysis_verified += 1
            audit = expected.get("context_audit")
            if isinstance(audit, dict):
                confidence = audit.get("combined_recommendation")
                if isinstance(confidence, str):
                    confidence_counts[confidence] = (
                        confidence_counts.get(confidence, 0) + 1
                    )

    return {
        "schema": RECORDING_SCHEMA,
        "path": str(recording_path),
        "recording_sha256": _sha256_file(recording_path),
        "observation_count": len(values) - 1,
        "recognition_gate": {
            "passed": gate_passed,
            "blocked": gate_blocked,
        },
        "analysis_verified": analysis_verified,
        "context_confidence": dict(sorted(confidence_counts.items())),
        "verified": True,
    }


def _require_record_kind(value: Any, kind: str) -> None:
    if not isinstance(value, dict):
        raise ValueError("Observation recording line must be an object.")
    if value.get("schema") != RECORDING_SCHEMA:
        raise ValueError(
            f"Observation recording schema must be {RECORDING_SCHEMA}."
        )
    if value.get("kind") != kind:
        raise ValueError(f"Expected observation recording {kind}.")


def _config_snapshot(config: ScreenRecognitionConfig) -> dict[str, Any]:
    return {
        "template_dir": str(config.template_dir),
        "hand_regions": [region.to_dict() for region in config.hand_regions],
        "dora_regions": [region.to_dict() for region in config.dora_regions],
        "min_confidence": config.min_confidence,
        "min_margin": config.min_margin,
        "actor": config.actor,
        "bakaze": config.bakaze,
        "kyoku": config.kyoku,
        "honba": config.honba,
        "kyotaku": config.kyotaku,
        "oya": config.oya,
        "scores": list(config.scores),
    }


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
