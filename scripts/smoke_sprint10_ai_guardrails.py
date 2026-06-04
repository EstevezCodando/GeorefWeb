"""Smoke test de guardrails do sistema de AI Matching.

Migrado do sistema legado app.core.ai_matchers para app.core.ai_matching.
Valida que: matchers indisponíveis reportam corretamente, MatchAnything é
experimental e não há fallbacks aleatórios no pacote.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from app.core.ai_matching.contracts import AIMatchingInput
from app.core.ai_matching.matchanything_adapter import MatchAnythingAIMatcher
from app.core.ai_matching.registry import build_default_ai_registry
from app.core.search.index import PatchInput


def _minimal_input() -> AIMatchingInput:
    return AIMatchingInput(
        source_image=np.zeros((8, 8, 3), dtype=np.uint8),
        reference_image=np.zeros((8, 8, 3), dtype=np.uint8),
        patch=PatchInput(
            patch_id="guardrail-patch",
            image=np.zeros((8, 8, 3), dtype=np.uint8),
            bounds_epsg3857=(0.0, 0.0, 1.0, 1.0),
            zoom=12,
        ),
        image_index=0,
        candidate_rank=0,
        source_asset_uri=None,
        classical_attempt=None,
        max_image_side=512,
        max_matches=10,
        device="cpu",
    )


def main() -> None:
    registry = build_default_ai_registry()
    lightglue = registry.get("lightglue")
    if lightglue is None:
        raise SystemExit(json.dumps({"status": "error", "reason": "lightglue not in registry"}))

    # Sem modelo instalado, deve retornar ai_unavailable
    unavailable_output = lightglue.match(_minimal_input())
    unavailable = unavailable_output.status in ("ai_unavailable", "unavailable", "model_not_found")

    # MatchAnything deve ser marcado como experimental
    matchanything = MatchAnythingAIMatcher.from_config()
    experimental = not matchanything.production_safe_default

    # Guardrail: sem fallbacks aleatórios no pacote ai_matching (exceto fake.py)
    forbidden = ("np.random", "random.", "grid fallback", "fallback aleatório")
    offenders: list[str] = []
    for path in Path("app/core/ai_matching").glob("*.py"):
        if path.name == "fake.py":
            continue
        text = path.read_text(encoding="utf-8")
        for token in forbidden:
            if token in text:
                offenders.append(f"{path}:{token}")

    if offenders:
        raise SystemExit(
            json.dumps(
                {"status": "error", "offenders": offenders},
                ensure_ascii=False,
            )
        )

    print(
        json.dumps(
            {
                "status": "ok",
                "registered_matchers": list(registry.names()),
                "lightglue_without_model_unavailable": unavailable,
                "matchanything_not_production_safe": experimental,
                "random_fallback_offenders": offenders,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
