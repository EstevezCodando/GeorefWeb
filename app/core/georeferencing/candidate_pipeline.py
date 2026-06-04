from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from time import perf_counter
from typing import Any, cast

import cv2
import numpy as np
from numpy.typing import NDArray

from app.core.ai_matching.config import AIMatchingConfig
from app.core.ai_matching.contracts import AIMatchingInput, AIMatchingOutput
from app.core.ai_matching.diagnostics import (
    write_ai_attempt_diagnostics,
    write_ai_comparison_report,
)
from app.core.ai_matching.runner import run_ai_matchers
from app.core.cv.feature_cache import FeatureCache, image_cache_key
from app.core.cv.features import RootSIFTDetector
from app.core.cv.matching import FLANNMatcher
from app.core.cv.preprocessing import PreprocessMode
from app.core.cv.strong_verifier import (
    StrongGeometricVerifier,
    StrongVerificationConfig,
    StrongVerificationMetrics,
    StrongVerificationResult,
)
from app.core.cv.types import DescriptorMatch
from app.core.raster.cog import export_cog, validate_cog
from app.core.raster.warp import warp_perspective
from app.core.search.index import PatchInput, compute_global_descriptor
from app.core.search.mbtiles_index import build_mbtiles_patch_inputs
from app.core.search.tile_index import TileReferenceIndexConfig, build_tile_patch_inputs
from app.core.tiling.math import tile_bounds_epsg3857
from app.core.tiling.types import TileCoord, TileSourceKind
from app.domain.geometry import Bounds
from app.domain.matching import MatchCandidate, MatchSet

ImageArray = NDArray[np.uint8]
Float64Array = NDArray[np.float64]
Float32Array = NDArray[np.float32]
ProgressCallback = Callable[[dict[str, object]], None]


@dataclass(frozen=True, slots=True)
class CandidateGeoreferenceConfig:
    max_candidates: int = 5
    min_visual_score: float = 0.0
    max_tiles: int = 64
    zoom: int = 12
    matcher_name: str = "rootsift"
    strict_validation: bool = True
    mosaic_radius: int = 1
    mosaic_retry_radii: tuple[int, ...] = (0, 1, 2)
    preprocess_modes: tuple[PreprocessMode, ...] = ("gray", "gray_clahe_edges")
    zoom_window: int = 0
    max_match_dimension: int = 1400
    flann_checks: int = 48
    preserve_source_resolution: bool = True
    max_output_dimension: int = 8192
    output_padding_px: int = 4
    crop_output_to_valid_data: bool = True
    debug_reference_contexts: bool = True
    preferred_patch_ids: tuple[str, ...] = ()
    max_runtime_seconds: float | None = None
    diagnostic_artifacts: bool = True
    diagnostic_max_drawn_matches: int = 80
    processing_mode: str = "balanced"
    max_attempts_per_image: int | None = 40
    max_classical_attempts_per_image: int | None = 32
    adaptive_attempt_budget: bool = True
    adaptive_min_raw_matches: int = 15
    adaptive_min_inliers: int = 5
    adaptive_min_inlier_ratio: float = 0.35
    adaptive_max_rmse_px: float = 4.0
    adaptive_high_visual_score: float = 0.88
    ai_matching: AIMatchingConfig = field(default_factory=AIMatchingConfig)


@dataclass(frozen=True, slots=True)
class CandidateAttemptReport:
    patch_id: str
    rank: int
    score_visual: float
    status: str
    reason: str | None = None
    raw_matches: int = 0
    inliers: int = 0
    inlier_ratio: float = 0.0
    rmse_px: float | None = None
    p95_px: float | None = None
    verifier_status: str | None = None
    verifier_reasons: tuple[str, ...] = field(default_factory=tuple)
    zoom: int | None = None
    candidate_kind: str = "tile"
    processing_note: str | None = None
    preprocess_mode: str | None = None
    reference_context: str | None = None
    feature_cache_hit: bool = False
    source_feature_count: int = 0
    reference_feature_count: int = 0
    diagnostic_artifacts: dict[str, str] = field(default_factory=dict)
    matcher_family: str = "classical"
    matcher_name: str = "rootsift"
    model_name: str | None = None
    model_version: str | None = None
    device: str | None = None
    inference_seconds: float | None = None
    confidence_stats: dict[str, float] = field(default_factory=dict)
    ai_status: str | None = None
    ai_error_message: str | None = None
    ai_production_safe: bool | None = None
    ai_experimental: bool | None = None
    ai_auto_accept_allowed: bool | None = None
    ai_recommended_action: str | None = None
    ai_model_cache_hit: bool | None = None
    ai_output_cache_hit: bool | None = None

    def to_json(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "patch_id": self.patch_id,
            "rank": self.rank,
            "score_visual": self.score_visual,
            "status": self.status,
            "reason": self.reason,
            "raw_matches": self.raw_matches,
            "inliers": self.inliers,
            "inlier_ratio": self.inlier_ratio,
            "rmse_px": self.rmse_px,
            "p95_px": self.p95_px,
            "verifier_status": self.verifier_status,
            "verifier_reasons": list(self.verifier_reasons),
            "zoom": self.zoom,
            "candidate_kind": self.candidate_kind,
            "processing_note": self.processing_note,
            "preprocess_mode": self.preprocess_mode,
            "reference_context": self.reference_context,
            "feature_cache_hit": self.feature_cache_hit,
            "source_feature_count": self.source_feature_count,
            "reference_feature_count": self.reference_feature_count,
            "diagnostic_artifacts": dict(self.diagnostic_artifacts),
        }
        if self.matcher_family != "classical" or self.matcher_name != "rootsift":
            payload.update(
                {
                    "matcher_family": self.matcher_family,
                    "matcher_name": self.matcher_name,
                    "model_name": self.model_name,
                    "model_version": self.model_version,
                    "device": self.device,
                    "inference_seconds": self.inference_seconds,
                    "confidence_stats": dict(self.confidence_stats),
                    "ai_status": self.ai_status,
                    "ai_error_message": self.ai_error_message,
                    "ai_production_safe": self.ai_production_safe,
                    "ai_experimental": self.ai_experimental,
                    "ai_auto_accept_allowed": self.ai_auto_accept_allowed,
                    "ai_recommended_action": self.ai_recommended_action,
                    "ai_model_cache_hit": self.ai_model_cache_hit,
                    "ai_output_cache_hit": self.ai_output_cache_hit,
                }
            )
        return payload


@dataclass(frozen=True, slots=True)
class CandidateGeoreferenceSuccess:
    patch: PatchInput
    rank: int
    score_visual: float
    homography: Float32Array
    warped_image: ImageArray
    match_set: MatchSet
    cog_validation: dict[str, Any]
    attempts: tuple[CandidateAttemptReport, ...]


@dataclass(frozen=True, slots=True)
class CandidateGeoreferenceFailure:
    attempts: tuple[CandidateAttemptReport, ...]
    reason: str


CandidateGeoreferenceResult = CandidateGeoreferenceSuccess | CandidateGeoreferenceFailure


@dataclass(frozen=True, slots=True)
class RealReferenceJobInput:
    source_id: str
    kind: TileSourceKind
    url_template: str
    bounds: Bounds
    accepted_terms: bool
    provider: str | None = None
    zoom: int = 12
    max_tiles: int = 64
    mbtiles_path: Path | None = None
    allow_demo: bool = False


def georeference_from_reference_tiles(
    *,
    source_image: ImageArray,
    reference: RealReferenceJobInput,
    output_dir: Path,
    config: CandidateGeoreferenceConfig | None = None,
    progress_callback: ProgressCallback | None = None,
) -> CandidateGeoreferenceResult:
    resolved = config or CandidateGeoreferenceConfig(
        max_tiles=reference.max_tiles,
        zoom=reference.zoom,
    )
    patches = _load_candidate_patches(reference, resolved)
    return georeference_from_patch_inputs(
        source_image=source_image,
        patches=patches,
        output_dir=output_dir,
        config=resolved,
        progress_callback=progress_callback,
    )


