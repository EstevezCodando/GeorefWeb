from __future__ import annotations

# ruff: noqa: E402
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.ai_matching.config import parse_ai_matching_config
from app.core.ai_matching.efficientloftr_adapter import clear_ai_model_cache as clear_eloftr_cache
from app.core.ai_matching.lightglue_adapter import clear_ai_model_cache as clear_lightglue_cache
from app.core.ai_matching.matchanything_adapter import (
    clear_ai_model_cache as clear_matchanything_cache,
)
from app.core.georeferencing import CandidateGeoreferenceConfig, CandidateGeoreferenceFailure
from app.core.georeferencing.candidate_pipeline import georeference_from_patch_inputs
from app.core.search.index import PatchInput
from app.domain.geometry import Bounds


def main() -> None:
    _assert_cache_clear_hooks_exist()
    _assert_ai_output_cache_reuses_same_pair_across_preprocess_modes()
    _assert_ui_preset_contract()
    _assert_readme_contract()
    print("Sprint 27 AI cache/preset smoke OK")


def _assert_cache_clear_hooks_exist() -> None:
    clear_lightglue_cache()
    clear_eloftr_cache()
    clear_matchanything_cache()


def _assert_ai_output_cache_reuses_same_pair_across_preprocess_modes() -> None:
    source, reference = _images()
    patch = _patch(reference)
    ai_config = parse_ai_matching_config(
        {
            "ai_enabled": True,
            "ai_policy": "diagnostic_only",
            "ai_matchers": ["fake_ai"],
            "ai_min_classical_score_visual": 0.0,
            "ai_max_pairs_per_image": 2,
            "ai_top_failed_attempts": 2,
            "ai_save_diagnostics": False,
        },
        processing_mode="diagnostic",
    )
    with tempfile.TemporaryDirectory() as tmp:
        result = georeference_from_patch_inputs(
            source_image=source,
            patches=(patch,),
            output_dir=Path(tmp),
            config=CandidateGeoreferenceConfig(
                max_candidates=1,
                min_visual_score=0.0,
                max_tiles=1,
                zoom=15,
                preprocess_modes=("gray", "gray_clahe_edges"),
                mosaic_retry_radii=(0,),
                strict_validation=True,
                diagnostic_artifacts=False,
                processing_mode="diagnostic",
                ai_matching=ai_config,
            ),
        )
    if not isinstance(result, CandidateGeoreferenceFailure):
        raise AssertionError("diagnostic_only não deve aceitar resultado final")
    attempts = [attempt.to_json() for attempt in result.attempts]
    ai_attempts = [item for item in attempts if item.get("matcher_name") == "fake_ai"]
    if len(ai_attempts) != 2:
        raise AssertionError(json.dumps(ai_attempts, ensure_ascii=False, indent=2))
    cache_flags = [item.get("ai_output_cache_hit") for item in ai_attempts]
    if cache_flags != [False, True]:
        raise AssertionError(f"Cache IA por par não foi reutilizado: {cache_flags}")


def _assert_ui_preset_contract() -> None:
    index_html = (ROOT / "app/web/static/index.html").read_text(encoding="utf-8")
    app_js = (ROOT / "app/web/static/app.js").read_text(encoding="utf-8")
    for token in (
        "ai-preset",
        "diagnostic_cpu",
        "lightglue_only",
        "cascade_restricted",
        "matchanything_experimental",
    ):
        if token not in index_html or token not in app_js:
            raise AssertionError(f"Preset IA ausente na UI: {token}")
    for token in (
        "AI_PRESET_CONFIGS",
        "applyAiPreset",
        "confirmRiskyAiPolicyChange",
        "lightglue_allow_download: false",
    ):
        if token not in app_js:
            raise AssertionError(f"Contrato JS Sprint 27 ausente: {token}")


def _assert_readme_contract() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for token in (
        "Sprint 27",
        "ai_output_cache_hit",
        "model_cache_hit",
        "scripts/precache_lightglue.py",
        "lightglue_allow_download",
    ):
        if token not in readme:
            raise AssertionError(f"README Sprint 27 incompleto: {token}")


def _images() -> tuple[np.ndarray, np.ndarray]:
    source = np.zeros((128, 128, 3), dtype=np.uint8)
    reference = np.zeros((128, 128, 3), dtype=np.uint8)
    reference[:, :, 1] = 30
    return source, reference


def _patch(reference: np.ndarray) -> PatchInput:
    return PatchInput(
        patch_id="mock-z15-x10-y20",
        image=reference,
        bounds=Bounds(minx=0.0, miny=0.0, maxx=128.0, maxy=128.0, crs="EPSG:3857"),
        source_id="mock-reference",
        zoom=15,
        quality_score=1.0,
    )


if __name__ == "__main__":
    main()
