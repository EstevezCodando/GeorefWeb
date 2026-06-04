from __future__ import annotations

# ruff: noqa: E402
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
from app.core.ai_matching import (
    AIMatchingInput,
    build_default_ai_registry,
    parse_ai_matching_config,
    run_ai_matchers,
)
from app.core.georeferencing import CandidateGeoreferenceConfig, CandidateGeoreferenceFailure
from app.core.georeferencing.candidate_pipeline import georeference_from_patch_inputs
from app.core.search.index import PatchInput
from app.domain.geometry import Bounds


def main() -> None:
    _assert_config_parser_guardrails()
    _assert_fake_matcher_contract()
    _assert_unknown_matcher_unavailable()
    _assert_pipeline_diagnostic_attempt_and_artifacts()
    _assert_ui_and_readme_contracts()
    print("Sprint 22 AI contract smoke OK")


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


def _assert_config_parser_guardrails() -> None:
    config = parse_ai_matching_config(
        {
            "mode": "fast",
            "ai_enabled": True,
            "ai_policy": "diagnostic_only",
            "ai_matchers": ["fake_ai"],
            "ai_max_image_side": "999999",
            "ai_acceptance_requires_strong_verifier": False,
        },
        processing_mode="fast",
    )
    if config.enabled:
        raise AssertionError("IA deve ser desligada no modo fast")
    if "ai_disabled_in_fast_mode" not in config.warnings:
        raise AssertionError("Aviso de fast+IA ausente")
    if not config.acceptance_requires_strong_verifier:
        raise AssertionError("StrongGeometricVerifier deve permanecer obrigatório")


def _assert_fake_matcher_contract() -> None:
    source, reference = _images()
    config = parse_ai_matching_config(
        {
            "ai_enabled": True,
            "ai_policy": "diagnostic_only",
            "ai_matchers": ["fake_ai"],
            "ai_min_classical_score_visual": 0.0,
        },
        processing_mode="diagnostic",
    )
    payload = AIMatchingInput(
        source_image=source,
        reference_image=reference,
        patch=_patch(reference),
        image_index=1,
        candidate_rank=1,
        source_asset_uri="asset://smoke",
        classical_attempt={"status": "rejected", "reason": "too_few_matches"},
        max_image_side=config.max_image_side,
        max_matches=config.max_matches,
        device="cpu",
    )
    registry = build_default_ai_registry(config)
    outputs = run_ai_matchers(payload, config, registry=registry)
    if len(outputs) != 1:
        raise AssertionError("Runner deve retornar exatamente uma saída fake_ai")
    output = outputs[0]
    if output.matcher_family != "ai" or output.matcher_name != "fake_ai":
        raise AssertionError("Identidade do matcher fake incorreta")
    if output.status != "succeeded" or output.raw_match_count <= 0:
        raise AssertionError("fake_ai deve gerar matches determinísticos no modo success")
    if output.production_safe:
        raise AssertionError("fake_ai nunca deve ser marcado como production_safe")


def _assert_unknown_matcher_unavailable() -> None:
    source, reference = _images()
    config = parse_ai_matching_config(
        {
            "ai_enabled": True,
            "ai_policy": "diagnostic_only",
            "ai_matchers": ["unknown_ai_matcher"],
        },
        processing_mode="diagnostic",
    )
    payload = AIMatchingInput(
        source_image=source,
        reference_image=reference,
        patch=_patch(reference),
        image_index=1,
        candidate_rank=1,
        source_asset_uri=None,
        classical_attempt=None,
        max_image_side=config.max_image_side,
        max_matches=config.max_matches,
        device="cpu",
    )
    output = run_ai_matchers(payload, config)[0]
    if output.status != "ai_unavailable":
        raise AssertionError("Matcher não registrado deve retornar ai_unavailable")


def _assert_pipeline_diagnostic_attempt_and_artifacts() -> None:
    source, reference = _images()
    patch = _patch(reference)
    ai_config = parse_ai_matching_config(
        {
            "ai_enabled": True,
            "ai_policy": "diagnostic_only",
            "ai_matchers": ["fake_ai"],
            "ai_min_classical_score_visual": 0.0,
            "ai_max_pairs_per_image": 1,
            "ai_top_failed_attempts": 1,
            "ai_save_diagnostics": True,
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
                preprocess_modes=("gray",),
                mosaic_retry_radii=(0,),
                strict_validation=True,
                diagnostic_artifacts=True,
                processing_mode="diagnostic",
                ai_matching=ai_config,
            ),
        )
        if not isinstance(result, CandidateGeoreferenceFailure):
            raise AssertionError("diagnostic_only com fake_ai não deve produzir COG aceito")
        attempts = [attempt.to_json() for attempt in result.attempts]
        ai_attempts = [item for item in attempts if item.get("matcher_family") == "ai"]
        if len(ai_attempts) != 1:
            raise AssertionError(f"Esperava 1 tentativa IA, recebido {len(ai_attempts)}")
        if ai_attempts[0].get("reason") != "ai_diagnostic_only":
            raise AssertionError("Tentativa IA em diagnostic_only deve ser apenas diagnóstica")
        diagnostics = ai_attempts[0].get("diagnostic_artifacts")
        if not isinstance(diagnostics, dict):
            raise AssertionError("diagnostic_artifacts ausente na tentativa IA")
        required = {
            "ai_matches_json",
            "ai_matches_geojson",
            "ai_visual_jpg",
            "ai_metadata_json",
        }
        if not required.issubset(diagnostics):
            raise AssertionError(f"Artefatos IA incompletos: {diagnostics}")
        metadata_path = Path(tmp) / str(diagnostics["ai_metadata_json"])
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if metadata["matcher_output"]["matcher_name"] != "fake_ai":
            raise AssertionError("metadata IA não registrou fake_ai")


def _assert_ui_and_readme_contracts() -> None:
    index_html = (ROOT / "app/web/static/index.html").read_text(encoding="utf-8")
    app_js = (ROOT / "app/web/static/app.js").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for token in ("ai-enabled", "ai-policy", "ai-matcher-lightglue"):
        if token not in index_html:
            raise AssertionError(f"Controle UI IA ausente: {token}")
    if "ai-matcher-fake" in index_html or "ai-matcher-fake" in app_js:
        raise AssertionError("fake_ai não deve aparecer como controle da UI operacional")
    for token in ("aiConfigPayload", "ai_enabled", "ai_matchers"):
        if token not in app_js:
            raise AssertionError(f"Payload UI IA ausente: {token}")
    for token in ("Sprint 22", "fake_ai", "attempt_XXX_ai_fake_matches.json"):
        if token not in readme:
            raise AssertionError(f"README Sprint 22 incompleto: {token}")


if __name__ == "__main__":
    main()
