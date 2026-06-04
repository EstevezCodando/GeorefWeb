from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, cast

import cv2
import numpy as np
from numpy.typing import NDArray

from app.core.cv.types import BoolArray, ClassicalStatus, FloatArray

Float64Array = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class StrongVerificationConfig:
    """Parâmetros conservadores do verificador geométrico forte."""

    min_matches: int = 8
    min_inliers: int = 24
    min_inlier_ratio: float = 0.35
    max_rmse_px: float = 4.0
    max_p95_px: float = 8.0
    max_leave_one_out_rmse_px: float = 6.0
    min_quadrants_covered: int = 3
    min_convex_hull_area_ratio: float = 0.18
    max_edge_concentration_score: float = 0.65
    edge_margin_ratio: float = 0.12
    max_condition_number: float = 1_000.0
    min_projected_area_ratio: float = 0.05
    max_projected_area_ratio: float = 20.0
    min_scale: float = 0.05
    max_scale: float = 20.0
    max_shear_cosine: float = 0.95
    allow_reflection: bool = False
    reprojection_threshold_px: float = 4.0
    confidence: float = 0.999
    max_iterations: int = 10_000


@dataclass(frozen=True, slots=True)
class StrongVerificationMetrics:
    method: str
    raw_match_count: int
    inlier_count: int
    inlier_ratio: float
    rmse_px: float | None = None
    median_error_px: float | None = None
    p95_error_px: float | None = None
    leave_one_out_rmse_px: float | None = None
    quadrants_covered: int = 0
    convex_hull_area_ratio: float = 0.0
    edge_concentration_score: float = 0.0
    condition_number: float | None = None
    determinant: float | None = None
    projected_area_ratio: float | None = None
    scale_min: float | None = None
    scale_max: float | None = None
    shear_cosine: float | None = None

    def to_json(self) -> dict[str, object]:
        return {
            "method": self.method,
            "raw_match_count": self.raw_match_count,
            "inlier_count": self.inlier_count,
            "inlier_ratio": self.inlier_ratio,
            "rmse_px": self.rmse_px,
            "median_error_px": self.median_error_px,
            "p95_error_px": self.p95_error_px,
            "leave_one_out_rmse_px": self.leave_one_out_rmse_px,
            "quadrants_covered": self.quadrants_covered,
            "convex_hull_area_ratio": self.convex_hull_area_ratio,
            "edge_concentration_score": self.edge_concentration_score,
            "condition_number": self.condition_number,
            "determinant": self.determinant,
            "projected_area_ratio": self.projected_area_ratio,
            "scale_min": self.scale_min,
            "scale_max": self.scale_max,
            "shear_cosine": self.shear_cosine,
        }


@dataclass(frozen=True, slots=True)
class StrongVerificationResult:
    status: ClassicalStatus
    accepted: bool
    reasons: tuple[str, ...] = field(default_factory=tuple)
    metrics: StrongVerificationMetrics | None = None
    homography: FloatArray | None = None
    inlier_mask: BoolArray | None = None

    def to_json(self) -> dict[str, object]:
        return {
            "status": self.status.value,
            "accepted": self.accepted,
            "reasons": list(self.reasons),
            "metrics": None if self.metrics is None else self.metrics.to_json(),
        }


