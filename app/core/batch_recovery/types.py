from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Protocol, cast

JsonObject = dict[str, Any]


class RecoveryStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    NEEDS_REVIEW = "needs_review"
    CANCELED = "canceled"
    SKIPPED = "skipped"


class RecoveryOrigin(StrEnum):
    PRIMARY_REFERENCE = "georeferenced_primary_reference"
    AI_ASSISTED = "georeferenced_ai_assisted"
    BATCH_PROPAGATION = "georeferenced_batch_propagation"
    NEEDS_REVIEW = "needs_review"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class BatchRecoveryConfig:
    enabled_by_default: bool = False
    max_iterations: int = 2
    max_seed_candidates_per_failed_image: int = 10
    max_total_pair_attempts: int = 500
    max_gpu_seconds: float = 0.0
    max_wall_time_minutes: float = 30.0
    allow_recovered_as_seed: bool = False
    require_two_seed_agreement_for_auto_accept: bool = False
    seed_quality_threshold: float = 0.85
    recovered_seed_quality_threshold: float = 0.92
    stricter_min_inliers: int = 24
    stricter_min_inlier_ratio: float = 0.35
    stricter_min_quadrants_covered: int = 3
    stricter_min_convex_hull_area_ratio: float = 0.18
    stricter_max_rmse_px: float = 4.0
    stricter_max_p95_px: float = 8.0

    def to_json(self) -> JsonObject:
        return {
            "enabled_by_default": self.enabled_by_default,
            "max_iterations": self.max_iterations,
            "max_seed_candidates_per_failed_image": self.max_seed_candidates_per_failed_image,
            "max_total_pair_attempts": self.max_total_pair_attempts,
            "max_gpu_seconds": self.max_gpu_seconds,
            "max_wall_time_minutes": self.max_wall_time_minutes,
            "allow_recovered_as_seed": self.allow_recovered_as_seed,
            "require_two_seed_agreement_for_auto_accept": (
                self.require_two_seed_agreement_for_auto_accept
            ),
            "seed_quality_threshold": self.seed_quality_threshold,
            "recovered_seed_quality_threshold": self.recovered_seed_quality_threshold,
            "stricter_validation": {
                "min_inliers": self.stricter_min_inliers,
                "min_inlier_ratio": self.stricter_min_inlier_ratio,
                "min_quadrants_covered": self.stricter_min_quadrants_covered,
                "min_convex_hull_area_ratio": self.stricter_min_convex_hull_area_ratio,
                "max_rmse_px": self.stricter_max_rmse_px,
                "max_p95_px": self.stricter_max_p95_px,
            },
        }


@dataclass(frozen=True, slots=True)
class BatchImageResult:
    image_id: str
    status: RecoveryStatus
    georeference_origin: RecoveryOrigin
    quality_score: float
    rmse_px: float | None = None
    p95_px: float | None = None
    inliers: int = 0
    inlier_ratio: float = 0.0
    quadrants_covered: int = 0
    convex_hull_area_ratio: float = 0.0
    bbox: tuple[float, float, float, float] | None = None
    crs: str = "EPSG:4326"
    output_cog_uri: str | None = None
    local_features_uri: str | None = None
    thumbnail_uri: str | None = None
    global_embedding: tuple[float, ...] = field(default_factory=tuple)
    sequence_index: int | None = None
    eligible_as_seed: bool | None = None

    def to_json(self) -> JsonObject:
        return {
            "image_id": self.image_id,
            "status": self.status.value,
            "georeference_origin": self.georeference_origin.value,
            "quality_score": self.quality_score,
            "rmse_px": self.rmse_px,
            "p95_px": self.p95_px,
            "inliers": self.inliers,
            "inlier_ratio": self.inlier_ratio,
            "quadrants_covered": self.quadrants_covered,
            "convex_hull_area_ratio": self.convex_hull_area_ratio,
            "bbox": self.bbox,
            "crs": self.crs,
            "output_cog_uri": self.output_cog_uri,
            "local_features_uri": self.local_features_uri,
            "thumbnail_uri": self.thumbnail_uri,
            "global_embedding": list(self.global_embedding),
            "sequence_index": self.sequence_index,
            "eligible_as_seed": self.eligible_as_seed,
        }


