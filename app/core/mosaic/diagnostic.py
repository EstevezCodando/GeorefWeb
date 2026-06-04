from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

import cv2
import numpy as np
from numpy.typing import NDArray

from app.core.mosaic.types import (
    DistortionMetrics,
    MosaicConfig,
    MosaicImage,
    MosaicLayout,
    MosaicResult,
    PairDecision,
    PairMatch,
)


@dataclass(frozen=True, slots=True)
class DiagnosticMosaicBuilder:
    """Gera mosaico exploratório sem prometer georreferenciamento.

    A estratégia é conservadora: monta grafo de pares aceitos, escolhe uma âncora,
    estima layout global por árvore de maior confiança e só então faz warp/blend.
    """

    config: MosaicConfig = field(default_factory=MosaicConfig)

    def build(
        self,
        images: tuple[MosaicImage, ...],
        pairs: tuple[PairMatch, ...],
    ) -> MosaicResult:
        image_by_id = {image.image_id: image for image in images}
        if len(image_by_id) != len(images):
            return _rejected("duplicate_image_id", images, pairs, ())
        if len(images) < 2:
            return _rejected("at_least_two_images_required", images, pairs, ())

        decisions = tuple(self._decide_pair(pair, image_by_id) for pair in pairs)
        accepted = tuple(decision for decision in decisions if decision.status == "accepted")
        if not accepted:
            return _rejected("no_pair_passed_quality_thresholds", images, pairs, decisions)

        layout = _estimate_layout(images, accepted)
        if layout is None:
            return _rejected("accepted_graph_is_disconnected", images, pairs, decisions)

        canvas = _canvas_from_layout(images, layout)
        if canvas is None:
            return _rejected("invalid_canvas", images, pairs, decisions)
        min_x, min_y, width, height = canvas
        canvas_pixels = width * height
        if canvas_pixels > self.config.max_canvas_pixels:
            return _rejected("canvas_memory_limit_exceeded", images, pairs, decisions)

        mosaic = _blend_images(images, layout, min_x, min_y, width, height, self.config)
        before_max = max(_count_corners(image.image) for image in images)
        after = _count_corners(mosaic)
        return MosaicResult(
            accepted=True,
            status="diagnostic_mosaic_created",
            reason="mosaic_created_from_global_layout_with_controlled_warps",
            anchor_id=layout.anchor_id,
            decisions=decisions,
            layout=layout,
            mosaic_image=mosaic,
            source_image_count=len(images),
            accepted_edge_count=len(accepted),
            rejected_edge_count=len(decisions) - len(accepted),
            feature_count_before_max=before_max,
            feature_count_after=after,
            canvas_width_px=width,
            canvas_height_px=height,
        )

    def _decide_pair(
        self,
        pair: PairMatch,
        image_by_id: dict[str, MosaicImage],
    ) -> PairDecision:
        if pair.source_id not in image_by_id or pair.target_id not in image_by_id:
            return PairDecision(pair=pair, status="rejected", reason="unknown_image_id")
        if pair.homography.shape != (3, 3):
            return PairDecision(pair=pair, status="rejected", reason="invalid_homography_shape")
        if pair.confidence < self.config.min_confidence:
            return PairDecision(pair=pair, status="rejected", reason="low_confidence")
        if pair.inliers < self.config.min_inliers:
            return PairDecision(pair=pair, status="rejected", reason="too_few_inliers")
        if pair.rmse_px > self.config.max_rmse_px:
            return PairDecision(pair=pair, status="rejected", reason="high_rmse")
        if pair.overlap_ratio < self.config.min_overlap_ratio:
            return PairDecision(pair=pair, status="rejected", reason="low_overlap")
        if pair.repetitive_score > self.config.max_repetitive_score:
            return PairDecision(
                pair=pair,
                status="rejected",
                reason="repetitive_urban_false_positive_risk",
            )

        source = image_by_id[pair.source_id]
        distortion = evaluate_homography_distortion(pair.homography, source.width, source.height)
        reason = _distortion_rejection_reason(distortion, self.config)
        if reason is not None:
            return PairDecision(pair=pair, status="rejected", reason=reason, distortion=distortion)
        return PairDecision(
            pair=pair,
            status="accepted",
            reason="quality_and_distortion_ok",
            distortion=distortion,
        )


def evaluate_homography_distortion(
    homography: NDArray[np.float64],
    width: int,
    height: int,
) -> DistortionMetrics:
    corners = _corners(width, height)
    projected = _transform_points(corners, homography)
    edge_top = _distance(projected[0], projected[1])
    edge_bottom = _distance(projected[3], projected[2])
    edge_left = _distance(projected[0], projected[3])
    edge_right = _distance(projected[1], projected[2])
    scale_x = ((edge_top + edge_bottom) / 2.0) / max(float(width), 1.0)
    scale_y = ((edge_left + edge_right) / 2.0) / max(float(height), 1.0)
    top_vec = projected[1] - projected[0]
    left_vec = projected[3] - projected[0]
    denom = max(float(np.linalg.norm(top_vec) * np.linalg.norm(left_vec)), 1e-9)
    cosine = abs(float(np.dot(top_vec, left_vec) / denom))
    area = _polygon_area(projected)
    area_ratio = area / max(float(width * height), 1.0)
    xs = projected[:, 0]
    ys = projected[:, 1]
    out_width = max(1, int(np.ceil(float(xs.max() - xs.min()))))
    out_height = max(1, int(np.ceil(float(ys.max() - ys.min()))))
    try:
        condition_number = float(np.linalg.cond(homography[:2, :2]))
    except np.linalg.LinAlgError:
        condition_number = float("inf")
    return DistortionMetrics(
        scale_min=min(scale_x, scale_y),
        scale_max=max(scale_x, scale_y),
        shear_ratio=cosine,
        area_ratio=area_ratio,
        condition_number=condition_number,
        output_width_px=out_width,
        output_height_px=out_height,
        output_area_px=out_width * out_height,
    )