@dataclass(frozen=True, slots=True)
class StrongGeometricVerifier:
    """Verificador conservador para reduzir falsos positivos.

    O verificador estima homografia com USAC/MAGSAC++ quando o OpenCV disponível
    expõe o método. Em seguida aplica critérios espaciais e numéricos que vão
    além de inliers/RMSE: quadrantes, convex hull, concentração em bordas,
    condicionamento, leave-one-out e plausibilidade da transformação.
    """

    config: StrongVerificationConfig = field(default_factory=StrongVerificationConfig)

    def verify_points(
        self,
        source_xy: Float64Array,
        target_xy: Float64Array,
        *,
        image_width: int,
        image_height: int,
    ) -> StrongVerificationResult:
        source = _as_points(source_xy)
        target = _as_points(target_xy)
        if source.shape != target.shape:
            return _failed("source_target_shape_mismatch", source.shape[0])
        if source.shape[0] < self.config.min_matches:
            return _failed("too_few_matches", source.shape[0])

        method_name, method_flag = _homography_method()
        find_homography = cast(Any, cv2.findHomography)
        homography_raw, mask_raw = cast(
            tuple[object | None, object | None],
            find_homography(
                source.astype(np.float32),
                target.astype(np.float32),
                method_flag,
                ransacReprojThreshold=self.config.reprojection_threshold_px,
                maxIters=self.config.max_iterations,
                confidence=self.config.confidence,
            ),
        )
        if homography_raw is None or mask_raw is None:
            return _failed("homography_estimation_failed", source.shape[0], method_name)

        homography64 = np.asarray(homography_raw, dtype=np.float64)
        if homography64.shape != (3, 3) or not np.all(np.isfinite(homography64)):
            return _failed("invalid_homography", source.shape[0], method_name)

        mask = np.asarray(mask_raw).ravel().astype(bool)
        if mask.shape[0] != source.shape[0]:
            return _failed("invalid_inlier_mask", source.shape[0], method_name)

        metrics = _compute_metrics(
            method_name,
            source,
            target,
            mask,
            homography64,
            image_width=image_width,
            image_height=image_height,
        )
        reasons, review_reasons = _evaluate_metrics(metrics, self.config)
        homography = cast(FloatArray, homography64.astype(np.float32))
        inlier_mask = cast(BoolArray, mask.astype(bool))

        if reasons:
            return StrongVerificationResult(
                status=ClassicalStatus.FAILED,
                accepted=False,
                reasons=tuple(reasons),
                metrics=metrics,
                homography=homography,
                inlier_mask=inlier_mask,
            )
        if review_reasons:
            return StrongVerificationResult(
                status=ClassicalStatus.NEEDS_REVIEW,
                accepted=False,
                reasons=tuple(review_reasons),
                metrics=metrics,
                homography=homography,
                inlier_mask=inlier_mask,
            )
        return StrongVerificationResult(
            status=ClassicalStatus.SUCCEEDED,
            accepted=True,
            reasons=(),
            metrics=metrics,
            homography=homography,
            inlier_mask=inlier_mask,
        )


def _homography_method() -> tuple[str, int]:
    usac_magsac = getattr(cv2, "USAC_MAGSAC", None)
    if isinstance(usac_magsac, int):
        return "USAC_MAGSAC", usac_magsac
    usac_default = getattr(cv2, "USAC_DEFAULT", None)
    if isinstance(usac_default, int):
        return "USAC_DEFAULT", usac_default
    return "RANSAC", int(cv2.RANSAC)


def _as_points(points: Float64Array) -> Float64Array:
    array = np.asarray(points, dtype=np.float64)
    if array.ndim != 2 or array.shape[1] != 2:
        raise ValueError(f"Pontos devem ter shape (N, 2), recebido {array.shape}.")
    return array


def _failed(reason: str, raw_count: int, method: str = "not_estimated") -> StrongVerificationResult:
    metrics = StrongVerificationMetrics(
        method=method,
        raw_match_count=raw_count,
        inlier_count=0,
        inlier_ratio=0.0,
    )
    return StrongVerificationResult(
        status=ClassicalStatus.FAILED,
        accepted=False,
        reasons=(reason,),
        metrics=metrics,
    )


def _compute_metrics(
    method: str,
    source: Float64Array,
    target: Float64Array,
    mask: NDArray[np.bool_],
    homography: Float64Array,
    *,
    image_width: int,
    image_height: int,
) -> StrongVerificationMetrics:
    inlier_count = int(np.count_nonzero(mask))
    raw_count = int(source.shape[0])
    inlier_ratio = inlier_count / raw_count if raw_count else 0.0
    errors = _reprojection_errors(source, target, homography)
    inlier_errors = errors[mask]
    rmse = _rmse(inlier_errors) if inlier_count else None
    median = float(np.median(inlier_errors)) if inlier_count else None
    p95 = float(np.percentile(inlier_errors, 95)) if inlier_count else None
    inlier_source = source[mask]
    quadrants = _quadrants_covered(
        inlier_source, image_width=image_width, image_height=image_height
    )
    hull_ratio = _convex_hull_area_ratio(
        inlier_source, image_width=image_width, image_height=image_height
    )
    edge_score = _edge_concentration_score(
        inlier_source, image_width=image_width, image_height=image_height
    )
    loo = _leave_one_out_rmse(source, target, mask)
    condition_number, determinant = _matrix_condition_and_det(homography)
    projected_area_ratio, scale_min, scale_max, shear = _projection_plausibility(
        homography,
        image_width=image_width,
        image_height=image_height,
    )
    return StrongVerificationMetrics(
        method=method,
        raw_match_count=raw_count,
        inlier_count=inlier_count,
        inlier_ratio=float(inlier_ratio),
        rmse_px=rmse,
        median_error_px=median,
        p95_error_px=p95,
        leave_one_out_rmse_px=loo,
        quadrants_covered=quadrants,
        convex_hull_area_ratio=hull_ratio,
        edge_concentration_score=edge_score,
        condition_number=condition_number,
        determinant=determinant,
        projected_area_ratio=projected_area_ratio,
        scale_min=scale_min,
        scale_max=scale_max,
        shear_cosine=shear,
    )


