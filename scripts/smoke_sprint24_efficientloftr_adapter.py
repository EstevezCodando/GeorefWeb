from __future__ import annotations

# ruff: noqa: E402
import argparse
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.ai_matching import AIMatchingInput, check_ai_matchers, parse_ai_matching_config
from app.core.ai_matching.runner import run_ai_matchers
from app.core.georeferencing import CandidateGeoreferenceConfig, CandidateGeoreferenceFailure
from app.core.georeferencing.candidate_pipeline import georeference_from_patch_inputs
from app.core.search.index import PatchInput
from app.domain.geometry import Bounds


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Smoke Sprint 24: adapter EfficientLoFTR opcional."
    )
    parser.add_argument("--expect-unavailable", action="store_true")
    parser.add_argument("--run-real-efficientloftr", action="store_true")
    parser.add_argument("--weights-path", type=Path)
    args = parser.parse_args()
    _assert_install_check_contract()
    _assert_efficientloftr_unavailable_contract()
    _assert_pipeline_unavailable_artifacts()
    if args.run_real_efficientloftr:
        _assert_real_efficientloftr_if_available(args.weights_path)
    print("Sprint 24 EfficientLoFTR adapter smoke OK")


def _images() -> tuple[np.ndarray, np.ndarray]:
    source = np.zeros((128, 128, 3), dtype=np.uint8)
    reference = np.zeros((128, 128, 3), dtype=np.uint8)
    ramp = np.linspace(0, 255, 128, dtype=np.uint8)
    source[:, :, 0] = ramp[None, :]
    source[:, :, 1] = ramp[:, None]
    reference[:, :, 0] = source[:, :, 0]
    reference[:, :, 1] = source[:, :, 1]
    reference[:, :, 2] = 70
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


def _payload(config_data: dict[str, object]) -> tuple[AIMatchingInput, object]:
    source, reference = _images()
    config = parse_ai_matching_config(config_data, processing_mode="diagnostic")
    payload = AIMatchingInput(
        source_image=source,
        reference_image=reference,
        patch=_patch(reference),
        image_index=1,
        candidate_rank=1,
        source_asset_uri="asset://sprint24-smoke",
        classical_attempt={"status": "rejected", "reason": "too_few_matches"},
        max_image_side=config.max_image_side,
        max_matches=config.max_matches,
        device="cpu",
    )
    return payload, config


def _assert_install_check_contract() -> None:
    config = parse_ai_matching_config(
        {"ai_matchers": ["efficientloftr"]}, processing_mode="diagnostic"
    )
    report = check_ai_matchers(config).to_json()
    names = [item["name"] for item in report["matchers"] if isinstance(item, dict)]
    if "efficientloftr" not in names or "lightglue" not in names or "fake_ai" not in names:
        raise AssertionError(f"Registro IA incompleto: {json.dumps(report, ensure_ascii=False)}")


def _assert_efficientloftr_unavailable_contract() -> None:
    payload, config = _payload(
        {
            "ai_enabled": True,
            "ai_policy": "diagnostic_only",
            "ai_matchers": ["efficientloftr"],
            "efficientloftr_weights_path": "__missing_efficientloftr_weights__.ckpt",
        }
    )
    output = run_ai_matchers(payload, config)[0]
    if output.matcher_name != "efficientloftr" or output.matcher_family != "ai":
        raise AssertionError("Saída EfficientLoFTR deve preservar identidade IA")
    if output.status != "ai_unavailable":
        raise AssertionError(
            "EfficientLoFTR sem dependência/peso deve retornar "
            f"ai_unavailable: {output.status}"
        )
    if output.production_safe:
        raise AssertionError("Saída indisponível não deve ser marcada como produção segura")
    if "density_grid" not in output.diagnostic_metadata:
        raise AssertionError("EfficientLoFTR deve expor density_grid diagnóstico")


def _assert_pipeline_unavailable_artifacts() -> None:
    source, reference = _images()
    ai_config = parse_ai_matching_config(
        {
            "ai_enabled": True,
            "ai_policy": "diagnostic_only",
            "ai_matchers": ["efficientloftr"],
            "ai_min_classical_score_visual": 0.0,
            "ai_max_pairs_per_image": 1,
            "ai_top_failed_attempts": 1,
            "ai_save_diagnostics": True,
            "efficientloftr_weights_path": "__missing_efficientloftr_weights__.ckpt",
        },
        processing_mode="diagnostic",
    )
    with tempfile.TemporaryDirectory() as tmp:
        result = georeference_from_patch_inputs(
            source_image=source,
            patches=(_patch(reference),),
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
            raise AssertionError(
                "EfficientLoFTR unavailable em diagnostic_only não deve aceitar COG"
            )
        attempts = [attempt.to_json() for attempt in result.attempts]
        efficient_attempts = [
            item for item in attempts if item.get("matcher_name") == "efficientloftr"
        ]
        if len(efficient_attempts) != 1:
            raise AssertionError(
                f"Esperava 1 tentativa EfficientLoFTR, recebido {len(efficient_attempts)}"
            )
        if efficient_attempts[0].get("reason") != "ai_unavailable":
            raise AssertionError("Tentativa EfficientLoFTR deve reportar ai_unavailable")
        artifacts = efficient_attempts[0].get("diagnostic_artifacts")
        if not isinstance(artifacts, dict) or "ai_density_grid_json" not in artifacts:
            raise AssertionError("Artefato density_grid EfficientLoFTR ausente")
        metadata = json.loads((Path(tmp) / str(artifacts["ai_metadata_json"])).read_text())
        if metadata.get("matcher") != "efficientloftr" or metadata.get("sprint") != "24":
            raise AssertionError(f"Metadata EfficientLoFTR incompleto: {metadata}")


def _assert_real_efficientloftr_if_available(weights_path: Path | None) -> None:
    config = parse_ai_matching_config(
        {
            "ai_enabled": True,
            "ai_policy": "diagnostic_only",
            "ai_matchers": ["efficientloftr"],
            "ai_min_classical_score_visual": 0.0,
            "efficientloftr_weights_path": None if weights_path is None else str(weights_path),
        },
        processing_mode="diagnostic",
    )
    report = check_ai_matchers(config).to_json()
    if "efficientloftr" not in report.get("matchers_available", []):
        raise AssertionError(
            "--run-real-efficientloftr exige dependências e --weights-path válido."
        )
    payload, _ = _payload(config.to_json())
    output = run_ai_matchers(payload, config)[0]

    if output.status not in {"succeeded", "failed"}:
        raise AssertionError(
            f"EfficientLoFTR real retornou status inesperado: {output.to_json()}"
        )

    if output.status == "succeeded" and output.raw_match_count <= 0:
        raise AssertionError(
            f"EfficientLoFTR real retornou succeeded sem matches: {output.to_json()}"
        )

    if output.status == "failed" and output.raw_match_count != 0:
        raise AssertionError(
            f"EfficientLoFTR failed deveria reportar raw_match_count=0: {output.to_json()}"
        )


if __name__ == "__main__":
    main()
