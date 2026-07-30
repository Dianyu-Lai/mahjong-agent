from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import Any

from mahjong_agent.sources.screen_hand_analysis import analyze_recognized_hand
from mahjong_agent.sources.screen_recognizer import (
    ScreenRecognitionConfig,
    low_confidence_tiles,
    recognized_tiles_to_hand,
)


ObservationKey = tuple[tuple[str, ...], tuple[int, ...]]


@dataclass(slots=True)
class ObservationStabilizer:
    required_frames: int = 2
    candidate: ObservationKey | None = None
    candidate_frames: int = 0
    emitted: ObservationKey | None = None

    def __post_init__(self) -> None:
        if self.required_frames < 1:
            raise ValueError("stable frames must be at least 1.")

    def observe(self, observation: ObservationKey) -> bool:
        if observation == self.candidate:
            self.candidate_frames += 1
        else:
            self.candidate = observation
            self.candidate_frames = 1

        gate_failed = bool(observation[1])
        ready = gate_failed or self.candidate_frames >= self.required_frames
        if not ready or observation == self.emitted:
            return False
        self.emitted = observation
        return True

    def mark_emitted(self, observation: ObservationKey) -> None:
        self.emitted = observation


def build_observation_payload(
    *,
    recognized: list[Any],
    config: ScreenRecognitionConfig,
    as_start_kyoku: bool,
    dora_marker: str | None,
    analyze_hand: bool = False,
    fixed_melds: int | None = 0,
    top_discard_options: int = 5,
    frame: int | None = None,
    changed: bool | None = None,
    stability: dict[str, Any] | None = None,
    observed_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    from mahjong_agent.sources.screen_recognizer import build_start_kyoku_event

    hand = recognized_tiles_to_hand(recognized)
    low_confidence = low_confidence_tiles(
        recognized,
        min_confidence=config.min_confidence,
        min_margin=config.min_margin,
    )
    metadata: dict[str, Any] = {
        "hand": hand,
        "low_confidence": [tile.to_dict() for tile in low_confidence],
    }
    if frame is not None:
        metadata["frame"] = frame
    if changed is not None:
        metadata["changed"] = changed
    if stability is not None:
        metadata["stability"] = stability
    if analyze_hand:
        metadata["analysis"] = (
            {
                "status": "blocked",
                "reason": "low_confidence_recognition",
                "low_confidence_region_indices": [
                    tile.region_index for tile in low_confidence
                ],
            }
            if low_confidence
            else analyze_recognized_hand(
                hand,
                fixed_melds=fixed_melds,
                top_discard_options=top_discard_options,
                observed_context=observed_context,
                actor=config.actor,
            )
        )

    if as_start_kyoku:
        payload = {
            "event": build_start_kyoku_event(
                hand,
                config=config,
                dora_marker=dora_marker,
            ),
            "recognition": metadata,
        }
    else:
        payload = {
            **metadata,
            "recognized": [tile.to_dict() for tile in recognized],
        }
    if low_confidence:
        print(
            "warning: "
            f"{len(low_confidence)} tile(s) failed recognition gates "
            f"(min_confidence={config.min_confidence}, "
            f"min_margin={config.min_margin})",
            file=sys.stderr,
        )
    return payload


def observation_key(
    recognized: list[Any],
    *,
    config: ScreenRecognitionConfig,
) -> ObservationKey:
    hand = tuple(recognized_tiles_to_hand(recognized))
    failed_regions = tuple(
        tile.region_index
        for tile in low_confidence_tiles(
            recognized,
            min_confidence=config.min_confidence,
            min_margin=config.min_margin,
        )
    )
    return hand, failed_regions