def _evaluate_metrics(
    metrics: StrongVerificationMetrics,
    config: StrongVerificationConfig,
) -> tuple[list[str], list[str]]:
    failed: list[str] = []
    review: list[str] = []
    if metrics.inlier_count < config.min_inliers:
        failed.append("too_few_inliers")
    if metrics.inlier_ratio < config.min_inlier_ratio:
        failed.append("low_inlier_ratio")
    if metrics.rmse_px is None or metrics.rmse_px > config.max_rmse_px:
        failed.append("high_rmse")
    if metrics.p95_error_px is None or metrics.p95_error_px > config.max_p95_px:
        failed.append("high_p95_error")
    if (
        metrics.leave_one_out_rmse_px is None
        or metrics.leave_one_out_rmse_px > config.max_leave_one_out_rmse_px
    ):
        failed.append("high_leave_one_out_rmse")
    if metrics.condition_number is None or metrics.condition_number > config.max_condition_number:
        failed.append("ill_conditioned_homography")
    if metrics.determinant is None or abs(metrics.determinant) < 1e-9:
        failed.append("degenerate_homography")
    elif metrics.determinant < 0 and not config.allow_reflection:
        failed.append("implausible_reflection_or_axis_flip")
    if metrics.projected_area_ratio is None or not (
        config.min_projected_area_ratio
        <= metrics.projected_area_ratio
        <= config.max_projected_area_ratio
    ):
        failed.append("implausible_projected_area")
    if metrics.scale_min is None or metrics.scale_min < config.min_scale:
        failed.append("implausible_min_scale")
    if metrics.scale_max is None or metrics.scale_max > config.max_scale:
        failed.append("implausible_max_scale")
    if metrics.shear_cosine is None or metrics.shear_cosine > config.max_shear_cosine:
        failed.append("excessive_shear")
    if metrics.quadrants_covered < config.min_quadrants_covered:
        review.append("too_few_quadrants_covered")
    if metrics.convex_hull_area_ratio < config.min_convex_hull_area_ratio:
        review.append("low_convex_hull_area_ratio")
    if metrics.edge_concentration_score > config.max_edge_concentration_score:
        review.append("high_edge_concentration_score")
    return failed, review


def _reprojection_errors(
    source: Float64Array,
    target: Float64Array,
    homography: Float64Array,
) -> Float64Array:
    projected = _transform_points(source, homography)
    return cast(Float64Array, np.linalg.norm(projected - target, axis=1).astype(np.float64))


def _rmse(errors: Float64Array) -> float:
    return float(np.sqrt(np.mean(np.square(errors))))


def _quadrants_covered(points: Float64Array, *, image_width: int, image_height: int) -> int:
    if points.size == 0:
        return 0
    mid_x = float(image_width) / 2.0
    mid_y = float(image_height) / 2.0
    quadrants: set[tuple[int, int]] = set()
    for x, y in points:
        quadrants.add((0 if x < mid_x else 1, 0 if y < mid_y else 1))
    return len(quadrants)


def _convex_hull_area_ratio(points: Float64Array, *, image_width: int, image_height: int) -> float:
    if points.shape[0] < 3:
        return 0.0
    hull = cv2.convexHull(points.astype(np.float32))
    area = float(cv2.contourArea(hull))
    return area / max(float(image_width * image_height), 1.0)


