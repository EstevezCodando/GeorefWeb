from __future__ import annotations

from dataclasses import dataclass, field

from app.core.ai_matching.config import AIMatchingConfig
from app.core.ai_matching.contracts import AIMatcher
from app.core.ai_matching.efficientloftr_adapter import EfficientLoFTRAIMatcher
from app.core.ai_matching.fake import FakeAIMatcher
from app.core.ai_matching.lightglue_adapter import LightGlueAIMatcher
from app.core.ai_matching.matchanything_adapter import MatchAnythingAIMatcher


@dataclass(slots=True)
class AIMatcherRegistry:
    """Registro explícito de matchers IA disponíveis no backend padrão."""

    _matchers: dict[str, AIMatcher] = field(default_factory=dict)

    def register(self, matcher: AIMatcher) -> None:
        self._matchers[matcher.name] = matcher

    def get(self, name: str) -> AIMatcher | None:
        return self._matchers.get(name)

    def available_names(self) -> tuple[str, ...]:
        return tuple(
            name
            for name, matcher in sorted(self._matchers.items())
            if matcher.is_available()
        )

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._matchers))


def build_default_ai_registry(config: AIMatchingConfig | None = None) -> AIMatcherRegistry:
    """Cria registro IA sem importar PyTorch/LightGlue no caminho padrão."""

    resolved = config or AIMatchingConfig()
    registry = AIMatcherRegistry()
    registry.register(FakeAIMatcher(mode=resolved.fake_mode))
    registry.register(LightGlueAIMatcher.from_config(resolved))
    registry.register(EfficientLoFTRAIMatcher.from_config(resolved))
    registry.register(MatchAnythingAIMatcher.from_config(resolved))
    return registry


__all__ = ["AIMatcherRegistry", "build_default_ai_registry"]
