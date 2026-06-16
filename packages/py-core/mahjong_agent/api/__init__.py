"""Local FastAPI boundary for mahjong-agent core."""

from mahjong_agent.api.app import create_app
from mahjong_agent.api.session_manager import SessionManager

__all__ = [
    "SessionManager",
    "create_app",
]