def _edge_concentration_score(
    points: Float64Array,
    *,
    image_width: int,
    image_height: int,
    margin_ratio: float = 0.12,
) -> float:
    if points.size == 0:
        return 1.0
    margin_x = max(1.0, float(image_width) * margin_ratio)
    margin_y = max(1.0, float(image_height) * margin_ratio)
    near_edge = (
        (points[:, 0] <= margin_x)
        | (points[:, 0] >= float(image_width) - margin_x)
        | (points[:, 1] <= margin_y)
        | (points[:, 1] >= float(image_height) - margin_y)
    )
    return float(np.count_nonzero(near_edge) / points.shape[0])


def _leave_one_out_rmse(
    source: Float64Array,
    target: Float64Array,
    mask: NDArray[np.bool_],
) -> float | None:
    inlier_source = source[mask]
    inlier_target = target[mask]
    count = int(inlier_source.shape[0])
    if count < 5:
        return None
    errors: list[float] = []
    find_homography = cast(Any, cv2.findHomography)
    for index in range(count):
        keep = np.ones(count, dtype=bool)
        keep[index] = False
        if np.count_nonzero(keep) < 4:
            continue
        homography_raw, _ = cast(
            tuple[object | None, object | None],
            find_homography(
                inlier_source[keep].astype(np.float32),
                inlier_target[keep].astype(np.float32),
                0,
            ),
        )
        if homography_raw is None:
            return None
        homography = np.asarray(homography_raw, dtype=np.float64)
        predicted = _transform_points(inlier_source[index : index + 1], homography)
        errors.append(float(np.linalg.norm(predicted[0] - inlier_target[index])))
    if not errors:
        return None
    return _rmse(np.asarray(errors, dtype=np.float64))


def _matrix_condition_and_det(homography: Float64Array) -> tuple[float | None, float | None]:
    linear = homography[:2, :2]
    try:
        condition = float(np.linalg.cond(linear))
        determinant = float(np.linalg.det(linear))
    except np.linalg.LinAlgError:
        return None, None
    return condition, determinant


def _projection_plausibility(
    homography: Float64Array,
    *,
    image_width: int,
    image_height: int,
) -> tuple[float | None, float | None, float | None, float | None]:
    corners = np.array(
        [
            [0.0, 0.0],
            [float(image_width), 0.0],
            [float(image_width), float(image_height)],
            [0.0, float(image_height)],
        ],
        dtype=np.float64,
    )
    projected = _transform_points(corners, homography)
    if not np.all(np.isfinite(projected)):
        return None, None, None, None
    top = _distance(projected[0], projected[1])
    bottom = _distance(projected[3], projected[2])
    left = _distance(projected[0], projected[3])
    right = _distance(projected[1], projected[2])
    scale_x = ((top + bottom) / 2.0) / max(float(image_width), 1.0)
    scale_y = ((left + right) / 2.0) / max(float(image_height), 1.0)
    area_ratio = _polygon_area(projected) / max(float(image_width * image_height), 1.0)
    top_vec = projected[1] - projected[0]
    left_vec = projected[3] - projected[0]
    denom = max(float(np.linalg.norm(top_vec) * np.linalg.norm(left_vec)), 1e-9)
    shear = abs(float(np.dot(top_vec, left_vec) / denom))
    return area_ratio, min(scale_x, scale_y), max(scale_x, scale_y), shear


def _transform_points(points: Float64Array, homography: Float64Array) -> Float64Array:
    homogeneous = np.hstack((points, np.ones((points.shape[0], 1), dtype=np.float64)))
    projected = homogeneous @ homography.T
    denom = np.maximum(np.abs(projected[:, 2:3]), 1e-9)
    transformed = projected[:, :2] / denom
    return np.asarray(transformed, dtype=np.float64)


def _distance(left: Float64Array, right: Float64Array) -> float:
    return float(np.linalg.norm(left - right))


def _polygon_area(points: Float64Array) -> float:
    x = points[:, 0]
    y = points[:, 1]
    return abs(float(0.5 * (np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))))


__all__ = [
    "StrongGeometricVerifier",
    "StrongVerificationConfig",
    "StrongVerificationMetrics",
    "StrongVerificationResult",
]