def write_mosaic_outputs(result: MosaicResult, output_dir: Path) -> tuple[Path, Path | None]:
    """Grava relatório JSON e PNG diagnóstico, quando o mosaico foi aceito."""

    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "mosaic_diagnostic_report.json"
    report_path.write_text(_json_dumps(result.to_json()), encoding="utf-8")
    if result.mosaic_image is None:
        return report_path, None
    image_path = output_dir / "diagnostic_mosaic.png"
    ok = cv2.imwrite(str(image_path), cast(cv2.typing.MatLike, result.mosaic_image))
    if not ok:
        raise RuntimeError(f"Não foi possível gravar mosaico diagnóstico: {image_path}")
    return report_path, image_path


def _json_dumps(payload: dict[str, Any]) -> str:
    import json

    return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)


def _rejected(
    reason: str,
    images: tuple[MosaicImage, ...],
    pairs: tuple[PairMatch, ...],
    decisions: tuple[PairDecision, ...],
) -> MosaicResult:
    if not decisions:
        decisions = tuple(
            PairDecision(pair=pair, status="rejected", reason="not_evaluated") for pair in pairs
        )
    return MosaicResult(
        accepted=False,
        status="diagnostic_mosaic_rejected",
        reason=reason,
        anchor_id=None,
        decisions=decisions,
        source_image_count=len(images),
        accepted_edge_count=sum(1 for decision in decisions if decision.status == "accepted"),
        rejected_edge_count=sum(1 for decision in decisions if decision.status == "rejected"),
        feature_count_before_max=max((_count_corners(image.image) for image in images), default=0),
        feature_count_after=0,
    )


def _distortion_rejection_reason(
    distortion: DistortionMetrics,
    config: MosaicConfig,
) -> str | None:
    if distortion.scale_min < config.min_scale or distortion.scale_max > config.max_scale:
        return "implausible_scale_change"
    if distortion.shear_ratio > config.max_shear_ratio:
        return "excessive_shear"
    if (
        distortion.area_ratio < config.min_area_ratio
        or distortion.area_ratio > config.max_area_ratio
    ):
        return "implausible_area_change"
    if distortion.condition_number > config.max_condition_number:
        return "ill_conditioned_homography"
    return None


def _estimate_layout(
    images: tuple[MosaicImage, ...],
    accepted: tuple[PairDecision, ...],
) -> MosaicLayout | None:
    ids = {image.image_id for image in images}
    weighted_degree: dict[str, float] = {image_id: 0.0 for image_id in ids}
    adjacency: dict[str, list[PairDecision]] = defaultdict(list)
    for decision in accepted:
        pair = decision.pair
        weighted_degree[pair.source_id] += pair.confidence
        weighted_degree[pair.target_id] += pair.confidence
        adjacency[pair.source_id].append(decision)
        adjacency[pair.target_id].append(decision)

    anchor_id = max(weighted_degree, key=lambda image_id: (weighted_degree[image_id], image_id))
    transforms: dict[str, NDArray[np.float64]] = {anchor_id: np.eye(3, dtype=np.float64)}
    selected: list[PairDecision] = []
    queue: deque[str] = deque([anchor_id])

    while queue:
        current = queue.popleft()
        current_transform = transforms[current]
        for decision in sorted(
            adjacency[current],
            key=lambda item: item.pair.confidence,
            reverse=True,
        ):
            pair = decision.pair
            if pair.source_id == current:
                other = pair.target_id
                if other in transforms:
                    continue
                try:
                    other_transform = current_transform @ np.linalg.inv(pair.homography)
                except np.linalg.LinAlgError:
                    continue
            else:
                other = pair.source_id
                if other in transforms:
                    continue
                other_transform = current_transform @ pair.homography
            transforms[other] = _normalize_homography(other_transform)
            selected.append(decision)
            queue.append(other)

    if set(transforms) != ids:
        return None
    return MosaicLayout(
        anchor_id=anchor_id,
        transforms_to_anchor=transforms,
        selected_edges=tuple(selected),
    )