def georeference_from_patch_inputs(
    *,
    source_image: ImageArray,
    patches: tuple[PatchInput, ...],
    output_dir: Path,
    config: CandidateGeoreferenceConfig | None = None,
    progress_callback: ProgressCallback | None = None,
) -> CandidateGeoreferenceResult:
    resolved = config or CandidateGeoreferenceConfig()
    ranked_all = _rank_patches(source_image, patches)
    ranked = _prioritize_ranked_patches(ranked_all, resolved)[: resolved.max_candidates]
    if not ranked:
        return CandidateGeoreferenceFailure(attempts=(), reason="no_candidate_patches")

    attempts: list[CandidateAttemptReport] = []
    detector = RootSIFTDetector()
    matcher = FLANNMatcher(checks=resolved.flann_checks)
    feature_cache = FeatureCache(output_dir / "feature_cache")
    tile_map = _tile_map_from_patches(patches)
    source_identity = f"source-{resolved.max_match_dimension}-{image_cache_key(source_image)}"
    started_at = perf_counter()
    estimated_attempt_total = _estimated_attempt_total(ranked, resolved)
    attempt_index = 0
    classical_attempt_index = 0
    ai_pairs_executed = 0
    ai_output_cache: dict[tuple[str, str, str, str], AIMatchingOutput] = _GLOBAL_AI_OUTPUT_CACHE

    for rank, (score, center_patch) in enumerate(ranked, start=1):
        if _timed_out(started_at, resolved.max_runtime_seconds):
            _emit_progress(
                progress_callback,
                phase="timeout",
                candidate_index=rank,
                candidates_total=len(ranked),
                patch_id=center_patch.patch_id,
                attempt_index=attempt_index,
                estimated_attempts_total=estimated_attempt_total,
                elapsed_seconds=perf_counter() - started_at,
            )
            return CandidateGeoreferenceFailure(
                attempts=tuple(attempts),
                reason="candidate_georeference_timeout",
            )
        if score < resolved.min_visual_score:
            attempt_index += 1
            attempts.append(
                CandidateAttemptReport(
                    patch_id=center_patch.patch_id,
                    rank=rank,
                    score_visual=round(score, 6),
                    status="rejected",
                    reason="low_visual_score",
                    zoom=center_patch.zoom,
                    candidate_kind=_candidate_kind(center_patch),
                )
            )
            _emit_progress(
                progress_callback,
                phase="candidate_rejected",
                candidate_index=rank,
                candidates_total=len(ranked),
                patch_id=center_patch.patch_id,
                score_visual=round(score, 6),
                attempt_index=attempt_index,
                estimated_attempts_total=estimated_attempt_total,
                elapsed_seconds=perf_counter() - started_at,
            )
            continue

        candidate_has_signal = False
        for reference_context, patch in _candidate_contexts(center_patch, tile_map, resolved):
            if (
                resolved.adaptive_attempt_budget
                and reference_context != "tile"
                and not candidate_has_signal
            ):
                break
            for preprocess_mode in _ordered_preprocess_modes(resolved):
                if (
                    resolved.adaptive_attempt_budget
                    and preprocess_mode != "gray"
                    and not candidate_has_signal
                ):
                    break
                if _timed_out(started_at, resolved.max_runtime_seconds):
                    _emit_progress(
                        progress_callback,
                        phase="timeout",
                        candidate_index=rank,
                        candidates_total=len(ranked),
                        patch_id=patch.patch_id,
                        reference_context=reference_context,
                        preprocess_mode=str(preprocess_mode),
                        attempt_index=attempt_index,
                        estimated_attempts_total=estimated_attempt_total,
                        elapsed_seconds=perf_counter() - started_at,
                    )
                    return CandidateGeoreferenceFailure(
                        attempts=tuple(attempts),
                        reason="candidate_georeference_timeout",
                    )
                if _attempt_budget_exhausted(
                    attempt_index=attempt_index,
                    classical_attempt_index=classical_attempt_index,
                    config=resolved,
                ):
                    _emit_progress(
                        progress_callback,
                        phase="attempt_budget_exhausted",
                        candidate_index=rank,
                        candidates_total=len(ranked),
                        patch_id=patch.patch_id,
                        score_visual=round(score, 6),
                        reference_context=reference_context,
                        preprocess_mode=str(preprocess_mode),
                        attempt_index=attempt_index,
                        estimated_attempts_total=estimated_attempt_total,
                        elapsed_seconds=perf_counter() - started_at,
                    )
                    return CandidateGeoreferenceFailure(
                        attempts=tuple(attempts),
                        reason="attempt_budget_exhausted",
                    )
                attempt_index += 1
                classical_attempt_index += 1
                _emit_progress(
                    progress_callback,
                    phase="matching_candidate",
                    candidate_index=rank,
                    candidates_total=len(ranked),
                    patch_id=patch.patch_id,
                    score_visual=round(score, 6),
                    reference_context=reference_context,
                    preprocess_mode=str(preprocess_mode),
                    attempt_index=attempt_index,
                    estimated_attempts_total=estimated_attempt_total,
                    elapsed_seconds=perf_counter() - started_at,
                )
                match_result = _match_and_verify(
                    source_image,
                    patch.image,
                    config=resolved,
                    detector=detector,
                    matcher=matcher,
                    feature_cache=feature_cache,
                    source_identity=source_identity,
                    reference_identity=f"reference-{patch.patch_id}",
                    preprocess_mode=preprocess_mode,
                    reference_context=reference_context,
                )
                report = _with_candidate_context(
                    match_result.report,
                    patch.patch_id,
                    rank,
                    score,
                    patch,
                )
                if resolved.diagnostic_artifacts and match_result.match_set is not None:
                    report = _attach_attempt_diagnostics(
                        report,
                        output_dir=output_dir,
                        attempt_index=attempt_index,
                        source_image=source_image,
                        reference_image=patch.image,
                        patch=patch,
                        match_set=match_result.match_set,
                        max_drawn_matches=resolved.diagnostic_max_drawn_matches,
                    )
                attempts.append(report)
                candidate_has_signal = candidate_has_signal or _attempt_has_escalation_signal(
                    report,
                    score_visual=score,
                    config=resolved,
                )
                _emit_progress(
                    progress_callback,
                    phase="candidate_attempt_finished",
                    candidate_index=rank,
                    candidates_total=len(ranked),
                    patch_id=patch.patch_id,
                    score_visual=round(score, 6),
                    reference_context=reference_context,
                    preprocess_mode=str(preprocess_mode),
                    attempt_index=attempt_index,
                    estimated_attempts_total=estimated_attempt_total,
                    elapsed_seconds=perf_counter() - started_at,
                    attempt_status=report.status,
                    attempt_reason=report.reason,
                    raw_matches=report.raw_matches,
                    inliers=report.inliers,
                )
                ai_retry_results = _run_ai_retry_for_attempt(
                    source_image=source_image,
                    patch=patch,
                    config=resolved,
                    rank=rank,
                    score_visual=score,
                    classical_report=report,
                    output_dir=output_dir,
                    next_attempt_index=attempt_index + 1,
                    ai_pairs_executed=ai_pairs_executed,
                    reference_context=reference_context,
                    source_cache_key=source_identity,
                    ai_output_cache=ai_output_cache,
                )
                if ai_retry_results:
                    ai_pairs_executed += len(ai_retry_results)
                for ai_result in ai_retry_results:
                    if resolved.max_attempts_per_image is not None:
                        if attempt_index >= max(1, resolved.max_attempts_per_image):
                            return CandidateGeoreferenceFailure(
                                attempts=tuple(attempts),
                                reason="attempt_budget_exhausted",
                            )
                    attempt_index += 1
                    attempts.append(ai_result.report)
                    _emit_progress(
                        progress_callback,
                        phase="ai_candidate_attempt_finished",
                        candidate_index=rank,
                        candidates_total=len(ranked),
                        patch_id=patch.patch_id,
                        score_visual=round(score, 6),
                        reference_context=reference_context,
                        attempt_index=attempt_index,
                        estimated_attempts_total=estimated_attempt_total,
                        elapsed_seconds=perf_counter() - started_at,
                        attempt_status=ai_result.report.status,
                        attempt_reason=ai_result.report.reason,
                        raw_matches=ai_result.report.raw_matches,
                        inliers=ai_result.report.inliers,
                        matcher_family="ai",
                        matcher_name=ai_result.report.matcher_name,
                    )
                    if (
                        ai_result.accepted
                        and ai_result.homography is not None
                        and ai_result.match_set is not None
                    ):
                        output_dir.mkdir(parents=True, exist_ok=True)
                        if resolved.debug_reference_contexts:
                            _write_reference_debug_images(
                                output_dir,
                                rank=rank,
                                center_patch=center_patch,
                                accepted_patch=patch,
                                reference_context=f"{reference_context}_ai",
                            )
                        warped_result = _warp_source_to_tight_georeferenced_output(
                            source_image=source_image,
                            homography=ai_result.homography,
                            patch=patch,
                            config=resolved,
                        )
                        cog_path = export_cog(
                            warped_result.image,
                            output_dir / "georeferenced_output.cog.tif",
                            warped_result.bounds,
                        )
                        ai_validation: dict[str, Any] = dict(validate_cog(cog_path))
                        ai_validation["sprint22_ai"] = {
                            "matcher_family": "ai",
                            "matcher_name": ai_result.report.matcher_name,
                            "policy": resolved.ai_matching.policy,
                            "accepted_requires_strong_verifier": True,
                            "verifier_status": ai_result.report.verifier_status,
                            "verifier_reasons": list(ai_result.report.verifier_reasons),
                        }
                        ai_validation["output_warp"] = warped_result.metadata
                        return CandidateGeoreferenceSuccess(
                            patch=patch,
                            rank=rank,
                            score_visual=round(score, 6),
                            homography=ai_result.homography,
                            warped_image=warped_result.image,
                            match_set=ai_result.match_set,
                            cog_validation=ai_validation,
                            attempts=tuple(attempts),
                        )
                if (
                    match_result.accepted
                    and match_result.homography is not None
                    and match_result.match_set is not None
                ):
                    output_dir.mkdir(parents=True, exist_ok=True)
                    if resolved.debug_reference_contexts:
                        _write_reference_debug_images(
                            output_dir,
                            rank=rank,
                            center_patch=center_patch,
                            accepted_patch=patch,
                            reference_context=reference_context,
                        )
                    warped_result = _warp_source_to_tight_georeferenced_output(
                        source_image=source_image,
                        homography=match_result.homography,
                        patch=patch,
                        config=resolved,
                    )
                    cog_path = export_cog(
                        warped_result.image,
                        output_dir / "georeferenced_output.cog.tif",
                        warped_result.bounds,
                    )
                    classical_validation: dict[str, Any] = dict(validate_cog(cog_path))
                    classical_validation["sprint19_matching"] = {
                        "preprocess_mode": preprocess_mode,
                        "reference_context": reference_context,
                        "feature_cache_hits": feature_cache.hits,
                        "feature_cache_misses": feature_cache.misses,
                    }
                    classical_validation["output_warp"] = warped_result.metadata
                    return CandidateGeoreferenceSuccess(
                        patch=patch,
                        rank=rank,
                        score_visual=round(score, 6),
                        homography=match_result.homography,
                        warped_image=warped_result.image,
                        match_set=match_result.match_set,
                        cog_validation=classical_validation,
                        attempts=tuple(attempts),
                    )
    return CandidateGeoreferenceFailure(
        attempts=tuple(attempts),
        reason="no_candidate_passed_strong_verifier",
    )



def _timed_out(started_at: float, max_runtime_seconds: float | None) -> bool:
    return max_runtime_seconds is not None and perf_counter() - started_at >= max_runtime_seconds


