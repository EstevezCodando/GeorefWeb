"""Smoke test do sistema de AI Matching (app.core.ai_matching).

Substitui o script legado que usava app.core.ai_matchers.
Valida que o FakeAIMatcher funciona corretamente como matcher de referência
e que o registry padrão lista os matchers conhecidos.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.ai_matching.contracts import AIMatchingInput
from app.core.ai_matching.fake import FakeAIMatcher
from app.core.ai_matching.registry import build_default_ai_registry
from app.core.search.index import PatchInput


def _make_input() -> AIMatchingInput:
    return AIMatchingInput(
        source_image=np.zeros((96, 96, 3), dtype=np.uint8),
        reference_image=np.zeros((96, 96, 3), dtype=np.uint8),
        patch=PatchInput(
            patch_id="smoke-patch",
            image=np.zeros((64, 64, 3), dtype=np.uint8),
            bounds_epsg3857=(0.0, 0.0, 1.0, 1.0),
            zoom=12,
        ),
        image_index=0,
        candidate_rank=0,
        source_asset_uri="upload://smoke.jpg",
        classical_attempt=None,
        max_image_side=512,
        max_matches=30,
        device="cpu",
    )


def main() -> None:
    registry = build_default_ai_registry()
    registered = registry.names()

    matcher = FakeAIMatcher(mode="success")
    output = matcher.match(_make_input())

    if output.status != "succeeded":
        raise SystemExit(
            json.dumps(
                {
                    "status": "error",
                    "matcher_status": output.status,
                    "error_message": output.error_message,
                },
                ensure_ascii=False,
            )
        )

    payload = {
        "status": "ok",
        "registered_matchers": list(registered),
        "fake_ai_status": output.status,
        "match_count": output.raw_match_count,
        "production_safe": output.production_safe,
        "warnings": list(output.warnings),
    }
    print(json.dumps(payload, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