def _canvas_from_layout(
    images: tuple[MosaicImage, ...],
    layout: MosaicLayout,
) -> tuple[float, float, int, int] | None:
    all_points: list[NDArray[np.float64]] = []
    for image in images:
        transform = layout.transforms_to_anchor.get(image.image_id)
        if transform is None:
            return None
        all_points.append(_transform_points(_corners(image.width, image.height), transform))
    points = np.vstack(all_points)
    min_x = float(np.floor(points[:, 0].min()))
    min_y = float(np.floor(points[:, 1].min()))
    max_x = float(np.ceil(points[:, 0].max()))
    max_y = float(np.ceil(points[:, 1].max()))
    width = max(1, int(max_x - min_x))
    height = max(1, int(max_y - min_y))
    return min_x, min_y, width, height


def _blend_images(
    images: tuple[MosaicImage, ...],
    layout: MosaicLayout,
    min_x: float,
    min_y: float,
    width: int,
    height: int,
    config: MosaicConfig,
) -> NDArray[np.uint8]:
    accumulator = np.zeros((height, width, 3), dtype=np.float32)
    weights = np.zeros((height, width, 1), dtype=np.float32)
    shift = np.array([[1.0, 0.0, -min_x], [0.0, 1.0, -min_y], [0.0, 0.0, 1.0]], dtype=np.float64)

    for image in images:
        transform = shift @ layout.transforms_to_anchor[image.image_id]
        normalized = _ensure_rgb(image.image)
        warped = cv2.warpPerspective(
            cast(cv2.typing.MatLike, normalized),
            cast(cv2.typing.MatLike, transform),
            (width, height),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(0.0, 0.0, 0.0, 0.0),
        )
        if not isinstance(warped, np.ndarray):
            raise TypeError("cv2.warpPerspective retornou tipo inesperado")
        mask_source = np.ones((image.height, image.width), dtype=np.uint8) * 255
        mask = cv2.warpPerspective(
            cast(cv2.typing.MatLike, mask_source),
            cast(cv2.typing.MatLike, transform),
            (width, height),
            flags=cv2.INTER_NEAREST,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(0.0,),
        )
        if not isinstance(mask, np.ndarray):
            raise TypeError("cv2.warpPerspective retornou máscara inesperada")
        weight = _feather_mask(mask.astype(np.uint8), config.feather_radius_px)
        accumulator += warped.astype(np.float32) * weight[:, :, None]
        weights += weight[:, :, None]

    safe_weights = np.maximum(weights, 1e-6)
    blended = accumulator / safe_weights
    return cast(NDArray[np.uint8], np.clip(blended, 0, 255).astype(np.uint8))


def _ensure_rgb(image: NDArray[np.uint8]) -> NDArray[np.uint8]:
    if image.ndim == 2:
        return np.dstack((image, image, image)).astype(np.uint8)
    if image.ndim == 3 and image.shape[2] == 3:
        return image.astype(np.uint8)
    if image.ndim == 3 and image.shape[2] == 4:
        return image[:, :, :3].astype(np.uint8)
    raise ValueError(f"Formato de imagem não suportado para mosaico: {image.shape}")


def _feather_mask(mask: NDArray[np.uint8], radius: int) -> NDArray[np.float32]:
    binary = (mask > 0).astype(np.uint8)
    if radius <= 0:
        return binary.astype(np.float32)
    distance = cv2.distanceTransform(binary, cv2.DIST_L2, 3)
    if not isinstance(distance, np.ndarray):
        raise TypeError("cv2.distanceTransform retornou tipo inesperado")
    weight = np.minimum(distance / float(max(radius, 1)), 1.0)
    return cast(NDArray[np.float32], weight.astype(np.float32))


def _count_corners(image: NDArray[np.uint8]) -> int:
    gray = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    corners = cv2.goodFeaturesToTrack(
        cast(cv2.typing.MatLike, gray),
        maxCorners=1000,
        qualityLevel=0.01,
        minDistance=5,
    )
    return 0 if corners is None else len(corners)


def _corners(width: int, height: int) -> NDArray[np.float64]:
    return np.array(
        [
            [0.0, 0.0],
            [float(width), 0.0],
            [float(width), float(height)],
            [0.0, float(height)],
        ],
        dtype=np.float64,
    )


def _transform_points(
    points: NDArray[np.float64],
    homography: NDArray[np.float64],
) -> NDArray[np.float64]:
    homogeneous = np.hstack((points, np.ones((points.shape[0], 1), dtype=np.float64)))
    projected = homogeneous @ homography.T
    denom = np.maximum(np.abs(projected[:, 2:3]), 1e-9)
    transformed: NDArray[np.float64] = projected[:, :2] / denom
    return transformed


def _distance(left: NDArray[np.float64], right: NDArray[np.float64]) -> float:
    return float(np.linalg.norm(left - right))


def _polygon_area(points: NDArray[np.float64]) -> float:
    x = points[:, 0]
    y = points[:, 1]
    return abs(float(0.5 * (np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))))


def _normalize_homography(matrix: NDArray[np.float64]) -> NDArray[np.float64]:
    denominator = float(matrix[2, 2])
    if abs(denominator) < 1e-9:
        return matrix.astype(np.float64)
    return (matrix / denominator).astype(np.float64)


__all__ = [
    "DiagnosticMosaicBuilder",
    "evaluate_homography_distortion",
    "write_mosaic_outputs",
]
