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
        description="Smoke Sprint 25: adapter MatchAnything experimental."
    )
    parser.add_argument("--expect-unavailable", action="store_true")
    parser.add_argument("--run-real-matchanything", action="store_true")
    parser.add_argument(
        "--weights-path",
        type=Path,
        default=Path("models/matchanything_eloftr/model.safetensors"),
    )
    args = parser.parse_args()
    _assert_install_check_contract()
    _assert_matchanything_unavailable_contract()
    _assert_pipeline_unavailable_artifacts_and_comparison()
    if args.run_real_matchanything:
        _assert_real_matchanything_if_available(args.weights_path)
    print("Sprint 25 MatchAnything adapter smoke OK")


def _images() -> tuple[np.ndarray, np.ndarray]:
    source = np.zeros((128, 128, 3), dtype=np.uint8)
    reference = np.zeros((128, 128, 3), dtype=np.uint8)
    ramp = np.linspace(0, 255, 128, dtype=np.uint8)
    source[:, :, 0] = ramp[None, :]
    source[:, :, 1] = ramp[:, None]
    reference[:, :, 0] = source[:, :, 0]
    reference[:, :, 1] = source[:, :, 1]
    reference[:, :, 2] = 90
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
        source_asset_uri="asset://sprint25-smoke",
        classical_attempt={"status": "rejected", "reason": "too_few_matches"},
        max_image_side=config.max_image_side,
        max_matches=config.max_matches,
        device="cpu",
    )
    return payload, config


def _assert_install_check_contract() -> None:
    config = parse_ai_matching_config(
        {"ai_matchers": ["matchanything"]}, processing_mode="diagnostic"
    )
    report = check_ai_matchers(config).to_json()
    names = [item["name"] for item in report["matchers"] if isinstance(item, dict)]
    expected = {"fake_ai", "lightglue", "efficientloftr", "matchanything"}
    if not expected.issubset(set(names)):
        raise AssertionError(f"Registro IA incompleto: {json.dumps(report, ensure_ascii=False)}")


def _assert_matchanything_unavailable_contract() -> None:
    payload, config = _payload(
        {
            "ai_enabled": True,
            "ai_policy": "diagnostic_only",
            "ai_matchers": ["matchanything"],
            "matchanything_weights_path": "__missing_matchanything_weights__.safetensors",
        }
    )
    output = run_ai_matchers(payload, config)[0]
    if output.matcher_name != "matchanything" or output.matcher_family != "ai":
        raise AssertionError("Saída MatchAnything deve preservar identidade IA")
    if output.status != "ai_unavailable":
        raise AssertionError(
            "MatchAnything sem dependência/peso deve retornar "
            f"ai_unavailable: {output.status}"
        )
    if output.production_safe:
        raise AssertionError("Saída indisponível não deve ser marcada como produção segura")
    if output.diagnostic_metadata.get("experimental") is not True:
        raise AssertionError("MatchAnything deve marcar experimental=true")
    if output.diagnostic_metadata.get("auto_accept_allowed") is not False:
        raise AssertionError("MatchAnything deve bloquear auto-accept por padrão")


def _assert_pipeline_unavailable_artifacts_and_comparison() -> None:
    source, reference = _images()
    ai_config = parse_ai_matching_config(
        {
            "ai_enabled": True,
            "ai_policy": "diagnostic_only",
            "ai_matchers": ["matchanything"],
            "ai_min_classical_score_visual": 0.0,
            "ai_max_pairs_per_image": 1,
            "ai_top_failed_attempts": 1,
            "ai_save_diagnostics": True,
            "matchanything_weights_path": "__missing_matchanything_weights__.safetensors",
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
                "MatchAnything unavailable em diagnostic_only não deve aceitar COG"
            )
        attempts = [attempt.to_json() for attempt in result.attempts]
        matchanything_attempts = [
            item for item in attempts if item.get("matcher_name") == "matchanything"
        ]
        if len(matchanything_attempts) != 1:
            raise AssertionError(
                f"Esperava 1 tentativa MatchAnything, recebido {len(matchanything_attempts)}"
            )
        attempt = matchanything_attempts[0]
        if attempt.get("reason") != "ai_unavailable":
            raise AssertionError("Tentativa MatchAnything deve reportar ai_unavailable")
        if attempt.get("ai_experimental") is not True:
            raise AssertionError("Tentativa MatchAnything deve registrar experimental=true")
        artifacts = attempt.get("diagnostic_artifacts")
        if not isinstance(artifacts, dict) or "ai_metadata_json" not in artifacts:
            raise AssertionError("Artefato metadata MatchAnything ausente")
        if "ai_comparison_report_json" not in artifacts:
            raise AssertionError("Relatório comparativo MatchAnything ausente")
        metadata = json.loads((Path(tmp) / str(artifacts["ai_metadata_json"])).read_text())
        if metadata.get("matcher") != "matchanything" or metadata.get("sprint") != "25":
            raise AssertionError(f"Metadata MatchAnything incompleto: {metadata}")
        comparison = json.loads((Path(tmp) / "ai_comparison_report.json").read_text())
        rows = comparison.get("rows")
        if not isinstance(rows, list) or len(rows) < 2:
            raise AssertionError(f"Relatório comparativo incompleto: {comparison}")
        if not any(item.get("matcher") == "MatchAnything" for item in rows):
            raise AssertionError("Relatório comparativo não contém MatchAnything")


def _assert_real_matchanything_if_available(weights_path: Path | None) -> None:
    config = parse_ai_matching_config(
        {
            "ai_enabled": True,
            "ai_policy": "diagnostic_only",
            "ai_matchers": ["matchanything"],
            "ai_min_classical_score_visual": 0.0,
            "matchanything_weights_path": None if weights_path is None else str(weights_path),
        },
        processing_mode="diagnostic",
    )
    report = check_ai_matchers(config).to_json()
    if "matchanything" not in report.get("matchers_available", []):
        raise AssertionError(
            "--run-real-matchanything exige dependências e --weights-path válido."
        )
    payload, _ = _payload(config.to_json())
    output = run_ai_matchers(payload, config)[0]
    if output.status not in {"succeeded", "failed"}:
        raise AssertionError(
            f"MatchAnything real retornou status inesperado: {output.to_json()}"
        )

    if output.status == "succeeded" and output.raw_match_count <= 0:
        raise AssertionError(
            f"MatchAnything real retornou succeeded sem matches: {output.to_json()}"
        )

    if output.status == "failed" and output.raw_match_count != 0:
        raise AssertionError(
            f"MatchAnything failed deveria reportar raw_match_count=0: {output.to_json()}"
        )


if __name__ == "__main__":
    main()
