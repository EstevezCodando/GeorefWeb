from __future__ import annotations

import html
import json
import re
from pathlib import Path

import cv2
import numpy as np

from app.core.ai_matching._adapter_utils import rgb as _rgb
from app.core.ai_matching.contracts import AIMatchingInput, AIMatchingOutput, ImageArray
from app.domain.matching import MatchCandidate, MatchSet


def write_ai_attempt_diagnostics(
    *,
    output_dir: Path,
    attempt_index: int,
    payload: AIMatchingInput,
    output: AIMatchingOutput,
    attempt_report: dict[str, object],
    match_set: MatchSet | None,
    max_drawn_matches: int = 80,
) -> dict[str, str]:
    """Grava artefatos diagnósticos IA sem interferir na decisão do pipeline."""

    diagnostics_dir = output_dir / "attempt_diagnostics"
    diagnostics_dir.mkdir(parents=True, exist_ok=True)
    stem = _ai_stem(attempt_index, output.matcher_name)
    artifacts: dict[str, str] = {}

    matches_json = diagnostics_dir / f"{stem}_matches.json"
    matches_json.write_text(
        json.dumps(
            _matches_payload(payload, output, attempt_report, match_set),
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    artifacts["ai_matches_json"] = str(matches_json.relative_to(output_dir))

    matches_geojson = diagnostics_dir / f"{stem}_matches.geojson"
    matches_geojson.write_text(
        json.dumps(
            _matches_geojson(payload, output, match_set),
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    artifacts["ai_matches_geojson"] = str(matches_geojson.relative_to(output_dir))

    visual = diagnostics_dir / f"{stem}_visual.jpg"
    _write_visual(
        visual,
        source_image=payload.source_image,
        reference_image=payload.reference_image,
        candidates=tuple(output.candidates if match_set is None else match_set.candidates),
        title=f"AI {output.matcher_name} status={attempt_report.get('status')}",
        max_drawn_matches=max_drawn_matches,
    )
    artifacts["ai_visual_jpg"] = str(visual.relative_to(output_dir))

    density_grid = output.diagnostic_metadata.get("density_grid")
    if output.matcher_name == "efficientloftr" and isinstance(density_grid, dict):
        density_path = diagnostics_dir / f"{stem}_density_grid.json"
        density_path.write_text(
            json.dumps(density_grid, ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        artifacts["ai_density_grid_json"] = str(density_path.relative_to(output_dir))

    metadata = diagnostics_dir / f"{stem}_metadata.json"
    metadata_payload = _metadata_payload(payload, output, attempt_report)
    metadata.write_text(
        json.dumps(
            metadata_payload,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    artifacts["ai_metadata_json"] = str(metadata.relative_to(output_dir))
    return artifacts



def _metadata_payload(
    payload: AIMatchingInput,
    output: AIMatchingOutput,
    attempt_report: dict[str, object],
) -> dict[str, object]:
    sprint = _sprint_for_matcher(output.matcher_name)
    diagnostic_metadata = dict(output.diagnostic_metadata)
    return {
        "sprint": sprint,
        "mode": "ai_matching_diagnostic",
        "matcher": output.matcher_name,
        "extractor": diagnostic_metadata.get("extractor"),
        "device": output.device,
        "model_name": output.model_name,
        "model_path": diagnostic_metadata.get("model_path"),
        "model_version": output.model_version,
        "inference_seconds": output.inference_seconds,
        "max_keypoints": diagnostic_metadata.get("max_keypoints"),
        "max_matches": diagnostic_metadata.get("max_matches"),
        "raw_match_count": diagnostic_metadata.get("raw_match_count"),
        "filtered_match_count": diagnostic_metadata.get("filtered_match_count"),
        "confidence_threshold": diagnostic_metadata.get("confidence_threshold"),
        "spatial_nms_px": diagnostic_metadata.get("spatial_nms_px"),
        "spatially_clustered_matches": diagnostic_metadata.get("spatially_clustered_matches"),
        "experimental": diagnostic_metadata.get("experimental"),
        "auto_accept_allowed": diagnostic_metadata.get("auto_accept_allowed"),
        "recommended_action": diagnostic_metadata.get("recommended_action"),
        "input_resize": diagnostic_metadata.get("input_resize"),
        "input": payload.metadata(),
        "matcher_output": output.to_json(),
        "attempt_report": attempt_report,
        "diagnostic_metadata": diagnostic_metadata,
        "guardrails": {
            "acceptance_requires_strong_verifier": True,
            "fake_matcher_not_for_production": not output.production_safe
            and output.matcher_name == "fake_ai",
            "lightglue_optional_dependency": output.matcher_name == "lightglue",
            "efficientloftr_requires_local_weights": output.matcher_name == "efficientloftr",
            "semi_dense_matches_are_spatially_filtered": output.matcher_name == "efficientloftr",
            "matchanything_experimental": output.matcher_name == "matchanything",
            "matchanything_manual_review_default": output.matcher_name == "matchanything",
            "no_heavy_dependencies_loaded_by_default": True,
        },
    }


def _sprint_for_matcher(matcher_name: str) -> str:
    if matcher_name == "lightglue":
        return "23"
    if matcher_name == "efficientloftr":
        return "24"
    if matcher_name == "matchanything":
        return "25"
    return "22"


def _ai_stem(attempt_index: int, matcher_name: str) -> str:
    normalized = matcher_name.strip().lower()
    if normalized in {"fake_ai", "fake_ai_matcher"}:
        normalized = "fake"
    normalized = re.sub(r"[^a-z0-9_.-]+", "_", normalized).strip("._-") or "matcher"
    return f"attempt_{attempt_index:03d}_ai_{normalized}"


def _matches_payload(
    payload: AIMatchingInput,
    output: AIMatchingOutput,
    attempt_report: dict[str, object],
    match_set: MatchSet | None,
) -> dict[str, object]:
    candidates = tuple(output.candidates if match_set is None else match_set.candidates)
    return {
        "matcher_family": "ai",
        "matcher_name": output.matcher_name,
        "status": output.status,
        "patch_id": payload.patch.patch_id,
        "candidate_rank": payload.candidate_rank,
        "attempt_report": attempt_report,
        "matches": [
            _candidate_payload(index, candidate, payload)
            for index, candidate in enumerate(candidates, 1)
        ],
    }


def _candidate_payload(
    index: int,
    candidate: MatchCandidate,
    payload: AIMatchingInput,
) -> dict[str, object]:
    world_x, world_y = _reference_pixel_to_world(
        candidate.reference_x,
        candidate.reference_y,
        payload,
    )
    return {
        "match_id": index,
        "accepted": candidate.accepted,
        "image_x": candidate.image_x,
        "image_y": candidate.image_y,
        "reference_x": candidate.reference_x,
        "reference_y": candidate.reference_y,
        "world_x": world_x,
        "world_y": world_y,
        "distance": candidate.distance,
        "confidence": candidate.confidence,
        "rejection_reason": candidate.rejection_reason,
    }


def _matches_geojson(
    payload: AIMatchingInput,
    output: AIMatchingOutput,
    match_set: MatchSet | None,
) -> dict[str, object]:
    candidates = tuple(output.candidates if match_set is None else match_set.candidates)
    features: list[dict[str, object]] = []
    for index, candidate in enumerate(candidates, start=1):
        world_x, world_y = _reference_pixel_to_world(
            candidate.reference_x,
            candidate.reference_y,
            payload,
        )
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [world_x, world_y]},
                "properties": {
                    "match_id": index,
                    "matcher_family": "ai",
                    "matcher": output.matcher_name,
                    "accepted": candidate.accepted,
                    "image_x": candidate.image_x,
                    "image_y": candidate.image_y,
                    "reference_x": candidate.reference_x,
                    "reference_y": candidate.reference_y,
                    "confidence": candidate.confidence,
                    "patch_id": payload.patch.patch_id,
                    "crs": payload.patch.bounds.crs,
                },
            }
        )
    return {"type": "FeatureCollection", "name": "ai_matches", "features": features}


def _reference_pixel_to_world(
    reference_x: float,
    reference_y: float,
    payload: AIMatchingInput,
) -> tuple[float, float]:
    patch = payload.patch
    width = max(1, int(patch.image.shape[1]))
    height = max(1, int(patch.image.shape[0]))
    x = patch.bounds.minx + (reference_x / float(width)) * patch.bounds.width
    y = patch.bounds.maxy - (reference_y / float(height)) * patch.bounds.height
    return float(x), float(y)


def _write_visual(
    path: Path,
    *,
    source_image: ImageArray,
    reference_image: ImageArray,
    candidates: tuple[MatchCandidate, ...],
    title: str,
    max_drawn_matches: int,
) -> None:
    source = _resize(_rgb(source_image), max_side=720)
    reference = _resize(_rgb(reference_image), max_side=720)
    height = max(source.shape[0], reference.shape[0])
    canvas = np.full((height, source.shape[1] + reference.shape[1], 3), 255, dtype=np.uint8)
    canvas[: source.shape[0], : source.shape[1]] = source
    xoff = source.shape[1]
    canvas[: reference.shape[0], xoff : xoff + reference.shape[1]] = reference
    source_sx = source.shape[1] / max(1, source_image.shape[1])
    source_sy = source.shape[0] / max(1, source_image.shape[0])
    ref_sx = reference.shape[1] / max(1, reference_image.shape[1])
    ref_sy = reference.shape[0] / max(1, reference_image.shape[0])
    for candidate in candidates[:max_drawn_matches]:
        color = (0, 180, 0) if candidate.accepted else (220, 0, 0)
        p1 = (round(candidate.image_x * source_sx), round(candidate.image_y * source_sy))
        p2 = (
            xoff + round(candidate.reference_x * ref_sx),
            round(candidate.reference_y * ref_sy),
        )
        cv2.line(canvas, p1, p2, color, 1, cv2.LINE_AA)
        cv2.circle(canvas, p1, 3, color, -1, cv2.LINE_AA)
        cv2.circle(canvas, p2, 3, color, -1, cv2.LINE_AA)
    cv2.putText(
        canvas,
        title[:160],
        (10, 24),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (255, 255, 255),
        3,
        cv2.LINE_AA,
    )
    cv2.putText(
        canvas,
        title[:160],
        (10, 24),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (0, 0, 0),
        1,
        cv2.LINE_AA,
    )
    cv2.imwrite(
        str(path),
        cv2.cvtColor(canvas, cv2.COLOR_RGB2BGR),
        [int(cv2.IMWRITE_JPEG_QUALITY), 88],
    )




def _resize(image: ImageArray, *, max_side: int) -> ImageArray:
    height, width = image.shape[:2]
    scale = min(1.0, max_side / float(max(height, width)))
    if scale >= 1.0:
        return image.copy()
    resized = cv2.resize(
        image,
        (max(1, round(width * scale)), max(1, round(height * scale))),
        interpolation=cv2.INTER_AREA,
    )
    return resized.astype(np.uint8, copy=False)


def write_ai_comparison_report(
    *,
    output_dir: Path,
    attempts: tuple[dict[str, object], ...],
) -> dict[str, str]:
    """Grava relatório comparativo RootSIFT/IA para tentativas com MatchAnything."""

    rows = [_comparison_row(attempt) for attempt in attempts]
    if not any(row.get("matcher") == "MatchAnything" for row in rows):
        return {}
    payload: dict[str, object] = {
        "sprint": "25",
        "mode": "ai_comparison_report",
        "guardrails": {
            "matchanything_experimental": True,
            "matchanything_auto_accept_default": False,
            "strong_verifier_required": True,
        },
        "rows": rows,
    }
    artifacts: dict[str, str] = {}
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "ai_comparison_report.json"
    html_path = output_dir / "ai_comparison_report.html"
    json_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    html_path.write_text(_comparison_html(payload), encoding="utf-8")
    artifacts["ai_comparison_report_json"] = str(json_path.relative_to(output_dir))
    artifacts["ai_comparison_report_html"] = str(html_path.relative_to(output_dir))

    diagnostics_dir = output_dir / "attempt_diagnostics"
    diagnostics_dir.mkdir(parents=True, exist_ok=True)
    diag_json = diagnostics_dir / "ai_comparison_report.json"
    diag_html = diagnostics_dir / "ai_comparison_report.html"
    diag_json.write_text(json_path.read_text(encoding="utf-8"), encoding="utf-8")
    diag_html.write_text(html_path.read_text(encoding="utf-8"), encoding="utf-8")
    artifacts["ai_comparison_report_json_archived"] = str(diag_json.relative_to(output_dir))
    artifacts["ai_comparison_report_html_archived"] = str(diag_html.relative_to(output_dir))
    return artifacts


def _comparison_row(attempt: dict[str, object]) -> dict[str, object]:
    matcher_name = str(attempt.get("matcher_name") or "rootsift")
    label = _comparison_label(matcher_name)
    note = _comparison_note(matcher_name)
    return {
        "matcher": label,
        "matcher_name": matcher_name,
        "matcher_family": attempt.get("matcher_family") or "classical",
        "raw_matches": attempt.get("raw_matches") or 0,
        "inliers": attempt.get("inliers") or 0,
        "inlier_ratio": attempt.get("inlier_ratio") or 0.0,
        "rmse_px": attempt.get("rmse_px"),
        "p95_px": attempt.get("p95_px"),
        "verifier": attempt.get("verifier_status"),
        "status": attempt.get("status"),
        "reason": attempt.get("reason"),
        "seconds": attempt.get("inference_seconds"),
        "experimental": matcher_name == "matchanything",
        "auto_accept_allowed": attempt.get("ai_auto_accept_allowed"),
        "recommended_action": attempt.get("ai_recommended_action"),
        "note": note,
    }


def _comparison_label(matcher_name: str) -> str:
    if matcher_name == "lightglue":
        return "LightGlue"
    if matcher_name == "efficientloftr":
        return "EfficientLoFTR"
    if matcher_name == "matchanything":
        return "MatchAnything"
    if matcher_name == "fake_ai":
        return "fake_ai"
    return "RootSIFT"


def _comparison_note(matcher_name: str) -> str:
    if matcher_name == "lightglue":
        return "IA keypoint"
    if matcher_name == "efficientloftr":
        return "semi-denso"
    if matcher_name == "matchanything":
        return "experimental; revisão manual por padrão"
    if matcher_name == "fake_ai":
        return "smoke/contrato"
    return "baseline"


def _comparison_html(payload: dict[str, object]) -> str:
    raw_rows = payload.get("rows")
    rows = raw_rows if isinstance(raw_rows, list) else []
    body = "".join(_comparison_html_row(row) for row in rows if isinstance(row, dict))
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<title>AI comparison report</title>"
        "<style>body{font-family:sans-serif;margin:24px;}table{border-collapse:collapse;}"
        "td,th{border:1px solid #ccc;padding:6px 8px;}th{background:#eee;}</style>"
        "</head><body><h1>AI comparison report</h1>"
        "<p>MatchAnything é experimental e não aceita automaticamente por padrão. "
        "Todo aceite continua exigindo StrongGeometricVerifier.</p>"
        "<table><thead><tr><th>Matcher</th><th>raw matches</th><th>inliers</th>"
        "<th>ratio</th><th>rmse</th><th>p95</th><th>verifier</th>"
        "<th>status</th><th>tempo</th><th>observação</th></tr></thead>"
        f"<tbody>{body}</tbody></table></body></html>"
    )


def _comparison_html_row(row: dict[str, object]) -> str:
    cells = [
        row.get("matcher"),
        row.get("raw_matches"),
        row.get("inliers"),
        row.get("inlier_ratio"),
        row.get("rmse_px"),
        row.get("p95_px"),
        row.get("verifier"),
        row.get("status"),
        row.get("seconds"),
        row.get("note"),
    ]
    tds = "".join(f"<td>{html.escape(str(value))}</td>" for value in cells)
    return f"<tr>{tds}</tr>"


__all__ = ["write_ai_attempt_diagnostics", "write_ai_comparison_report"]
