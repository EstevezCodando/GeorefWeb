from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.core.ai_matching._adapter_utils import confidence_stats as _confidence_stats
from app.core.ai_matching.contracts import AIMatchingInput, AIMatchingOutput
from app.domain.matching import MatchCandidate


@dataclass(frozen=True, slots=True)
class FakeAIMatcher:
    """Matcher fake determinístico para contratos, smokes e diagnóstico do Sprint 22.

    Ele não é seguro para produção e nunca deve ser tratado como evidência real de
    georreferenciamento. O campo `production_safe=False` garante esse guardrail no pipeline.
    """

    mode: str = "success"
    name: str = "fake_ai"
    model_name: str = "fake_ai_matcher"
    model_version: str = "sprint22-deterministic-v1"

    def is_available(self) -> bool:
        return self.mode != "unavailable"

    def match(self, payload: AIMatchingInput) -> AIMatchingOutput:
        mode = self.mode.lower()
        if mode == "unavailable":
            return self._empty(
                payload,
                status="ai_unavailable",
                error_message="fake_ai configurado para simular indisponibilidade.",
            )
        if mode == "timeout":
            return self._empty(
                payload,
                status="timeout",
                error_message="fake_ai configurado para simular timeout sem dormir.",
            )
        if mode == "failure":
            candidates = _deterministic_candidates(payload, count=4)
            return AIMatchingOutput(
                matcher_name=self.name,
                matcher_family="ai",
                status="failed",
                candidates=candidates,
                raw_match_count=len(candidates),
                inference_seconds=0.0,
                device=payload.device,
                model_name=self.model_name,
                model_version=self.model_version,
                confidence_stats=_confidence_stats(candidates),
                error_message="fake_ai configurado para simular falha controlada.",
                production_safe=False,
                warnings=("fake_matcher_not_for_production",),
            )
        candidates = _deterministic_candidates(payload, count=min(32, payload.max_matches))
        return AIMatchingOutput(
            matcher_name=self.name,
            matcher_family="ai",
            status="succeeded",
            candidates=candidates,
            raw_match_count=len(candidates),
            inference_seconds=0.0,
            device=payload.device,
            model_name=self.model_name,
            model_version=self.model_version,
            confidence_stats=_confidence_stats(candidates),
            error_message=None,
            production_safe=False,
            warnings=("fake_matcher_not_for_production",),
        )

    def _empty(
        self,
        payload: AIMatchingInput,
        *,
        status: str,
        error_message: str,
    ) -> AIMatchingOutput:
        return AIMatchingOutput(
            matcher_name=self.name,
            matcher_family="ai",
            status=status,
            candidates=(),
            raw_match_count=0,
            inference_seconds=0.0,
            device=payload.device,
            model_name=self.model_name,
            model_version=self.model_version,
            confidence_stats={},
            error_message=error_message,
            production_safe=False,
            warnings=("fake_matcher_not_for_production",),
        )


def _deterministic_candidates(
    payload: AIMatchingInput,
    *,
    count: int,
) -> tuple[MatchCandidate, ...]:
    source_h = max(1, int(payload.source_image.shape[0]))
    source_w = max(1, int(payload.source_image.shape[1]))
    ref_h = max(1, int(payload.reference_image.shape[0]))
    ref_w = max(1, int(payload.reference_image.shape[1]))
    grid_cols = max(4, int(np.ceil(np.sqrt(count))))
    grid_rows = max(4, int(np.ceil(count / grid_cols)))
    candidates: list[MatchCandidate] = []
    for row in range(grid_rows):
        for col in range(grid_cols):
            if len(candidates) >= count:
                break
            src_x = (col + 0.5) * source_w / grid_cols
            src_y = (row + 0.5) * source_h / grid_rows
            ref_x = src_x * ref_w / source_w
            ref_y = src_y * ref_h / source_h
            confidence = 0.95 - 0.2 * (len(candidates) / max(1, count - 1))
            candidates.append(
                MatchCandidate(
                    image_x=float(src_x),
                    image_y=float(src_y),
                    reference_x=float(ref_x),
                    reference_y=float(ref_y),
                    distance=float(1.0 - confidence),
                    confidence=float(confidence),
                    accepted=False,
                )
            )
    return tuple(candidates)


__all__ = ["FakeAIMatcher"]
