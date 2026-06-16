"""Event sources for feeding mjai events into runtime sessions."""

from mahjong_agent.sources.base import EventSource, SourceInfo
from mahjong_agent.sources.manual import ManualEventSource
from mahjong_agent.sources.replay_source import ReplayEventSource

__all__ = ["EventSource", "ManualEventSource", "ReplayEventSource", "SourceInfo"]
