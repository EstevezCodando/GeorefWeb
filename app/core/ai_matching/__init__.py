"""Infraestrutura leve de matching IA do Sprint 22.

Este pacote define contratos, configuração, registro, runner e diagnóstico para matchers IA
sem importar PyTorch ou qualquer dependência pesada no caminho padrão do backend.
"""

from app.core.ai_matching.config import AIMatchingConfig, parse_ai_matching_config
from app.core.ai_matching.contracts import AIMatcher, AIMatchingInput, AIMatchingOutput
from app.core.ai_matching.efficientloftr_adapter import EfficientLoFTRAIMatcher
from app.core.ai_matching.fake import FakeAIMatcher
from app.core.ai_matching.install_check import check_ai_matchers
from app.core.ai_matching.lightglue_adapter import LightGlueAIMatcher
from app.core.ai_matching.matchanything_adapter import MatchAnythingAIMatcher
from app.core.ai_matching.registry import AIMatcherRegistry, build_default_ai_registry
from app.core.ai_matching.runner import run_ai_matchers

__all__ = [
    "AIMatcher",
    "AIMatcherRegistry",
    "AIMatchingConfig",
    "AIMatchingInput",
    "AIMatchingOutput",
    "EfficientLoFTRAIMatcher",
    "FakeAIMatcher",
    "LightGlueAIMatcher",
    "MatchAnythingAIMatcher",
    "build_default_ai_registry",
    "check_ai_matchers",
    "parse_ai_matching_config",
    "run_ai_matchers",
]
