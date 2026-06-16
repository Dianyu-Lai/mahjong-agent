"""External decision engine boundaries."""

from mahjong_agent.engines.base import (
    DecisionCandidate,
    DecisionEngine,
    EngineDecision,
    decision_candidate_to_dict,
    engine_decision_to_dict,
)
from mahjong_agent.engines.mock_engine import MockDecisionEngine
from mahjong_agent.engines.mortal_client import MortalClient, MortalClientError
from mahjong_agent.engines.mortal_protocol import (
    MortalAction,
    MortalProtocolError,
    MortalRequest,
    MortalResponse,
    build_mortal_request,
    parse_engine_decision,
    parse_mortal_response,
)

__all__ = [
    "DecisionCandidate",
    "DecisionEngine",
    "EngineDecision",
    "MockDecisionEngine",
    "MortalClient",
    "MortalClientError",
    "MortalAction",
    "MortalProtocolError",
    "MortalRequest",
    "MortalResponse",
    "build_mortal_request",
    "decision_candidate_to_dict",
    "engine_decision_to_dict",
    "parse_engine_decision",
    "parse_mortal_response",
]