@dataclass(frozen=True, slots=True)
class ReferenceSeed:
    image_id: str
    output_cog_uri: str
    bbox: tuple[float, float, float, float] | None
    crs: str
    quality_score: float
    georeference_origin: RecoveryOrigin
    rmse_px: float
    p95_px: float
    inliers: int
    inlier_ratio: float
    quadrants_covered: int
    convex_hull_area_ratio: float
    local_features_uri: str | None = None
    thumbnail_uri: str | None = None
    global_embedding: tuple[float, ...] = field(default_factory=tuple)
    recovered_seed: bool = False

    def to_json(self) -> JsonObject:
        return {
            "image_id": self.image_id,
            "output_cog_uri": self.output_cog_uri,
            "bbox": self.bbox,
            "crs": self.crs,
            "quality_score": self.quality_score,
            "georeference_origin": self.georeference_origin.value,
            "rmse_px": self.rmse_px,
            "p95_px": self.p95_px,
            "inliers": self.inliers,
            "inlier_ratio": self.inlier_ratio,
            "quadrants_covered": self.quadrants_covered,
            "convex_hull_area_ratio": self.convex_hull_area_ratio,
            "local_features_uri": self.local_features_uri,
            "thumbnail_uri": self.thumbnail_uri,
            "global_embedding": list(self.global_embedding),
            "recovered_seed": self.recovered_seed,
        }


@dataclass(frozen=True, slots=True)
class FailedImageCandidate:
    image_id: str
    status: RecoveryStatus
    sequence_index: int | None = None
    thumbnail_uri: str | None = None
    global_embedding: tuple[float, ...] = field(default_factory=tuple)
    local_features_uri: str | None = None
    expected_seed_ids: tuple[str, ...] = field(default_factory=tuple)

    def to_json(self) -> JsonObject:
        return {
            "image_id": self.image_id,
            "status": self.status.value,
            "sequence_index": self.sequence_index,
            "thumbnail_uri": self.thumbnail_uri,
            "global_embedding": list(self.global_embedding),
            "local_features_uri": self.local_features_uri,
            "expected_seed_ids": list(self.expected_seed_ids),
        }


@dataclass(frozen=True, slots=True)
class RecoveryAttempt:
    failed_image_id: str
    seed_image_id: str
    candidate_rank: int
    matcher_used: str
    raw_matches: int
    inliers: int
    inlier_ratio: float
    rmse_px: float | None
    p95_px: float | None
    quadrants_covered: int
    convex_hull_area_ratio: float
    accepted: bool
    status: RecoveryStatus
    rejection_reason: str | None = None
    cost_tier: str = "cheap"
    elapsed_seconds: float = 0.0

    def to_json(self) -> JsonObject:
        return {
            "failed_image_id": self.failed_image_id,
            "seed_image_id": self.seed_image_id,
            "candidate_rank": self.candidate_rank,
            "matcher_used": self.matcher_used,
            "raw_matches": self.raw_matches,
            "inliers": self.inliers,
            "inlier_ratio": self.inlier_ratio,
            "rmse_px": self.rmse_px,
            "p95_px": self.p95_px,
            "quadrants_covered": self.quadrants_covered,
            "convex_hull_area_ratio": self.convex_hull_area_ratio,
            "accepted": self.accepted,
            "status": self.status.value,
            "rejection_reason": self.rejection_reason,
            "cost_tier": self.cost_tier,
            "elapsed_seconds": self.elapsed_seconds,
        }


@dataclass(frozen=True, slots=True)
class RecoveryGraphEdge:
    source_seed_id: str
    target_image_id: str
    status: RecoveryStatus
    accepted: bool
    matcher_used: str
    quality_score: float
    reason: str | None = None

    def to_json(self) -> JsonObject:
        return {
            "source_seed_id": self.source_seed_id,
            "target_image_id": self.target_image_id,
            "status": self.status.value,
            "accepted": self.accepted,
            "matcher_used": self.matcher_used,
            "quality_score": self.quality_score,
            "reason": self.reason,
        }


@dataclass(frozen=True, slots=True)
class RecoveryGraph:
    nodes: tuple[str, ...]
    edges: tuple[RecoveryGraphEdge, ...]

    def to_json(self) -> JsonObject:
        return {
            "nodes": list(self.nodes),
            "edges": [edge.to_json() for edge in self.edges],
        }


