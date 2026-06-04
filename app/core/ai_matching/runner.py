from __future__ import annotations

from app.core.ai_matching.config import AIMatchingConfig
from app.core.ai_matching.contracts import AIMatchingInput, AIMatchingOutput
from app.core.ai_matching.registry import AIMatcherRegistry, build_default_ai_registry


def run_ai_matchers(
    payload: AIMatchingInput,
    config: AIMatchingConfig,
    *,
    registry: AIMatcherRegistry | None = None,
) -> tuple[AIMatchingOutput, ...]:
    """Executa matchers IA configurados e transforma indisponibilidade em saída auditável."""

    if not config.enabled or config.policy == "off":
        return ()
    resolved_registry = registry or build_default_ai_registry(config)
    outputs: list[AIMatchingOutput] = []
    for matcher_name in config.matchers:
        matcher = resolved_registry.get(_normalize_matcher_name(matcher_name))
        if matcher is None:
            outputs.append(_unavailable_output(payload, matcher_name, "matcher_not_registered"))
            continue
        try:
            outputs.append(matcher.match(payload))
        except Exception as exc:  # pragma: no cover - matcher IA não pode derrubar o job
            outputs.append(
                _unavailable_output(payload, matcher.name, f"{type(exc).__name__}: {exc}")
            )
    return tuple(outputs)


def _normalize_matcher_name(value: str) -> str:
    normalized = value.strip().lower()
    if normalized == "fake_ai_matcher":
        return "fake_ai"
    return normalized


def _unavailable_output(
    payload: AIMatchingInput,
    matcher_name: str,
    reason: str,
) -> AIMatchingOutput:
    return AIMatchingOutput(
        matcher_name=matcher_name,
        matcher_family="ai",
        status="ai_unavailable",
        candidates=(),
        raw_match_count=0,
        inference_seconds=0.0,
        device=payload.device,
        model_name=matcher_name,
        model_version=None,
        confidence_stats={},
        error_message=reason,
        production_safe=False,
        warnings=("ai_unavailable",),
    )


__all__ = ["run_ai_matchers"]
