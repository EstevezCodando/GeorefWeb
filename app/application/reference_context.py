from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from app.application.cancellation import CancellationToken, OperationCancelledError
from app.core.cv.features import RootSIFTDetector
from app.core.cv.homography import RansacHomographyEstimator
from app.core.cv.logging import phase_log
from app.core.cv.matching import FLANNMatcher
from app.core.cv.types import (
    ClassicalStatus,
    FeatureSet,
    FloatArray,
    VerificationResult,
)
from app.core.cv.verifier import GeometricVerifier
from app.core.raster.warp import crop_valid_area, warp_perspective
from app.core.reference.types import ReferenceRenderer, RenderedReference
from app.domain.assets import ReferenceAsset, ReferenceType
from app.domain.context import ReferenceContext
from app.domain.geometry import Bounds


@dataclass(frozen=True, slots=True)
class ReferenceFeatureCache:
    """Cache em disco para descritores/keypoints da referência renderizada."""

    cache_dir: Path

    def __init__(self, cache_dir: str | Path) -> None:
        object.__setattr__(self, "cache_dir", Path(cache_dir))

    def load(self, key: str) -> FeatureSet | None:
        keypoints_path = self.keypoints_path(key)
        descriptors_path = self.descriptors_path(key)
        if not keypoints_path.exists() or not descriptors_path.exists():
            return None
        try:
            keypoints = np.load(keypoints_path).astype(np.float32, copy=False)
            descriptors = np.load(descriptors_path).astype(np.float32, copy=False)
        except (OSError, ValueError):
            # Arquivo corrompido ou truncado — trata como cache miss e remove
            # para que a próxima chamada recalcule.
            _try_delete(keypoints_path)
            _try_delete(descriptors_path)
            return None
        return FeatureSet(keypoints_xy=keypoints, descriptors=descriptors)

    def save(self, key: str, features: FeatureSet) -> None:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        np.save(self.keypoints_path(key), features.keypoints_xy)
        np.save(self.descriptors_path(key), features.descriptors)

    def keypoints_path(self, key: str) -> Path:
        return self.cache_dir / f"{key}.keypoints.npy"

    def descriptors_path(self, key: str) -> Path:
        return self.cache_dir / f"{key}.descriptors.npy"