@dataclass(frozen=True, slots=True)
class BatchRecoveryReport:
    original_job_id: str
    recovery_job_id: str
    original_report_checksum: str
    config: BatchRecoveryConfig
    seeds: tuple[ReferenceSeed, ...]
    failed_candidates: tuple[FailedImageCandidate, ...]
    attempts: tuple[RecoveryAttempt, ...]
    recovered: tuple[BatchImageResult, ...]
    still_failed: tuple[str, ...]
    needs_review: tuple[str, ...]
    graph: RecoveryGraph
    initial_report_immutable: bool = True
    total_pair_attempts: int = 0
    max_total_pair_attempts_respected: bool = True
    georeference_origin: RecoveryOrigin = RecoveryOrigin.BATCH_PROPAGATION

    def to_json(self) -> JsonObject:
        return {
            "original_job_id": self.original_job_id,
            "recovery_job_id": self.recovery_job_id,
            "original_report_checksum": self.original_report_checksum,
            "config": self.config.to_json(),
            "seeds": [seed.to_json() for seed in self.seeds],
            "failed_candidates": [candidate.to_json() for candidate in self.failed_candidates],
            "attempts": [attempt.to_json() for attempt in self.attempts],
            "recovered": [item.to_json() for item in self.recovered],
            "still_failed": list(self.still_failed),
            "needs_review": list(self.needs_review),
            "graph": self.graph.to_json(),
            "initial_report_immutable": self.initial_report_immutable,
            "total_pair_attempts": self.total_pair_attempts,
            "max_total_pair_attempts_respected": self.max_total_pair_attempts_respected,
            "georeference_origin": self.georeference_origin.value,
        }

    def to_markdown(self) -> str:
        lines = [
            "# Relatório de recuperação por propagação do lote",
            "",
            f"Job original: `{self.original_job_id}`",
            f"Job derivado: `{self.recovery_job_id}`",
            f"Checksum do relatório inicial: `{self.original_report_checksum}`",
            "",
            "## Resumo",
            "",
            f"- Sementes elegíveis: {len(self.seeds)}",
            f"- Imagens alvo: {len(self.failed_candidates)}",
            f"- Recuperadas: {len(self.recovered)}",
            f"- Ainda falhas: {len(self.still_failed)}",
            f"- Precisam revisão: {len(self.needs_review)}",
            f"- Tentativas executadas: {self.total_pair_attempts}",
            f"- Origem dos resultados: `{self.georeference_origin.value}`",
            "",
            "## Tentativas",
            "",
        ]
        for attempt in self.attempts:
            lines.append(
                f"- `{attempt.failed_image_id}` ← `{attempt.seed_image_id}`: "
                f"{attempt.status.value}; inliers={attempt.inliers}; "
                f"rmse={attempt.rmse_px}; motivo={attempt.rejection_reason or 'ok'}"
            )
        return "\n".join(lines) + "\n"


class RecoveryAttemptEvaluator(Protocol):
    def evaluate(
        self,
        candidate: FailedImageCandidate,
        seed: ReferenceSeed,
        *,
        candidate_rank: int,
        config: BatchRecoveryConfig,
    ) -> RecoveryAttempt: ...


def stable_checksum(payload: JsonObject) -> str:
    data = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def results_from_json(items: Sequence[JsonObject]) -> tuple[BatchImageResult, ...]:
    results: list[BatchImageResult] = []
    for item in items:
        results.append(
            BatchImageResult(
                image_id=str(item["image_id"]),
                status=RecoveryStatus(str(item.get("status", "failed"))),
                georeference_origin=RecoveryOrigin(
                    str(item.get("georeference_origin", item.get("origin", "failed")))
                ),
                quality_score=float(item.get("quality_score", 0.0)),
                rmse_px=_optional_float(item.get("rmse_px")),
                p95_px=_optional_float(item.get("p95_px")),
                inliers=int(item.get("inliers", 0)),
                inlier_ratio=float(item.get("inlier_ratio", 0.0)),
                quadrants_covered=int(item.get("quadrants_covered", 0)),
                convex_hull_area_ratio=float(item.get("convex_hull_area_ratio", 0.0)),
                bbox=_bbox_from_object(item.get("bbox")),
                crs=str(item.get("crs", "EPSG:4326")),
                output_cog_uri=(
                    str(item["output_cog_uri"]) if item.get("output_cog_uri") else None
                ),
                local_features_uri=(
                    str(item["local_features_uri"]) if item.get("local_features_uri") else None
                ),
                thumbnail_uri=(str(item["thumbnail_uri"]) if item.get("thumbnail_uri") else None),
                global_embedding=_float_tuple(item.get("global_embedding", ())),
                sequence_index=(
                    int(item["sequence_index"])
                    if item.get("sequence_index") is not None
                    else None
                ),
                eligible_as_seed=(
                    bool(item["eligible_as_seed"])
                    if item.get("eligible_as_seed") is not None
                    else None
                ),
            )
        )
    return tuple(results)


def _bbox_from_object(value: object) -> tuple[float, float, float, float] | None:
    if value is None:
        return None
    items = list(cast(list[object], value))
    if len(items) != 4:
        return None
    values = [cast(float | int | str, item) for item in items]
    return (float(values[0]), float(values[1]), float(values[2]), float(values[3]))


def _float_tuple(value: object) -> tuple[float, ...]:
    values = cast(list[object] | tuple[object, ...], value)
    return tuple(float(cast(float | int | str, item)) for item in values)


def _optional_float(value: object) -> float | None:
    if value is None:
        return None
    return float(cast(float | int | str, value))
