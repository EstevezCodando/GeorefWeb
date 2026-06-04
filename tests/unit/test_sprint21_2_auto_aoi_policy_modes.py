from __future__ import annotations

from dataclasses import dataclass

from app.core.auto_aoi import default_auto_aoi_policy, derive_auto_aoi_decisions
from app.domain.geometry import Bounds


@dataclass(frozen=True, slots=True)
class SampleCandidate:
    candidate_id: str
    patch_id: str
    rank: int
    bounds: Bounds
    score_total: float
    score_visual: float
    score_geom: float


@dataclass(frozen=True, slots=True)
class SampleImageCandidates:
    image_id: str
    candidates: tuple[SampleCandidate, ...]
    original_filename: str | None


@dataclass(frozen=True, slots=True)
class SampleBatch:
    images: tuple[SampleImageCandidates, ...]
    clusters: tuple[object, ...]
    outliers: tuple[dict[str, object], ...]


def _candidate(rank: int, score_total: float, score_visual: float) -> SampleCandidate:
    return SampleCandidate(
        candidate_id=f"cand-{rank}",
        patch_id=f"patch-{rank}",
        rank=rank,
        bounds=Bounds(1000 * rank, 1000, 1000 * rank + 500, 1500, "EPSG:3857"),
        score_total=score_total,
        score_visual=score_visual,
        score_geom=1.0,
    )


def _batch(score_total: float, score_visual: float) -> SampleBatch:
    return SampleBatch(
        images=(
            SampleImageCandidates(
                image_id="upload://img-001",
                candidates=(
                    _candidate(1, score_total, score_visual),
                    _candidate(2, score_total - 0.04, max(0.0, score_visual - 0.04)),
                ),
                original_filename="img_001.tif",
            ),
        ),
        clusters=(),
        outliers=(),
    )


def test_conservative_is_more_restrictive_than_balanced() -> None:
    original = Bounds(0, 0, 10_000, 10_000, "EPSG:3857")

    balanced = derive_auto_aoi_decisions(
        batch_result=_batch(score_total=0.79, score_visual=0.81),
        original_aoi=original,
        policy=default_auto_aoi_policy("balanced"),
    )
    conservative = derive_auto_aoi_decisions(
        batch_result=_batch(score_total=0.79, score_visual=0.81),
        original_aoi=original,
        policy=default_auto_aoi_policy("conservative"),
    )

    assert balanced.summary.auto_aoi_count == 1
    assert conservative.summary.fallback_count == 1


def test_aggressive_is_less_restrictive_than_balanced() -> None:
    original = Bounds(0, 0, 10_000, 10_000, "EPSG:3857")

    balanced = derive_auto_aoi_decisions(
        batch_result=_batch(score_total=0.73, score_visual=0.75),
        original_aoi=original,
        policy=default_auto_aoi_policy("balanced"),
    )
    aggressive = derive_auto_aoi_decisions(
        batch_result=_batch(score_total=0.73, score_visual=0.75),
        original_aoi=original,
        policy=default_auto_aoi_policy("aggressive"),
    )

    assert balanced.summary.fallback_count == 1
    assert aggressive.summary.auto_aoi_count == 1