def _estimated_attempt_total(
    ranked: list[tuple[float, PatchInput]],
    config: CandidateGeoreferenceConfig,
) -> int:
    raw_total = max(
        1,
        len(ranked)
        * max(1, len(_normalized_mosaic_radii(config)))
        * max(1, len(config.preprocess_modes)),
    )
    limits = [raw_total]
    if config.max_attempts_per_image is not None:
        limits.append(max(1, config.max_attempts_per_image))
    if config.max_classical_attempts_per_image is not None:
        limits.append(max(1, config.max_classical_attempts_per_image))
    return min(limits)


def _ordered_preprocess_modes(config: CandidateGeoreferenceConfig) -> tuple[PreprocessMode, ...]:
    modes = list(config.preprocess_modes)
    if "gray" in modes:
        modes.remove("gray")
        return cast(tuple[PreprocessMode, ...], ("gray", *modes))
    return tuple(modes) or ("gray",)


def _attempt_budget_exhausted(
    *,
    attempt_index: int,
    classical_attempt_index: int,
    config: CandidateGeoreferenceConfig,
) -> bool:
    if config.max_attempts_per_image is not None:
        if attempt_index >= max(1, config.max_attempts_per_image):
            return True
    if config.max_classical_attempts_per_image is not None:
        if classical_attempt_index >= max(1, config.max_classical_attempts_per_image):
            return True
    return False


def _attempt_has_escalation_signal(
    report: CandidateAttemptReport,
    *,
    score_visual: float,
    config: CandidateGeoreferenceConfig,
) -> bool:
    if score_visual >= config.adaptive_high_visual_score:
        return True
    if report.status == "needs_review" or report.verifier_status == "needs_review":
        return True
    if report.raw_matches >= max(1, config.adaptive_min_raw_matches):
        return True
    if report.inliers >= max(1, config.adaptive_min_inliers):
        return True
    if report.inlier_ratio >= max(0.0, config.adaptive_min_inlier_ratio):
        return True
    if report.rmse_px is not None and report.rmse_px <= config.adaptive_max_rmse_px:
        return report.raw_matches >= 8 or report.inliers >= 3
    return False


def _emit_progress(
    callback: ProgressCallback | None,
    **payload: object,
) -> None:
    if callback is None:
        return
    callback(payload)


def _load_candidate_patches(
    reference: RealReferenceJobInput,
    config: CandidateGeoreferenceConfig,
) -> tuple[PatchInput, ...]:
    zooms = _candidate_zooms(reference.zoom, config.zoom_window)

    if reference.mbtiles_path is not None:
        available_zooms = _mbtiles_available_zooms(reference.mbtiles_path)
        if reference.zoom not in available_zooms:
            available = ", ".join(str(zoom) for zoom in available_zooms) or "nenhum"
            msg = (
                f"MBTiles final contém zooms [{available}], mas o job pediu "
                f"candidate_zoom={reference.zoom}."
            )
            raise ValueError(msg)
        mbtiles_patches: list[PatchInput] = []
        for zoom in zooms:
            if zoom not in available_zooms:
                continue
            try:
                mbtiles_patches.extend(
                    build_mbtiles_patch_inputs(
                        reference.mbtiles_path,
                        zoom=zoom,
                        source_id=reference.source_id,
                        max_patches=config.max_tiles,
                        bounds=reference.bounds,
                    )
                )
            except ValueError:
                if zoom == reference.zoom:
                    raise
                continue
        return tuple(mbtiles_patches)

    tile_patches: list[PatchInput] = []
    max_tiles_per_zoom = max(1, config.max_tiles)
    for zoom in zooms:
        try:
            tile_patches.extend(
                build_tile_patch_inputs(
                    TileReferenceIndexConfig(
                        source_id=reference.source_id,
                        kind=reference.kind,
                        url_template=reference.url_template,
                        bounds=reference.bounds,
                        zoom=zoom,
                        accepted_terms=reference.accepted_terms,
                        max_tiles=max_tiles_per_zoom,
                        provider=reference.provider,
                        allow_demo=reference.allow_demo,
                    )
                )
            )
        except ValueError:
            if zoom == reference.zoom:
                raise
            continue
    return tuple(tile_patches)


def _mbtiles_available_zooms(path: Path) -> tuple[int, ...]:
    try:
        with sqlite3.connect(path) as connection:
            rows = connection.execute(
                "SELECT DISTINCT zoom_level FROM tiles ORDER BY zoom_level"
            ).fetchall()
    except sqlite3.Error as exc:
        msg = f"Falha ao ler zooms do MBTiles final: {exc}."
        raise ValueError(msg) from exc
    return tuple(int(row[0]) for row in rows)


def _candidate_zooms(base_zoom: int, zoom_window: int) -> tuple[int, ...]:
    window = max(0, min(2, zoom_window))
    ordered = [base_zoom]
    for offset in range(1, window + 1):
        ordered.append(base_zoom + offset)
        ordered.append(base_zoom - offset)
    return tuple(zoom for zoom in ordered if 0 <= zoom <= 22)


def _augment_with_mosaics(
    patches: tuple[PatchInput, ...],
    *,
    radius: int,
) -> tuple[PatchInput, ...]:
    if radius <= 0:
        return patches
    tile_map: dict[tuple[int, int, int], PatchInput] = {}
    for patch in patches:
        coord = _coord_from_patch_id(patch.patch_id)
        if coord is not None:
            tile_map[(coord.z, coord.x, coord.y)] = patch
    mosaics: list[PatchInput] = []
    for (z, x, y), center in tile_map.items():
        members: dict[tuple[int, int], PatchInput] = {}
        for dx in range(-radius, radius + 1):
            for dy in range(-radius, radius + 1):
                member_patch = tile_map.get((z, x + dx, y + dy))
                if member_patch is not None:
                    members[(dx, dy)] = member_patch
        min_members = 4 if radius == 1 else 2
        if len(members) < min_members:
            continue
        mosaics.append(_mosaic_from_members(center, members, radius=radius))
    return (*patches, *mosaics)


def _tile_map_from_patches(
    patches: tuple[PatchInput, ...],
) -> dict[tuple[int, int, int], PatchInput]:
    tile_map: dict[tuple[int, int, int], PatchInput] = {}
    for patch in patches:
        coord = _coord_from_patch_id(patch.patch_id)
        if coord is not None:
            tile_map[(coord.z, coord.x, coord.y)] = patch
    return tile_map


def _normalized_mosaic_radii(config: CandidateGeoreferenceConfig) -> tuple[int, ...]:
    raw = config.mosaic_retry_radii or (0, config.mosaic_radius)
    radii: list[int] = []
    for radius in raw:
        value = max(0, min(3, int(radius)))
        if value not in radii:
            radii.append(value)
    if 0 not in radii:
        radii.insert(0, 0)
    return tuple(radii)


