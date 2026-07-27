"""Event sources for feeding mjai events into runtime sessions."""

from mahjong_agent.sources.base import EventSource, SourceInfo
from mahjong_agent.sources.manual import ManualEventSource
from mahjong_agent.sources.replay_source import ReplayEventSource
from mahjong_agent.sources.screen_recognizer import (
    ScreenRecognitionConfig,
    ScreenRecognitionError,
    build_start_kyoku_event,
    recognize_hand_from_image,
    recognized_tiles_to_hand,
)

__all__ = [
    "EventSource",
    "ManualEventSource",
    "ReplayEventSource",
    "ScreenRecognitionConfig",
    "ScreenRecognitionError",
    "SourceInfo",
    "build_start_kyoku_event",
    "recognize_hand_from_image",
    "recognized_tiles_to_hand",
]