@dataclass(frozen=True, slots=True)
class ReferenceContextBundle:
    """Contexto reutilizável em memória para processar lote com uma referência."""

    context: ReferenceContext
    rendered_reference: RenderedReference
    reference_features: FeatureSet
    cache_hit: bool
    build_seconds: float
    phase_logs: tuple[dict[str, object], ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class ImageGeoreferenceWithContextResult:
    """Resultado de uma imagem processada contra `ReferenceContextBundle`."""

    image_id: str
    status: ClassicalStatus
    verification: VerificationResult
    homography: FloatArray | None
    warped_image: NDArray[Any] | None = None
    cropped_image: NDArray[Any] | None = None
    phase_logs: tuple[dict[str, object], ...] = field(default_factory=tuple)
    elapsed_seconds: float = 0.0
    error_message: str | None = None


@dataclass(frozen=True, slots=True)
class BatchGeoreferenceReport:
    """Relatório de lote com reuso explícito da referência e tempo economizado."""

    total_images: int
    succeeded: int
    failed: int
    canceled: int
    errors: int
    reference_render_count: int
    reference_descriptor_count: int
    reference_cache_hit: bool
    reference_build_seconds: float
    total_elapsed_seconds: float
    estimated_saved_reference_renders: int
    estimated_saved_reference_descriptor_runs: int
    results: tuple[ImageGeoreferenceWithContextResult, ...]
    phase_logs: tuple[dict[str, object], ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class ReferenceContextBuilder:
    """Constrói `ReferenceContextBundle` renderizando e descrevendo a referência uma vez."""

    renderer: ReferenceRenderer
    detector: RootSIFTDetector = field(default_factory=RootSIFTDetector)
    feature_cache: ReferenceFeatureCache | None = None
    reference_asset: ReferenceAsset | None = None

    def build(
        self,
        bounds: Bounds,
        width: int,
        height: int,
        cancellation_token: CancellationToken | None = None,
    ) -> ReferenceContextBundle:
        token = cancellation_token or CancellationToken()
        started = time.perf_counter()
        logs: list[dict[str, object]] = []

        token.throw_if_cancelled("render_reference")
        render_started = time.perf_counter()
        rendered = self.renderer.render(bounds, width, height)
        logs.append(
            phase_log(
                "render_reference",
                "succeeded",
                elapsed_seconds=round(time.perf_counter() - render_started, 6),
                width=rendered.width,
                height=rendered.height,
                source_type=rendered.source_type,
            )
        )

        feature_key = self._feature_hash(bounds, width, height)
        features: FeatureSet | None = None
        cache_hit = False
        if self.feature_cache is not None:
            token.throw_if_cancelled("load_reference_descriptors")
            features = self.feature_cache.load(feature_key)
            cache_hit = features is not None

        if features is None:
            token.throw_if_cancelled("describe_reference")
            detect_started = time.perf_counter()
            features = self.detector.detect_and_compute(rendered.image)
            if self.feature_cache is not None:
                self.feature_cache.save(feature_key, features)
            logs.append(
                phase_log(
                    "describe_reference",
                    "succeeded",
                    elapsed_seconds=round(time.perf_counter() - detect_started, 6),
                    feature_count=features.count,
                    cache_hit=False,
                )
            )
        else:
            logs.append(
                phase_log(
                    "describe_reference",
                    "succeeded",
                    elapsed_seconds=0.0,
                    feature_count=features.count,
                    cache_hit=True,
                )
            )

        context_id = self._context_hash(bounds, width, height, feature_key)
        reference = self.reference_asset or ReferenceAsset(
            asset_id=f"reference-{context_id[:12]}",
            reference_type=_reference_type_from_source(rendered.source_type),
            uri=self.renderer.cache_key(),
            crs=rendered.crs,
            bounds=rendered.bounds,
            metadata=rendered.metadata,
        )
        context = ReferenceContext(
            context_id=context_id,
            reference=reference,
            rendered_image_uri=f"memory://rendered-reference/{context_id}",
            bounds=rendered.bounds,
            crs=rendered.crs,
            pixel_size_x=rendered.pixel_size_x,
            pixel_size_y=rendered.pixel_size_y,
            width=rendered.width,
            height=rendered.height,
            feature_count=features.count,
            descriptors_uri=(
                str(self.feature_cache.descriptors_path(feature_key))
                if self.feature_cache is not None
                else f"memory://descriptors/{context_id}"
            ),
            keypoints_uri=(
                str(self.feature_cache.keypoints_path(feature_key))
                if self.feature_cache is not None
                else f"memory://keypoints/{context_id}"
            ),
            metadata={
                "renderer_cache_key": self.renderer.cache_key(),
                "feature_cache_hit": cache_hit,
                "source_type": rendered.source_type,
            },
        )
        return ReferenceContextBundle(
            context=context,
            rendered_reference=rendered,
            reference_features=features,
            cache_hit=cache_hit,
            build_seconds=time.perf_counter() - started,
            phase_logs=tuple(logs),
        )

    def _context_hash(self, bounds: Bounds, width: int, height: int, feature_key: str) -> str:
        return _sha256_json(
            {
                "kind": "reference_context",
                "renderer": self.renderer.cache_key(),
                "bounds": [bounds.minx, bounds.miny, bounds.maxx, bounds.maxy, bounds.crs],
                "width": width,
                "height": height,
                "feature_key": feature_key,
            }
        )

    def _feature_hash(self, bounds: Bounds, width: int, height: int) -> str:
        return _sha256_json(
            {
                "kind": "reference_features",
                "renderer": self.renderer.cache_key(),
                "bounds": [bounds.minx, bounds.miny, bounds.maxx, bounds.maxy, bounds.crs],
                "width": width,
                "height": height,
                "detector": _detector_cache_payload(self.detector),
            }
        )


def georeference_image_with_context(
    image_id: str,
    image: NDArray[Any],
    context: ReferenceContextBundle,
    detector: RootSIFTDetector | None = None,
    matcher: FLANNMatcher | None = None,
    estimator: RansacHomographyEstimator | None = None,
    verifier: GeometricVerifier | None = None,
    cancellation_token: CancellationToken | None = None,
    perform_warp: bool = True,
    crop_output: bool = True,
) -> ImageGeoreferenceWithContextResult:
    """Georreferencia uma imagem reutilizando referência renderizada e descritores."""

    token = cancellation_token or CancellationToken()
    detector = detector or RootSIFTDetector()
    matcher = matcher or FLANNMatcher()
    estimator = estimator or RansacHomographyEstimator()
    verifier = verifier or GeometricVerifier()
    logs: list[dict[str, object]] = []
    started = time.perf_counter()

    try:
        token.throw_if_cancelled("describe_source")
        detect_started = time.perf_counter()
        source_features = detector.detect_and_compute(image)
        logs.append(
            phase_log(
                "describe_source",
                "succeeded",
                elapsed_seconds=round(time.perf_counter() - detect_started, 6),
                image_id=image_id,
                source_features=source_features.count,
                reused_reference_features=context.reference_features.count,
            )
        )

        token.throw_if_cancelled("match_with_reference_context")
        match_started = time.perf_counter()
        matches = matcher.match(source_features, context.reference_features)
        logs.append(
            phase_log(
                "match_with_reference_context",
                "succeeded",
                elapsed_seconds=round(time.perf_counter() - match_started, 6),
                image_id=image_id,
                matches=len(matches),
            )
        )

        token.throw_if_cancelled("estimate_homography")
        estimate_started = time.perf_counter()
        homography = estimator.estimate(source_features, context.reference_features, matches)
        logs.append(
            phase_log(
                "estimate_homography",
                homography.status.value,
                elapsed_seconds=round(time.perf_counter() - estimate_started, 6),
                image_id=image_id,
                inliers=homography.inlier_count,
                inlier_ratio=homography.inlier_ratio,
                rmse_px=homography.rmse_px,
            )
        )

        token.throw_if_cancelled("verify_geometry")
        verification = verifier.verify(homography)
        logs.append(
            phase_log(
                "verify_geometry",
                verification.status.value,
                image_id=image_id,
                accepted=verification.accepted,
                reasons="; ".join(verification.reasons),
            )
        )

        warped: NDArray[Any] | None = None
        cropped: NDArray[Any] | None = None
        status = ClassicalStatus.SUCCEEDED if verification.accepted else ClassicalStatus.FAILED
        if perform_warp and verification.accepted and homography.homography is not None:
            token.throw_if_cancelled("warp")
            warp_started = time.perf_counter()
            warped = warp_perspective(
                image,
                homography.homography,
                output_size=(context.rendered_reference.width, context.rendered_reference.height),
            )
            logs.append(
                phase_log(
                    "warp",
                    "succeeded",
                    elapsed_seconds=round(time.perf_counter() - warp_started, 6),
                    image_id=image_id,
                    width=context.rendered_reference.width,
                    height=context.rendered_reference.height,
                )
            )
            if crop_output:
                token.throw_if_cancelled("crop")
                crop_started = time.perf_counter()
                cropped = crop_valid_area(warped)
                logs.append(
                    phase_log(
                        "crop",
                        "succeeded",
                        elapsed_seconds=round(time.perf_counter() - crop_started, 6),
                        image_id=image_id,
                        width=int(cropped.shape[1]),
                        height=int(cropped.shape[0]),
                    )
                )

        return ImageGeoreferenceWithContextResult(
            image_id=image_id,
            status=status,
            verification=verification,
            homography=homography.homography,
            warped_image=warped,
            cropped_image=cropped,
            phase_logs=tuple(logs),
            elapsed_seconds=time.perf_counter() - started,
        )
    except OperationCancelledError as exc:
        logs.append(phase_log("cancel", "canceled", image_id=image_id, message=str(exc)))
        return ImageGeoreferenceWithContextResult(
            image_id=image_id,
            status=ClassicalStatus.FAILED,
            verification=VerificationResult(
                status=ClassicalStatus.FAILED,
                accepted=False,
                reasons=(str(exc),),
            ),
            homography=None,
            phase_logs=tuple(logs),
            elapsed_seconds=time.perf_counter() - started,
            error_message=str(exc),
        )


def batch_georeference_with_context(
    images: tuple[tuple[str, NDArray[Any]], ...],
    context: ReferenceContextBundle,
    detector: RootSIFTDetector | None = None,
    matcher: FLANNMatcher | None = None,
    estimator: RansacHomographyEstimator | None = None,
    verifier: GeometricVerifier | None = None,
    cancellation_token: CancellationToken | None = None,
    perform_warp: bool = True,
    crop_output: bool = True,
) -> BatchGeoreferenceReport:
    """Processa lote usando a mesma referência renderizada e descrita uma única vez."""

    token = cancellation_token or CancellationToken()
    started = time.perf_counter()
    results: list[ImageGeoreferenceWithContextResult] = []
    logs: list[dict[str, object]] = list(context.phase_logs)

    for image_id, image in images:
        try:
            token.throw_if_cancelled(f"start_image:{image_id}")
            result = georeference_image_with_context(
                image_id=image_id,
                image=image,
                context=context,
                detector=detector,
                matcher=matcher,
                estimator=estimator,
                verifier=verifier,
                cancellation_token=token,
                perform_warp=perform_warp,
                crop_output=crop_output,
            )
            results.append(result)
        except OperationCancelledError as exc:
            logs.append(phase_log("batch_cancel", "canceled", image_id=image_id, message=str(exc)))
            results.append(
                ImageGeoreferenceWithContextResult(
                    image_id=image_id,
                    status=ClassicalStatus.FAILED,
                    verification=VerificationResult(
                        status=ClassicalStatus.FAILED,
                        accepted=False,
                        reasons=(str(exc),),
                    ),
                    homography=None,
                    error_message=str(exc),
                )
            )
            break
        except Exception as exc:  # pragma: no cover - rota defensiva validada por teste com stub
            # Captura qualquer falha inesperada para não abortar o lote inteiro.
            # O tipo da exceção é incluído no log para distinguir bugs de erros de runtime.
            exc_type = type(exc).__name__
            message = f"Erro ao processar imagem {image_id} ({exc_type}): {exc}."
            logs.append(phase_log("image_error", "error", image_id=image_id, message=message))
            results.append(
                ImageGeoreferenceWithContextResult(
                    image_id=image_id,
                    status=ClassicalStatus.FAILED,
                    verification=VerificationResult(
                        status=ClassicalStatus.FAILED,
                        accepted=False,
                        reasons=(message,),
                    ),
                    homography=None,
                    phase_logs=(phase_log("image_error", "error", image_id=image_id),),
                    error_message=message,
                )
            )

    succeeded = sum(1 for item in results if item.status == ClassicalStatus.SUCCEEDED)
    errors = sum(
        1
        for item in results
        if item.error_message and "Erro ao processar" in item.error_message
    )
    canceled = sum(
        1
        for item in results
        if item.error_message and "cancelada" in item.error_message
    )
    failed = len(results) - succeeded - errors - canceled
    total = len(images)
    return BatchGeoreferenceReport(
        total_images=total,
        succeeded=succeeded,
        failed=failed,
        canceled=canceled,
        errors=errors,
        reference_render_count=1,
        reference_descriptor_count=0 if context.cache_hit else 1,
        reference_cache_hit=context.cache_hit,
        reference_build_seconds=context.build_seconds,
        total_elapsed_seconds=time.perf_counter() - started,
        estimated_saved_reference_renders=max(total - 1, 0),
        estimated_saved_reference_descriptor_runs=max(total - 1, 0),
        results=tuple(results),
        phase_logs=tuple(logs),
    )


def _detector_cache_payload(detector: RootSIFTDetector) -> dict[str, object]:
    return {
        "name": detector.__class__.__name__,
        "nfeatures": int(getattr(detector, "nfeatures", 4_000)),
        "contrast_threshold": float(getattr(detector, "contrast_threshold", 0.01)),
        "edge_threshold": float(getattr(detector, "edge_threshold", 10.0)),
        "sigma": float(getattr(detector, "sigma", 1.6)),
        "eps": float(getattr(detector, "eps", 1e-7)),
    }


def _sha256_json(payload: dict[str, object]) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _reference_type_from_source(source_type: str) -> ReferenceType:
    normalized = source_type.lower()
    if normalized == "mbtiles":
        return ReferenceType.MBTILES
    if normalized == "wms":
        return ReferenceType.WMS
    if normalized in {"cog", "raster"}:
        return ReferenceType.RASTER
    return ReferenceType.RASTER


def _try_delete(path: Path) -> None:
    """Remove arquivo silenciosamente, ignorando erros de I/O."""
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


__all__ = [
    "BatchGeoreferenceReport",
    "ImageGeoreferenceWithContextResult",
    "ReferenceContextBuilder",
    "ReferenceContextBundle",
    "ReferenceFeatureCache",
    "batch_georeference_with_context",
    "georeference_image_with_context",
]
