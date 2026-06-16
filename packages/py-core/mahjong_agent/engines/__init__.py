"""External decision engine boundaries."""

from mahjong_agent.engines.base import (
    DecisionCandidate,
    DecisionEngine,
    EngineDecision,
    decision_candidate_to_dict,
    engine_decision_to_dict,
)
from mahjong_agent.engines.config import (
    EXTERNAL_ENGINE_ENV,
    EngineConfigError,
    EngineKind,
    EngineRuntimeConfig,
    build_decision_engine,
    engine_config_summary,
    external_engines_allowed_from_env,
    normalize_engine_config,
)
from mahjong_agent.engines.decision_guard import (
    DecisionValidationIssue,
    DecisionValidationResult,
    DecisionValidationStatus,
    decision_validation_to_dict,
    engine_error_validation,
    validate_engine_decision,
)
from mahjong_agent.engines.mjai_process import (
    MjaiBotDecisionEngine,
    MjaiBotProcess,
    MjaiProcessLifecycle,
    MjaiProcessConfig,
    MjaiProcessError,
    MjaiProcessResult,
    PersistentMjaiBotProcess,
    mjai_reaction_to_engine_decision,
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
    "DecisionValidationIssue",
    "DecisionValidationResult",
    "DecisionValidationStatus",
    "EngineDecision",
    "EXTERNAL_ENGINE_ENV",
    "EngineConfigError",
    "EngineKind",
    "EngineRuntimeConfig",
    "MjaiBotDecisionEngine",
    "MjaiBotProcess",
    "MjaiProcessConfig",
    "MjaiProcessError",
    "MjaiProcessLifecycle",
    "MjaiProcessResult",
    "MockDecisionEngine",
    "MortalClient",
    "MortalClientError",
    "PersistentMjaiBotProcess",
    "MortalAction",
    "MortalProtocolError",
    "MortalRequest",
    "MortalResponse",
    "build_decision_engine",
    "build_mortal_request",
    "decision_candidate_to_dict",
    "decision_validation_to_dict",
    "engine_config_summary",
    "engine_decision_to_dict",
    "engine_error_validation",
    "external_engines_allowed_from_env",
    "mjai_reaction_to_engine_decision",
    "normalize_engine_config",
    "parse_engine_decision",
    "parse_mortal_response",
    "validate_engine_decision",
]