def _reference_context_radius(reference_context: str) -> int:
    if reference_context == "tile":
        return 0
    match = re.search(r"mosaic_(?P<size>\d+)x(?P=size)", reference_context)
    if match is None:
        return 0
    return max(0, (int(match.group("size")) - 1) // 2)


def _candidate_contexts(
    center: PatchInput,
    tile_map: dict[tuple[int, int, int], PatchInput],
    config: CandidateGeoreferenceConfig,
) -> tuple[tuple[str, PatchInput], ...]:
    coord = _coord_from_patch_id(center.patch_id)
    contexts: list[tuple[str, PatchInput]] = []
    for radius in _normalized_mosaic_radii(config):
        if radius == 0 or coord is None:
            if not contexts:
                contexts.append(("tile", center))
            continue
        members: dict[tuple[int, int], PatchInput] = {}
        for dx in range(-radius, radius + 1):
            for dy in range(-radius, radius + 1):
                member_patch = tile_map.get((coord.z, coord.x + dx, coord.y + dy))
                if member_patch is not None:
                    members[(dx, dy)] = member_patch
        min_members = max(4, (radius * 2 + 1) ** 2 // 2)
        if len(members) >= min_members:
            context = f"mosaic_{radius * 2 + 1}x{radius * 2 + 1}"
            mosaic = _mosaic_from_members(center, members, radius=radius)
            contexts.append((context, mosaic))
    return tuple(contexts)


def _coord_from_patch_id(patch_id: str) -> TileCoord | None:
    match = re.search(r"-z(?P<z>\d+)-x(?P<x>\d+)-y(?P<y>\d+)$", patch_id)
    if match is None:
        return None
    return TileCoord(
        z=int(match.group("z")),
        x=int(match.group("x")),
        y=int(match.group("y")),
    )


def _mosaic_from_members(
    center: PatchInput,
    members: dict[tuple[int, int], PatchInput],
    *,
    radius: int,
) -> PatchInput:
    tile_h = int(center.image.shape[0])
    tile_w = int(center.image.shape[1])
    grid_size = radius * 2 + 1
    fill = np.zeros_like(center.image)
    if members:
        fill_value = np.median(np.stack([item.image for item in members.values()]), axis=0)
        fill = np.asarray(fill_value, dtype=np.uint8)
    image = np.tile(fill, (grid_size, grid_size, 1))
    for (dx, dy), patch in members.items():
        row = dy + radius
        col = dx + radius
        if patch.image.shape[:2] != (tile_h, tile_w):
            resized = cv2.resize(patch.image, (tile_w, tile_h), interpolation=cv2.INTER_AREA)
        else:
            resized = patch.image
        image[row * tile_h : (row + 1) * tile_h, col * tile_w : (col + 1) * tile_w] = resized
    coord = _coord_from_patch_id(center.patch_id)
    if coord is None:
        bounds = center.bounds
        patch_id = f"mosaic-r{radius}-{center.patch_id}"
    else:
        min_coord = TileCoord(z=coord.z, x=max(0, coord.x - radius), y=max(0, coord.y - radius))
        max_coord = TileCoord(z=coord.z, x=coord.x + radius, y=coord.y + radius)
        min_bounds = tile_bounds_epsg3857(min_coord)
        max_bounds = tile_bounds_epsg3857(max_coord)
        bounds = Bounds(
            minx=min_bounds.minx,
            miny=max_bounds.miny,
            maxx=max_bounds.maxx,
            maxy=min_bounds.maxy,
            crs="EPSG:3857",
        )
        patch_id = f"mosaic-r{radius}-z{coord.z}-x{coord.x}-y{coord.y}"
    return PatchInput(
        patch_id=patch_id,
        image=np.asarray(image, dtype=np.uint8),
        bounds=bounds,
        source_id=center.source_id,
        zoom=center.zoom,
        quality_score=center.quality_score,
    )


def _rank_patches(
    source_image: ImageArray,
    patches: tuple[PatchInput, ...],
) -> list[tuple[float, PatchInput]]:
    query = compute_global_descriptor(source_image)
    ranked: list[tuple[float, PatchInput]] = []
    for patch in patches:
        descriptor = compute_global_descriptor(patch.image)
        ranked.append((_cosine_similarity_unclamped(query, descriptor), patch))
    return sorted(ranked, key=lambda item: (-item[0], item[1].patch_id))


def _prioritize_ranked_patches(
    ranked: list[tuple[float, PatchInput]],
    config: CandidateGeoreferenceConfig,
) -> list[tuple[float, PatchInput]]:
    if not config.preferred_patch_ids:
        return ranked
    preferred_order = {patch_id: index for index, patch_id in enumerate(config.preferred_patch_ids)}
    preferred: list[tuple[float, PatchInput]] = []
    remaining: list[tuple[float, PatchInput]] = []
    for item in ranked:
        patch_id = item[1].patch_id
        if patch_id in preferred_order:
            preferred.append(item)
        else:
            remaining.append(item)
    preferred.sort(key=lambda item: preferred_order[item[1].patch_id])
    return [*preferred, *remaining]


@dataclass(frozen=True, slots=True)
class _PreparedImage:
    image: ImageArray
    scale_x: float
    scale_y: float


@dataclass(frozen=True, slots=True)
class _MatchVerificationResult:
    accepted: bool
    report: CandidateAttemptReport
    homography: Float32Array | None = None
    match_set: MatchSet | None = None


@dataclass(frozen=True, slots=True)
class _AIAttemptResult:
    accepted: bool
    report: CandidateAttemptReport
    homography: Float32Array | None = None
    match_set: MatchSet | None = None


@dataclass(frozen=True, slots=True)
class _WarpedOutput:
    image: ImageArray
    bounds: Bounds
    metadata: dict[str, object]


def _run_ai_retry_for_attempt(
    *,
    source_image: ImageArray,
    patch: PatchInput,
    config: CandidateGeoreferenceConfig,
    rank: int,
    score_visual: float,
    classical_report: CandidateAttemptReport,
    output_dir: Path,
    next_attempt_index: int,
    ai_pairs_executed: int,
    reference_context: str,
    source_cache_key: str,
    ai_output_cache: dict[tuple[str, str, str, str], AIMatchingOutput],
) -> tuple[_AIAttemptResult, ...]:
    ai_config = config.ai_matching
    if not _should_run_ai_for_attempt(
        ai_config,
        classical_report=classical_report,
        rank=rank,
        score_visual=score_visual,
        ai_pairs_executed=ai_pairs_executed,
    ):
        return ()
    payload = AIMatchingInput(
        source_image=source_image,
        reference_image=patch.image,
        patch=patch,
        image_index=None,
        candidate_rank=rank,
        source_asset_uri=None,
        classical_attempt=classical_report.to_json(),
        max_image_side=ai_config.max_image_side,
        max_matches=ai_config.max_matches,
        device=_resolved_ai_device(ai_config),
    )
    outputs = _run_ai_matchers_with_output_cache(
        payload,
        ai_config,
        source_cache_key=source_cache_key,
        ai_output_cache=ai_output_cache,
    )
    results: list[_AIAttemptResult] = []
    for offset, output in enumerate(outputs):
        result = _verify_ai_output(
            payload=payload,
            output=output,
            config=config,
            rank=rank,
            score_visual=score_visual,
            reference_context=reference_context,
        )
        if ai_config.save_diagnostics:
            try:
                artifacts = write_ai_attempt_diagnostics(
                    output_dir=output_dir,
                    attempt_index=next_attempt_index + offset,
                    payload=payload,
                    output=output,
                    attempt_report=result.report.to_json(),
                    match_set=result.match_set,
                    max_drawn_matches=config.diagnostic_max_drawn_matches,
                )
                result = _replace_attempt_diagnostics(result, artifacts)
            except Exception as exc:  # pragma: no cover - diagnóstico não pode derrubar job
                result = _replace_attempt_diagnostics(result, {"ai_diagnostic_error": str(exc)})
        results.append(result)
    if ai_config.save_diagnostics and any(
        item.report.matcher_name == "matchanything" for item in results
    ):
        try:
            comparison_artifacts = write_ai_comparison_report(
                output_dir=output_dir,
                attempts=(
                    classical_report.to_json(),
                    *(item.report.to_json() for item in results),
                ),
            )
            if comparison_artifacts:
                results = [
                    _replace_attempt_diagnostics(item, comparison_artifacts)
                    if item.report.matcher_name == "matchanything"
                    else item
                    for item in results
                ]
        except Exception as exc:  # pragma: no cover - relatório não pode derrubar job
            results = [
                _replace_attempt_diagnostics(
                    item,
                    {"ai_comparison_report_error": str(exc)},
                )
                if item.report.matcher_name == "matchanything"
                else item
                for item in results
            ]
    return tuple(results)




_GLOBAL_AI_OUTPUT_CACHE: dict[tuple[str, str, str, str], AIMatchingOutput] = {}
_GLOBAL_AI_OUTPUT_CACHE_MAX = 128
def _run_ai_matchers_with_output_cache(
    payload: AIMatchingInput,
    ai_config: AIMatchingConfig,
    *,
    source_cache_key: str,
    ai_output_cache: dict[tuple[str, str, str, str], AIMatchingOutput],
) -> tuple[AIMatchingOutput, ...]:
    outputs: list[AIMatchingOutput] = []
    config_hash = _ai_config_hash(ai_config)
    for matcher_name in ai_config.matchers:
        normalized = _normalized_ai_matcher_name(matcher_name)
        cache_key = (source_cache_key, payload.patch.patch_id, normalized, config_hash)
        cached = ai_output_cache.get(cache_key)
        if cached is not None:
            outputs.append(_with_ai_cache_metadata(cached, cache_hit=True))
            continue
        matcher_config = replace(ai_config, matchers=(matcher_name,))
        matcher_outputs = run_ai_matchers(payload, matcher_config)
        if not matcher_outputs:
            continue
        output = _with_ai_cache_metadata(matcher_outputs[0], cache_hit=False)
        if len(ai_output_cache) >= _GLOBAL_AI_OUTPUT_CACHE_MAX:
            ai_output_cache.pop(next(iter(ai_output_cache)))
        ai_output_cache[cache_key] = output
        outputs.append(output)
    return tuple(outputs)


def _ai_config_hash(ai_config: AIMatchingConfig) -> str:
    return json.dumps(ai_config.to_json(), ensure_ascii=False, sort_keys=True, default=str)


def _normalized_ai_matcher_name(value: str) -> str:
    normalized = value.strip().lower()
    if normalized == "fake_ai_matcher":
        return "fake_ai"
    return normalized


def _with_ai_cache_metadata(
    output: AIMatchingOutput,
    *,
    cache_hit: bool,
) -> AIMatchingOutput:
    metadata = dict(output.diagnostic_metadata)
    metadata["ai_output_cache_hit"] = cache_hit
    return replace(output, diagnostic_metadata=metadata)


def _should_run_ai_for_attempt(
    ai_config: AIMatchingConfig,
    *,
    classical_report: CandidateAttemptReport,
    rank: int,
    score_visual: float,
    ai_pairs_executed: int,
) -> bool:
    if not ai_config.enabled or ai_config.policy == "off":
        return False
    if ai_config.max_pairs_per_image <= 0 or ai_config.top_failed_attempts <= 0:
        return False
    if ai_pairs_executed >= min(ai_config.max_pairs_per_image, ai_config.top_failed_attempts):
        return False
    if rank > ai_config.max_candidates:
        return False
    if score_visual < ai_config.min_classical_score_visual:
        return False
    if classical_report.status != "rejected":
        return False
    reason = classical_report.reason or ""
    if any(item and item in reason for item in ai_config.skip_after_reasons):
        return False
    return any(item and item in reason for item in ai_config.run_after_reasons)


def _resolved_ai_device(ai_config: AIMatchingConfig) -> str:
    if ai_config.device == "auto":
        return ai_config.fallback_device
    return ai_config.device


def _verify_ai_output(
    *,
    payload: AIMatchingInput,
    output: AIMatchingOutput,
    config: CandidateGeoreferenceConfig,
    rank: int,
    score_visual: float,
    reference_context: str,
) -> _AIAttemptResult:
    if output.status != "succeeded" or not output.candidates:
        report = _ai_attempt_report(
            output=output,
            rank=rank,
            score_visual=score_visual,
            patch=payload.patch,
            status="rejected",
            reason=_ai_status_reason(output),
            reference_context=reference_context,
            verification=None,
        )
        return _AIAttemptResult(accepted=False, report=report)

    source_xy = np.asarray(
        [[candidate.image_x, candidate.image_y] for candidate in output.candidates],
        dtype=np.float64,
    )
    target_xy = np.asarray(
        [[candidate.reference_x, candidate.reference_y] for candidate in output.candidates],
        dtype=np.float64,
    )
    verifier = StrongGeometricVerifier(config=_verification_config(config, payload.reference_image))
    verification = verifier.verify_points(
        source_xy,
        target_xy,
        image_width=int(payload.source_image.shape[1]),
        image_height=int(payload.source_image.shape[0]),
    )
    match_set = _ai_match_set(output, verification.inlier_mask, verification.metrics)
    if config.ai_matching.policy == "diagnostic_only":
        status = "rejected"
        reason = "ai_diagnostic_only"
        accepted = False
    elif verification.accepted and output.production_safe:
        status = "accepted"
        reason = None
        accepted = True
    elif verification.accepted and not output.production_safe:
        status = "needs_review"
        if bool(output.diagnostic_metadata.get("experimental")):
            reason = "matchanything_experimental_manual_review"
        else:
            reason = "ai_matcher_not_production_safe"
        accepted = False
    elif verification.status.value == "needs_review":
        status = "needs_review"
        reason = ";".join(verification.reasons) or verification.status.value
        accepted = False
    else:
        status = "rejected"
        reason = ";".join(verification.reasons) or verification.status.value
        accepted = False
    report = _ai_attempt_report(
        output=output,
        rank=rank,
        score_visual=score_visual,
        patch=payload.patch,
        status=status,
        reason=reason,
        reference_context=reference_context,
        verification=verification,
    )
    homography = verification.homography if accepted else None
    return _AIAttemptResult(
        accepted=accepted,
        report=report,
        homography=homography,
        match_set=match_set,
    )


def _ai_status_reason(output: AIMatchingOutput) -> str:
    if output.status == "ai_unavailable":
        return "ai_unavailable"
    if output.status == "timeout":
        return "ai_timeout"
    if output.status == "failed":
        return "ai_failed"
    return output.status or "ai_not_succeeded"


def _ai_attempt_report(
    *,
    output: AIMatchingOutput,
    rank: int,
    score_visual: float,
    patch: PatchInput,
    status: str,
    reason: str | None,
    reference_context: str,
    verification: StrongVerificationResult | None,
) -> CandidateAttemptReport:
    metrics = None if verification is None else verification.metrics
    return CandidateAttemptReport(
        patch_id=patch.patch_id,
        rank=rank,
        score_visual=round(score_visual, 6),
        status=status,
        reason=reason,
        raw_matches=output.raw_match_count,
        inliers=0 if metrics is None else metrics.inlier_count,
        inlier_ratio=0.0 if metrics is None else metrics.inlier_ratio,
        rmse_px=None if metrics is None else metrics.rmse_px,
        p95_px=None if metrics is None else metrics.p95_error_px,
        verifier_status=None if verification is None else verification.status.value,
        verifier_reasons=() if verification is None else verification.reasons,
        zoom=patch.zoom,
        candidate_kind=_candidate_kind(patch),
        processing_note="sprint22_ai_matching;strong_verifier_required",
        preprocess_mode="ai",
        reference_context=reference_context,
        matcher_family="ai",
        matcher_name=output.matcher_name,
        model_name=output.model_name,
        model_version=output.model_version,
        device=output.device,
        inference_seconds=output.inference_seconds,
        confidence_stats=dict(output.confidence_stats),
        ai_status=output.status,
        ai_error_message=output.error_message,
        ai_production_safe=output.production_safe,
        ai_experimental=_metadata_bool(output.diagnostic_metadata.get("experimental")),
        ai_auto_accept_allowed=_metadata_bool(
            output.diagnostic_metadata.get("auto_accept_allowed")
        ),
        ai_recommended_action=_metadata_str(
            output.diagnostic_metadata.get("recommended_action")
        ),
        ai_model_cache_hit=_metadata_bool(output.diagnostic_metadata.get("model_cache_hit")),
        ai_output_cache_hit=_metadata_bool(
            output.diagnostic_metadata.get("ai_output_cache_hit")
        ),
    )


def _metadata_bool(value: object) -> bool | None:
    if isinstance(value, bool):
        return value
    return None


def _metadata_str(value: object) -> str | None:
    if isinstance(value, str):
        return value
    return None


def _ai_match_set(
    output: AIMatchingOutput,
    inlier_mask: NDArray[np.bool_] | None,
    metrics: StrongVerificationMetrics | None,
) -> MatchSet:
    if inlier_mask is None or inlier_mask.shape[0] != len(output.candidates):
        accepted_mask = np.zeros(len(output.candidates), dtype=bool)
    else:
        accepted_mask = inlier_mask.astype(bool)
    candidates: list[MatchCandidate] = []
    for index, candidate in enumerate(output.candidates):
        accepted = bool(accepted_mask[index])
        candidates.append(
            MatchCandidate(
                image_x=candidate.image_x,
                image_y=candidate.image_y,
                reference_x=candidate.reference_x,
                reference_y=candidate.reference_y,
                distance=candidate.distance,
                confidence=candidate.confidence,
                accepted=accepted,
                rejection_reason=None if accepted else "strong_verifier_outlier",
            )
        )
    return MatchSet(
        matcher_name=f"ai_{output.matcher_name}_strong_verifier",
        candidates=tuple(candidates),
        raw_match_count=output.raw_match_count,
        inlier_count=0 if metrics is None else metrics.inlier_count,
        inlier_ratio=0.0 if metrics is None else metrics.inlier_ratio,
        rmse_px=None if metrics is None else metrics.rmse_px,
        median_error_px=None if metrics is None else metrics.median_error_px,
        p95_error_px=None if metrics is None else metrics.p95_error_px,
    )


def _replace_attempt_diagnostics(
    result: _AIAttemptResult,
    artifacts: dict[str, str],
) -> _AIAttemptResult:
    report = result.report
    updated_report = CandidateAttemptReport(
        patch_id=report.patch_id,
        rank=report.rank,
        score_visual=report.score_visual,
        status=report.status,
        reason=report.reason,
        raw_matches=report.raw_matches,
        inliers=report.inliers,
        inlier_ratio=report.inlier_ratio,
        rmse_px=report.rmse_px,
        p95_px=report.p95_px,
        verifier_status=report.verifier_status,
        verifier_reasons=report.verifier_reasons,
        zoom=report.zoom,
        candidate_kind=report.candidate_kind,
        processing_note=report.processing_note,
        preprocess_mode=report.preprocess_mode,
        reference_context=report.reference_context,
        feature_cache_hit=report.feature_cache_hit,
        source_feature_count=report.source_feature_count,
        reference_feature_count=report.reference_feature_count,
        diagnostic_artifacts={**report.diagnostic_artifacts, **artifacts},
        matcher_family=report.matcher_family,
        matcher_name=report.matcher_name,
        model_name=report.model_name,
        model_version=report.model_version,
        device=report.device,
        inference_seconds=report.inference_seconds,
        confidence_stats=dict(report.confidence_stats),
        ai_status=report.ai_status,
        ai_error_message=report.ai_error_message,
        ai_production_safe=report.ai_production_safe,
        ai_experimental=report.ai_experimental,
        ai_auto_accept_allowed=report.ai_auto_accept_allowed,
        ai_recommended_action=report.ai_recommended_action,
        ai_model_cache_hit=report.ai_model_cache_hit,
        ai_output_cache_hit=report.ai_output_cache_hit,
    )
    return _AIAttemptResult(
        accepted=result.accepted,
        report=updated_report,
        homography=result.homography,
        match_set=result.match_set,
    )


def _match_and_verify(
    source_image: ImageArray,
    reference_image: ImageArray,
    *,
    config: CandidateGeoreferenceConfig,
    detector: RootSIFTDetector,
    matcher: FLANNMatcher,
    feature_cache: FeatureCache,
    source_identity: str,
    reference_identity: str,
    preprocess_mode: PreprocessMode,
    reference_context: str,
) -> _MatchVerificationResult:
    prepared_source = _prepare_match_image(source_image, config.max_match_dimension)
    prepared_reference = _prepare_match_image(reference_image, config.max_match_dimension)
    source_width = int(prepared_source.image.shape[1])
    source_height = int(prepared_source.image.shape[0])
    source_features, source_cache_hit, source_feature_count = feature_cache.get_or_compute(
        image=prepared_source.image,
        identity=f"{source_identity}-{source_width}x{source_height}",
        mode=preprocess_mode,
        detector=detector,
    )
    reference_features, reference_cache_hit, reference_feature_count = feature_cache.get_or_compute(
        image=prepared_reference.image,
        identity=(
            f"{reference_identity}-{reference_context}-"
            f"{prepared_reference.image.shape[1]}x{prepared_reference.image.shape[0]}"
        ),
        mode=preprocess_mode,
        detector=detector,
    )
    matches = matcher.match(source_features, reference_features)
    cache_hit = source_cache_hit and reference_cache_hit
    source_xy_small = np.asarray(
        [source_features.keypoints_xy[match.query_index] for match in matches],
        dtype=np.float64,
    ).reshape((-1, 2))
    target_xy_small = np.asarray(
        [reference_features.keypoints_xy[match.train_index] for match in matches],
        dtype=np.float64,
    ).reshape((-1, 2))
    source_xy_full = _unscale_xy(source_xy_small, prepared_source)
    target_xy_full = _unscale_xy(target_xy_small, prepared_reference)
    if len(matches) < 8:
        return _MatchVerificationResult(
            accepted=False,
            report=CandidateAttemptReport(
                patch_id="unknown",
                rank=0,
                score_visual=0.0,
                status="rejected",
                reason="too_few_matches",
                raw_matches=len(matches),
                processing_note="feature_cache;reference_features_resized",
                preprocess_mode=preprocess_mode,
                reference_context=reference_context,
                feature_cache_hit=cache_hit,
                source_feature_count=source_feature_count,
                reference_feature_count=reference_feature_count,
            ),
            match_set=_match_set(matches, source_xy_full, target_xy_full, None),
        )
    verifier = StrongGeometricVerifier(
        config=_verification_config(config, prepared_reference.image)
    )
    verification = verifier.verify_points(
        source_xy_small,
        target_xy_small,
        image_width=int(prepared_source.image.shape[1]),
        image_height=int(prepared_source.image.shape[0]),
    )
    metrics = verification.metrics
    report = CandidateAttemptReport(
        patch_id="unknown",
        rank=0,
        score_visual=0.0,
        status=(
            "accepted"
            if verification.accepted
            else "needs_review"
            if verification.status.value == "needs_review"
            else "rejected"
        ),
        reason=(
            None
            if verification.accepted
            else ";".join(verification.reasons) or verification.status.value
        ),
        raw_matches=len(matches),
        inliers=0 if metrics is None else metrics.inlier_count,
        inlier_ratio=0.0 if metrics is None else metrics.inlier_ratio,
        rmse_px=None if metrics is None else metrics.rmse_px,
        p95_px=None if metrics is None else metrics.p95_error_px,
        verifier_status=verification.status.value,
        verifier_reasons=verification.reasons,
        processing_note="feature_cache;matching_resized_then_homography_scaled",
        preprocess_mode=preprocess_mode,
        reference_context=reference_context,
        feature_cache_hit=cache_hit,
        source_feature_count=source_feature_count,
        reference_feature_count=reference_feature_count,
    )
    homography_full = None
    if verification.homography is not None:
        homography_full = _scale_homography_to_full_resolution(
            verification.homography,
            prepared_source=prepared_source,
            prepared_reference=prepared_reference,
        )
    match_set = _match_set(matches, source_xy_full, target_xy_full, verification.inlier_mask)
    return _MatchVerificationResult(
        accepted=verification.accepted,
        report=report,
        homography=homography_full,
        match_set=match_set,
    )


def _as_uint8_array(array: NDArray[Any]) -> ImageArray:
    if array.dtype != np.uint8:
        array = array.astype(np.uint8, copy=False)
    return cast(ImageArray, array)


def _warp_source_to_tight_georeferenced_output(
    *,
    source_image: ImageArray,
    homography: Float32Array,
    patch: PatchInput,
    config: CandidateGeoreferenceConfig,
) -> _WarpedOutput:
    """Warp source to a tight geospatial bbox, preserving source resolution when possible.

    The homography maps source pixels into the accepted reference context pixel space.
    Older code warped directly to the full reference tile/mosaic extent, which created
    large black borders and forced the output resolution to the reference tile zoom.
    This function projects the source footprint, builds a tight output grid around it,
    optionally supersamples the reference pixel grid so output dimensions stay close to
    the input image, and writes an alpha band for transparent no-data borders.
    """

    source_h = int(source_image.shape[0])
    source_w = int(source_image.shape[1])
    patch_h = int(patch.image.shape[0])
    patch_w = int(patch.image.shape[1])
    projected = _project_source_corners(homography, source_w=source_w, source_h=source_h)
    min_x = float(np.floor(np.min(projected[:, 0]) - config.output_padding_px))
    min_y = float(np.floor(np.min(projected[:, 1]) - config.output_padding_px))
    max_x = float(np.ceil(np.max(projected[:, 0]) + config.output_padding_px))
    max_y = float(np.ceil(np.max(projected[:, 1]) + config.output_padding_px))
    bbox_w = max(1.0, max_x - min_x)
    bbox_h = max(1.0, max_y - min_y)

    if config.preserve_source_resolution:
        scale_x = source_w / bbox_w
        scale_y = source_h / bbox_h
        output_scale = max(1.0, min(scale_x, scale_y))
    else:
        output_scale = 1.0
    max_dimension = max(256, int(config.max_output_dimension))
    output_scale = min(output_scale, max_dimension / max(bbox_w, bbox_h))
    output_scale = max(1.0, output_scale)

    out_w = max(1, int(np.ceil(bbox_w * output_scale)))
    out_h = max(1, int(np.ceil(bbox_h * output_scale)))
    translation_scale = np.asarray(
        [
            [output_scale, 0.0, -min_x * output_scale],
            [0.0, output_scale, -min_y * output_scale],
            [0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )
    output_homography = (translation_scale @ homography.astype(np.float64)).astype(np.float32)
    warped_rgb = warp_perspective(
        source_image,
        output_homography,
        (out_w, out_h),
        border_value=0,
    )
    source_mask = np.full((source_h, source_w), 255, dtype=np.uint8)
    warped_mask = _as_uint8_array(
        cv2.warpPerspective(
            source_mask,
            output_homography,
            (out_w, out_h),
            flags=cv2.INTER_NEAREST,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=0,
        )
    )
    if config.crop_output_to_valid_data:
        warped_rgb, warped_mask, crop_offsets = _crop_to_alpha_mask(warped_rgb, warped_mask)
        crop_x, crop_y = crop_offsets
        min_x += crop_x / output_scale
        min_y += crop_y / output_scale
        out_h = int(warped_rgb.shape[0])
        out_w = int(warped_rgb.shape[1])
        max_x = min_x + out_w / output_scale
        max_y = min_y + out_h / output_scale

    warped_rgba = _rgba_with_alpha(warped_rgb, warped_mask)
    output_bounds = _bounds_from_reference_pixel_bbox(
        patch.bounds,
        patch_width=patch_w,
        patch_height=patch_h,
        min_x=min_x,
        min_y=min_y,
        max_x=max_x,
        max_y=max_y,
    )
    ref_pixel_size_x = patch.bounds.width / patch_w
    ref_pixel_size_y = patch.bounds.height / patch_h
    metadata: dict[str, object] = {
        "output_width": int(warped_rgba.shape[1]),
        "output_height": int(warped_rgba.shape[0]),
        "source_width": source_w,
        "source_height": source_h,
        "reference_context_width": patch_w,
        "reference_context_height": patch_h,
        "reference_pixel_size_x": ref_pixel_size_x,
        "reference_pixel_size_y": ref_pixel_size_y,
        "output_pixel_size_x": output_bounds.width / int(warped_rgba.shape[1]),
        "output_pixel_size_y": output_bounds.height / int(warped_rgba.shape[0]),
        "output_scale_from_reference": output_scale,
        "projected_reference_bbox_px": [min_x, min_y, max_x, max_y],
        "has_alpha_nodata": True,
        "cropped_to_valid_data": config.crop_output_to_valid_data,
    }
    return _WarpedOutput(image=warped_rgba, bounds=output_bounds, metadata=metadata)


def _project_source_corners(
    homography: Float32Array,
    *,
    source_w: int,
    source_h: int,
) -> Float64Array:
    corners = np.asarray(
        [
            [0.0, 0.0],
            [source_w - 1.0, 0.0],
            [source_w - 1.0, source_h - 1.0],
            [0.0, source_h - 1.0],
        ],
        dtype=np.float64,
    )
    transformed = cv2.perspectiveTransform(
        corners.reshape(1, 4, 2),
        homography.astype(np.float64),
    ).reshape(4, 2)
    return transformed.astype(np.float64)


def _crop_to_alpha_mask(
    image: ImageArray,
    alpha: NDArray[np.uint8],
) -> tuple[ImageArray, NDArray[np.uint8], tuple[int, int]]:
    coords = np.argwhere(alpha > 0)
    if coords.size == 0:
        return image, alpha, (0, 0)
    min_y, min_x = coords.min(axis=0)
    max_y, max_x = coords.max(axis=0)
    x0 = int(min_x)
    y0 = int(min_y)
    x1 = int(max_x) + 1
    y1 = int(max_y) + 1
    return image[y0:y1, x0:x1].copy(), alpha[y0:y1, x0:x1].copy(), (x0, y0)


def _rgba_with_alpha(image: ImageArray, alpha: NDArray[np.uint8]) -> ImageArray:
    if image.ndim == 2:
        rgb = np.repeat(image[:, :, None], 3, axis=2)
    elif image.shape[2] == 4:
        rgb = image[:, :, :3]
    else:
        rgb = image[:, :, :3]
    if alpha.shape[:2] != rgb.shape[:2]:
        alpha = _as_uint8_array(
            cv2.resize(
                alpha,
                (rgb.shape[1], rgb.shape[0]),
                interpolation=cv2.INTER_NEAREST,
            )
        )
    rgba = np.dstack((rgb, alpha.astype(np.uint8)))
    return _as_uint8_array(rgba)


def _bounds_from_reference_pixel_bbox(
    bounds: Bounds,
    *,
    patch_width: int,
    patch_height: int,
    min_x: float,
    min_y: float,
    max_x: float,
    max_y: float,
) -> Bounds:
    pixel_width = bounds.width / patch_width
    pixel_height = bounds.height / patch_height
    return Bounds(
        minx=bounds.minx + min_x * pixel_width,
        miny=bounds.maxy - max_y * pixel_height,
        maxx=bounds.minx + max_x * pixel_width,
        maxy=bounds.maxy - min_y * pixel_height,
        crs=bounds.crs,
    )



def _attach_attempt_diagnostics(
    report: CandidateAttemptReport,
    *,
    output_dir: Path,
    attempt_index: int,
    source_image: ImageArray,
    reference_image: ImageArray,
    patch: PatchInput,
    match_set: MatchSet,
    max_drawn_matches: int,
) -> CandidateAttemptReport:
    """Grava diagnóstico visual/vetorial de uma tentativa sem interferir na decisão."""
    try:
        diagnostics_dir = output_dir / "attempt_diagnostics"
        diagnostics_dir.mkdir(parents=True, exist_ok=True)
        preprocess_mode = report.preprocess_mode or "raw"
        stem = _safe_diagnostic_stem(
            f"attempt_{attempt_index:03d}_rank_{report.rank:02d}_"
            f"{report.patch_id}_{preprocess_mode}"
        )
        artifacts: dict[str, str] = {}
        coordinates_path = diagnostics_dir / f"{stem}_matches.json"
        coordinates_path.write_text(
            json.dumps(
                _matches_coordinates_payload(report, patch, match_set),
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            ),
            encoding="utf-8",
        )
        artifacts["matches_json"] = str(coordinates_path.relative_to(output_dir))

        all_geojson = diagnostics_dir / f"{stem}_matches.geojson"
        inliers_geojson = diagnostics_dir / f"{stem}_inliers.geojson"
        rejected_geojson = diagnostics_dir / f"{stem}_rejected_inliers.geojson"
        _write_match_subset_geojson(all_geojson, patch, match_set, accepted=None)
        _write_match_subset_geojson(inliers_geojson, patch, match_set, accepted=True)
        _write_match_subset_geojson(rejected_geojson, patch, match_set, accepted=False)
        artifacts["matches_geojson"] = str(all_geojson.relative_to(output_dir))
        artifacts["inliers_geojson"] = str(inliers_geojson.relative_to(output_dir))
        artifacts["rejected_inliers_geojson"] = str(rejected_geojson.relative_to(output_dir))

        gpkg_path = diagnostics_dir / f"{stem}_rejected_inliers.gpkg"
        if _try_write_match_subset_gpkg(gpkg_path, patch, match_set, accepted=False):
            artifacts["rejected_inliers_gpkg"] = str(gpkg_path.relative_to(output_dir))

        jpg_path = diagnostics_dir / f"{stem}_visual.jpg"
        _write_attempt_visual_jpg(
            jpg_path,
            source_image=source_image,
            reference_image=reference_image,
            patch=patch,
            report=report,
            match_set=match_set,
            max_drawn_matches=max_drawn_matches,
        )
        artifacts["visual_jpg"] = str(jpg_path.relative_to(output_dir))
        return CandidateAttemptReport(
            patch_id=report.patch_id,
            rank=report.rank,
            score_visual=report.score_visual,
            status=report.status,
            reason=report.reason,
            raw_matches=report.raw_matches,
            inliers=report.inliers,
            inlier_ratio=report.inlier_ratio,
            rmse_px=report.rmse_px,
            p95_px=report.p95_px,
            verifier_status=report.verifier_status,
            verifier_reasons=report.verifier_reasons,
            zoom=report.zoom,
            candidate_kind=report.candidate_kind,
            processing_note=report.processing_note,
            preprocess_mode=report.preprocess_mode,
            reference_context=report.reference_context,
            feature_cache_hit=report.feature_cache_hit,
            source_feature_count=report.source_feature_count,
            reference_feature_count=report.reference_feature_count,
            diagnostic_artifacts=artifacts,
        )
    except Exception as exc:  # pragma: no cover - diagnóstico não pode derrubar o pipeline
        artifacts = {"diagnostic_error": str(exc)}
        return CandidateAttemptReport(
            patch_id=report.patch_id,
            rank=report.rank,
            score_visual=report.score_visual,
            status=report.status,
            reason=report.reason,
            raw_matches=report.raw_matches,
            inliers=report.inliers,
            inlier_ratio=report.inlier_ratio,
            rmse_px=report.rmse_px,
            p95_px=report.p95_px,
            verifier_status=report.verifier_status,
            verifier_reasons=report.verifier_reasons,
            zoom=report.zoom,
            candidate_kind=report.candidate_kind,
            processing_note=report.processing_note,
            preprocess_mode=report.preprocess_mode,
            reference_context=report.reference_context,
            feature_cache_hit=report.feature_cache_hit,
            source_feature_count=report.source_feature_count,
            reference_feature_count=report.reference_feature_count,
            diagnostic_artifacts=artifacts,
        )


def _safe_diagnostic_stem(value: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("._-")
    return normalized[:180] or "attempt"


def _matches_coordinates_payload(
    report: CandidateAttemptReport,
    patch: PatchInput,
    match_set: MatchSet,
) -> dict[str, object]:
    return {
        "patch_id": report.patch_id,
        "rank": report.rank,
        "status": report.status,
        "reason": report.reason,
        "metrics": {
            "raw_matches": report.raw_matches,
            "inliers": report.inliers,
            "inlier_ratio": report.inlier_ratio,
            "rmse_px": report.rmse_px,
            "p95_px": report.p95_px,
            "verifier_status": report.verifier_status,
            "verifier_reasons": list(report.verifier_reasons),
        },
        "patch": {
            "zoom": patch.zoom,
            "bounds": [patch.bounds.minx, patch.bounds.miny, patch.bounds.maxx, patch.bounds.maxy],
            "crs": patch.bounds.crs,
            "image_width": int(patch.image.shape[1]),
            "image_height": int(patch.image.shape[0]),
        },
        "matches": [
            _match_coordinate_payload(index, candidate, patch)
            for index, candidate in enumerate(match_set.candidates, start=1)
        ],
    }


def _match_coordinate_payload(
    index: int,
    candidate: MatchCandidate,
    patch: PatchInput,
) -> dict[str, object]:
    world_x, world_y = _reference_pixel_to_world_for_patch(
        candidate.reference_x,
        candidate.reference_y,
        patch,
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


def _reference_pixel_to_world_for_patch(
    reference_x: float,
    reference_y: float,
    patch: PatchInput,
) -> tuple[float, float]:
    width = max(1, int(patch.image.shape[1]))
    height = max(1, int(patch.image.shape[0]))
    x = patch.bounds.minx + (reference_x / float(width)) * patch.bounds.width
    y = patch.bounds.maxy - (reference_y / float(height)) * patch.bounds.height
    return float(x), float(y)


def _write_match_subset_geojson(
    path: Path,
    patch: PatchInput,
    match_set: MatchSet,
    *,
    accepted: bool | None,
) -> None:
    features = []
    for index, candidate in enumerate(match_set.candidates, start=1):
        if accepted is not None and candidate.accepted is not accepted:
            continue
        world_x, world_y = _reference_pixel_to_world_for_patch(
            candidate.reference_x,
            candidate.reference_y,
            patch,
        )
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [world_x, world_y]},
                "properties": {
                    "match_id": index,
                    "matcher": match_set.matcher_name,
                    "accepted": candidate.accepted,
                    "image_x": candidate.image_x,
                    "image_y": candidate.image_y,
                    "reference_x": candidate.reference_x,
                    "reference_y": candidate.reference_y,
                    "distance": candidate.distance,
                    "confidence": candidate.confidence,
                    "rejection_reason": candidate.rejection_reason,
                    "patch_id": patch.patch_id,
                    "crs": patch.bounds.crs,
                },
            }
        )
    path.write_text(
        json.dumps(
            {"type": "FeatureCollection", "name": path.stem, "features": features},
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )


def _try_write_match_subset_gpkg(
    path: Path,
    patch: PatchInput,
    match_set: MatchSet,
    *,
    accepted: bool | None,
) -> bool:
    try:
        import fiona  # type: ignore[import-untyped]
    except ImportError:
        return False
    try:
        if path.exists():
            path.unlink()
        schema = {
            "geometry": "Point",
            "properties": {
                "match_id": "int",
                "accepted": "int",
                "image_x": "float",
                "image_y": "float",
                "reference_x": "float",
                "reference_y": "float",
                "distance": "float",
                "confidence": "float",
                "patch_id": "str:120",
            },
        }
        with fiona.open(
            path,
            "w",
            driver="GPKG",
            layer=path.stem[:60],
            schema=schema,
            crs=patch.bounds.crs,
        ) as sink:
            for index, candidate in enumerate(match_set.candidates, start=1):
                if accepted is not None and candidate.accepted is not accepted:
                    continue
                world_x, world_y = _reference_pixel_to_world_for_patch(
                    candidate.reference_x,
                    candidate.reference_y,
                    patch,
                )
                sink.write(
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [world_x, world_y]},
                        "properties": {
                            "match_id": index,
                            "accepted": int(candidate.accepted),
                            "image_x": candidate.image_x,
                            "image_y": candidate.image_y,
                            "reference_x": candidate.reference_x,
                            "reference_y": candidate.reference_y,
                            "distance": candidate.distance,
                            "confidence": candidate.confidence,
                            "patch_id": patch.patch_id,
                        },
                    }
                )
        return True
    except Exception:
        return False


def _write_attempt_visual_jpg(
    path: Path,
    *,
    source_image: ImageArray,
    reference_image: ImageArray,
    patch: PatchInput,
    report: CandidateAttemptReport,
    match_set: MatchSet,
    max_drawn_matches: int,
) -> None:
    source = _rgb_u8(source_image)
    reference = _rgb_u8(reference_image)
    source_panel = _resize_for_diagnostic(source, max_side=720)
    reference_panel = _resize_for_diagnostic(reference, max_side=720)
    height = max(source_panel.shape[0], reference_panel.shape[0])
    canvas_width = source_panel.shape[1] + reference_panel.shape[1]
    canvas = np.full((height, canvas_width, 3), 255, dtype=np.uint8)
    canvas[: source_panel.shape[0], : source_panel.shape[1]] = source_panel
    xoff = source_panel.shape[1]
    canvas[: reference_panel.shape[0], xoff : xoff + reference_panel.shape[1]] = reference_panel
    sx = source_panel.shape[1] / max(1, source.shape[1])
    sy = source_panel.shape[0] / max(1, source.shape[0])
    rx = reference_panel.shape[1] / max(1, reference.shape[1])
    ry = reference_panel.shape[0] / max(1, reference.shape[0])

    cv2.rectangle(
        canvas,
        (0, 0),
        (source_panel.shape[1] - 1, source_panel.shape[0] - 1),
        (80, 80, 80),
        2,
    )
    cv2.rectangle(
        canvas,
        (xoff, 0),
        (xoff + reference_panel.shape[1] - 1, reference_panel.shape[0] - 1),
        (80, 80, 80),
        2,
    )
    _draw_sampled_matches(
        canvas,
        match_set,
        xoff=xoff,
        sx=sx,
        sy=sy,
        rx=rx,
        ry=ry,
        limit=max_drawn_matches,
    )
    _draw_diagnostic_labels(canvas, report, patch, match_set)
    cv2.imwrite(
        str(path),
        cv2.cvtColor(canvas, cv2.COLOR_RGB2BGR),
        [int(cv2.IMWRITE_JPEG_QUALITY), 88],
    )


def _rgb_u8(image: ImageArray) -> ImageArray:
    if image.ndim == 2:
        return _as_uint8_array(np.repeat(image[:, :, None], 3, axis=2))
    if image.shape[2] >= 3:
        return _as_uint8_array(image[:, :, :3])
    return _as_uint8_array(np.repeat(image[:, :, :1], 3, axis=2))


def _resize_for_diagnostic(image: ImageArray, *, max_side: int) -> ImageArray:
    height, width = image.shape[:2]
    scale = min(1.0, max_side / float(max(width, height)))
    if scale >= 1.0:
        return image.copy()

    target_size = (
        max(1, round(width * scale)),
        max(1, round(height * scale)),
    )
    resized = cv2.resize(
        image,
        target_size,
        interpolation=cv2.INTER_AREA,
    )
    return _as_uint8_array(resized)


def _draw_sampled_matches(
    canvas: ImageArray,
    match_set: MatchSet,
    *,
    xoff: int,
    sx: float,
    sy: float,
    rx: float,
    ry: float,
    limit: int,
) -> None:
    candidates = list(match_set.candidates)
    if len(candidates) > limit:
        accepted = [c for c in candidates if c.accepted]
        rejected = [c for c in candidates if not c.accepted]
        keep_acc = min(len(accepted), max(1, limit // 2))
        keep_rej = max(0, limit - keep_acc)
        candidates = accepted[:keep_acc] + rejected[:keep_rej]
    for candidate in candidates:
        p1 = (
            round(candidate.image_x * sx),
            round(candidate.image_y * sy),
        )
        p2 = (
            xoff + round(candidate.reference_x * rx),
            round(candidate.reference_y * ry),
        )
        color = (0, 180, 0) if candidate.accepted else (220, 0, 0)
        cv2.line(canvas, p1, p2, color, 1, cv2.LINE_AA)
        cv2.circle(canvas, p1, 3, color, -1, cv2.LINE_AA)
        cv2.circle(canvas, p2, 3, color, -1, cv2.LINE_AA)


def _draw_diagnostic_labels(
    canvas: ImageArray,
    report: CandidateAttemptReport,
    patch: PatchInput,
    match_set: MatchSet,
) -> None:
    lines = [
        "SOURCE / REFERENCE PATCH",
        f"patch={patch.patch_id} rank={report.rank} status={report.status}",
        (
            f"raw={match_set.raw_match_count} "
            f"inliers={match_set.inlier_count} "
            f"ratio={match_set.inlier_ratio:.3f}"
        ),
        f"rmse={report.rmse_px} p95={report.p95_px} score={report.score_visual}",
        (
            f"bbox={patch.bounds.minx:.3f},{patch.bounds.miny:.3f},"
            f"{patch.bounds.maxx:.3f},{patch.bounds.maxy:.3f} "
            f"{patch.bounds.crs}"
        ),
        f"reason={report.reason or '-'}",
        "green=inlier red=rejected drawn<=sample",
    ]
    y = 22
    for line in lines:
        cv2.putText(
            canvas,
            line[:180],
            (10, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (255, 255, 255),
            3,
            cv2.LINE_AA,
        )
        cv2.putText(
            canvas,
            line[:180],
            (10, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 0, 0),
            1,
            cv2.LINE_AA,
        )
        y += 22


def _write_reference_debug_images(
    output_dir: Path,
    *,
    rank: int,
    center_patch: PatchInput,
    accepted_patch: PatchInput,
    reference_context: str,
) -> None:
    debug_dir = output_dir / "debug_reference_contexts"
    debug_dir.mkdir(parents=True, exist_ok=True)
    center_path = debug_dir / f"rank_{rank:02d}_candidate_tile.png"
    context_path = debug_dir / f"rank_{rank:02d}_{reference_context}.png"
    cv2.imwrite(str(center_path), cv2.cvtColor(center_patch.image, cv2.COLOR_RGB2BGR))
    cv2.imwrite(str(context_path), cv2.cvtColor(accepted_patch.image[:, :, :3], cv2.COLOR_RGB2BGR))
    metadata = {
        "rank": rank,
        "center_patch_id": center_patch.patch_id,
        "accepted_patch_id": accepted_patch.patch_id,
        "reference_context": reference_context,
        "center_bounds": [
            center_patch.bounds.minx,
            center_patch.bounds.miny,
            center_patch.bounds.maxx,
            center_patch.bounds.maxy,
        ],
        "accepted_bounds": [
            accepted_patch.bounds.minx,
            accepted_patch.bounds.miny,
            accepted_patch.bounds.maxx,
            accepted_patch.bounds.maxy,
        ],
        "accepted_shape": list(accepted_patch.image.shape),
    }
    (debug_dir / f"rank_{rank:02d}_{reference_context}.json").write_text(
        __import__("json").dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _prepare_match_image(image: ImageArray, max_dimension: int) -> _PreparedImage:
    height = int(image.shape[0])
    width = int(image.shape[1])
    max_side = max(width, height)
    if max_dimension <= 0 or max_side <= max_dimension:
        return _PreparedImage(image=image, scale_x=1.0, scale_y=1.0)
    scale = float(max_dimension / max_side)
    new_width = max(16, round(width * scale))
    new_height = max(16, round(height * scale))
    resized = cv2.resize(image, (new_width, new_height), interpolation=cv2.INTER_AREA)
    return _PreparedImage(
        image=np.asarray(resized, dtype=np.uint8),
        scale_x=float(new_width / width),
        scale_y=float(new_height / height),
    )


def _unscale_xy(points: Float64Array, prepared: _PreparedImage) -> Float64Array:
    scale = np.asarray([prepared.scale_x, prepared.scale_y], dtype=np.float64)
    return points / scale


def _scale_homography_to_full_resolution(
    homography_small: Float32Array,
    *,
    prepared_source: _PreparedImage,
    prepared_reference: _PreparedImage,
) -> Float32Array:
    source_scale = np.asarray(
        [
            [prepared_source.scale_x, 0.0, 0.0],
            [0.0, prepared_source.scale_y, 0.0],
            [0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )
    reference_scale = np.asarray(
        [
            [prepared_reference.scale_x, 0.0, 0.0],
            [0.0, prepared_reference.scale_y, 0.0],
            [0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )
    full = np.linalg.inv(reference_scale) @ homography_small.astype(np.float64) @ source_scale
    return full.astype(np.float32)


def _with_candidate_context(
    report: CandidateAttemptReport,
    patch_id: str,
    rank: int,
    score_visual: float,
    patch: PatchInput,
) -> CandidateAttemptReport:
    return CandidateAttemptReport(
        patch_id=patch_id,
        rank=rank,
        score_visual=round(score_visual, 6),
        status=report.status,
        reason=report.reason,
        raw_matches=report.raw_matches,
        inliers=report.inliers,
        inlier_ratio=report.inlier_ratio,
        rmse_px=report.rmse_px,
        p95_px=report.p95_px,
        verifier_status=report.verifier_status,
        verifier_reasons=report.verifier_reasons,
        zoom=patch.zoom,
        candidate_kind=_candidate_kind(patch),
        processing_note=report.processing_note,
        preprocess_mode=report.preprocess_mode,
        reference_context=report.reference_context,
        feature_cache_hit=report.feature_cache_hit,
        source_feature_count=report.source_feature_count,
        reference_feature_count=report.reference_feature_count,
        diagnostic_artifacts=dict(report.diagnostic_artifacts),
    )


def _candidate_kind(patch: PatchInput) -> str:
    return "mosaic" if patch.patch_id.startswith("mosaic-") else "tile"


def _verification_config(
    config: CandidateGeoreferenceConfig,
    reference_image: ImageArray,
) -> StrongVerificationConfig:
    if config.strict_validation and min(reference_image.shape[:2]) >= 512:
        return StrongVerificationConfig()
    return StrongVerificationConfig(
        min_matches=8,
        min_inliers=8,
        min_inlier_ratio=0.25,
        max_rmse_px=6.0,
        max_p95_px=12.0,
        max_leave_one_out_rmse_px=10.0,
        min_quadrants_covered=2,
        min_convex_hull_area_ratio=0.01,
        max_edge_concentration_score=0.95,
        max_condition_number=5_000.0,
    )


def _match_set(
    matches: tuple[DescriptorMatch, ...],
    source_xy: Float64Array,
    target_xy: Float64Array,
    inlier_mask: NDArray[np.bool_] | None,
) -> MatchSet:
    if inlier_mask is None or inlier_mask.shape[0] != len(matches):
        accepted = np.zeros(len(matches), dtype=bool)
    else:
        accepted = inlier_mask
    candidates: list[MatchCandidate] = []
    errors: list[float] = []
    for index, match in enumerate(matches):
        src = source_xy[index]
        dst = target_xy[index]
        distance = float(match.distance)
        is_accepted = bool(accepted[index])
        if is_accepted:
            errors.append(float(np.linalg.norm(src - dst)))
        candidates.append(
            MatchCandidate(
                image_x=float(src[0]),
                image_y=float(src[1]),
                reference_x=float(dst[0]),
                reference_y=float(dst[1]),
                distance=distance,
                confidence=max(0.0, min(1.0, 1.0 - float(match.ratio or 0.0))),
                accepted=is_accepted,
            )
        )
    if errors:
        arr = np.asarray(errors, dtype=np.float64)
        rmse = float(np.sqrt(np.mean(np.square(arr))))
        median = float(np.median(arr))
        p95 = float(np.percentile(arr, 95))
    else:
        rmse = None
        median = None
        p95 = None
    return MatchSet(
        matcher_name="rootsift_strong_verifier",
        candidates=tuple(candidates),
        raw_match_count=len(matches),
        inlier_count=int(np.count_nonzero(accepted)),
        inlier_ratio=float(np.count_nonzero(accepted) / len(matches)) if matches else 0.0,
        rmse_px=rmse,
        median_error_px=median,
        p95_error_px=p95,
    )


def _cosine_similarity_unclamped(left: NDArray[np.float64], right: NDArray[np.float64]) -> float:
    denominator = float(np.linalg.norm(left) * np.linalg.norm(right))
    if denominator <= 1e-12:
        return 0.0
    return float(np.dot(left, right) / denominator)


__all__ = [
    "CandidateAttemptReport",
    "CandidateGeoreferenceConfig",
    "CandidateGeoreferenceFailure",
    "CandidateGeoreferenceResult",
    "CandidateGeoreferenceSuccess",
    "RealReferenceJobInput",
    "georeference_from_patch_inputs",
    "georeference_from_reference_tiles",
]
