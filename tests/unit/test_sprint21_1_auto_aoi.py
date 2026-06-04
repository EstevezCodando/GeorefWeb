from __future__ import annotations

from dataclasses import dataclass

from app.core.auto_aoi import AutoAoiPolicy, default_auto_aoi_policy, derive_auto_aoi_decisions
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
class SampleCluster:
    cluster_id: str
    supporting_images: tuple[str, ...]
    bbox: Bounds


@dataclass(frozen=True, slots=True)
class SampleBatch:
    images: tuple[SampleImageCandidates, ...]
    clusters: tuple[SampleCluster, ...]
    outliers: tuple[dict[str, object], ...]


def _candidate(
    rank: int,
    bounds: Bounds,
    *,
    score_total: float = 0.90,
    score_visual: float = 0.90,
    score_geom: float = 1.0,
    patch_id: str | None = None,
) -> SampleCandidate:
    resolved_patch_id = patch_id or f"patch-{rank}"
    return SampleCandidate(
        candidate_id=f"cand-{resolved_patch_id}",
        patch_id=resolved_patch_id,
        rank=rank,
        bounds=bounds,
        score_total=score_total,
        score_visual=score_visual,
        score_geom=score_geom,
    )


def _batch(
    candidates: tuple[SampleCandidate, ...],
    *,
    image_id: str = "upload://img-001",
    clusters: tuple[SampleCluster, ...] = (),
    outliers: tuple[dict[str, object], ...] = (),
) -> SampleBatch:
    return SampleBatch(
        images=(
            SampleImageCandidates(
                image_id=image_id,
                candidates=candidates,
                original_filename="img_001.tif",
            ),
        ),
        clusters=clusters,
        outliers=outliers,
    )


def _policy(**kwargs: object) -> AutoAoiPolicy:
    base = default_auto_aoi_policy("balanced")
    values = base.to_json()
    values.update(kwargs)
    return AutoAoiPolicy(
        mode=base.mode,
        buffer_percent=float(values["buffer_percent"]),
        min_buffer_m=float(values["min_buffer_m"]),
        max_buffer_m=values["max_buffer_m"]
        if values["max_buffer_m"] is None
        else float(values["max_buffer_m"]),
        min_score_visual=float(values["min_score_visual"]),
        min_score_total=float(values["min_score_total"]),
        min_rank_gap=float(values["min_rank_gap"]),
        top_k_union=int(values["top_k_union"]),
        max_auto_aoi_area_ratio=float(values["max_auto_aoi_area_ratio"]),
        clamp_to_original_aoi=bool(values["clamp_to_original_aoi"]),
        prefer_consensus_candidate=bool(values["prefer_consensus_candidate"]),
        fallback_to_original_aoi=bool(values["fallback_to_original_aoi"]),
    )


def test_rank1_forte_gera_aoi_rank1_strong() -> None:
    original = Bounds(0, 0, 10_000, 10_000, "EPSG:3857")
    result = derive_auto_aoi_decisions(
        batch_result=_batch(
            (
                _candidate(1, Bounds(1000, 1000, 2000, 2000, "EPSG:3857"), score_total=0.91),
                _candidate(2, Bounds(3000, 3000, 4000, 4000, "EPSG:3857"), score_total=0.84),
            )
        ),
        original_aoi=original,
    )

    decision = result.decisions[0]
    assert decision.strategy == "rank1_strong"
    assert decision.confidence == "medium"
    assert decision.source_rank == 1
    assert decision.bounds.minx < 1000
    assert result.summary.auto_aoi_count == 1


def test_rank1_outlier_e_rank2_em_consenso_escolhe_consensus_candidate() -> None:
    image_id = "upload://img-001"
    original = Bounds(0, 0, 10_000, 10_000, "EPSG:3857")
    rank1 = _candidate(
        1,
        Bounds(8000, 8000, 9000, 9000, "EPSG:3857"),
        score_total=0.92,
        patch_id="rank1-outlier",
    )
    rank2 = _candidate(
        2,
        Bounds(1000, 1000, 2000, 2000, "EPSG:3857"),
        score_total=0.83,
        score_visual=0.82,
        patch_id="rank2-consensus",
    )
    cluster = SampleCluster(
        cluster_id="cluster-001",
        supporting_images=(image_id, "upload://img-002"),
        bbox=Bounds(900, 900, 2100, 2100, "EPSG:3857"),
    )

    result = derive_auto_aoi_decisions(
        batch_result=_batch(
            (rank1, rank2),
            image_id=image_id,
            clusters=(cluster,),
            outliers=(
                {
                    "image_id": image_id,
                    "candidate_rank": 1,
                    "patch_id": "rank1-outlier",
                    "reason": "sem vizinhos suficientes no lote",
                },
            ),
        ),
        original_aoi=original,
    )

    decision = result.decisions[0]
    assert decision.strategy == "consensus_candidate"
    assert decision.source_rank == 2
    assert decision.cluster_id == "cluster-001"
    assert not decision.was_outlier


def test_rank1_e_rank2_ambiguos_geram_topk_union() -> None:
    original = Bounds(0, 0, 10_000, 10_000, "EPSG:3857")
    result = derive_auto_aoi_decisions(
        batch_result=_batch(
            (
                _candidate(1, Bounds(1000, 1000, 2000, 2000, "EPSG:3857"), score_total=0.86),
                _candidate(2, Bounds(2100, 2100, 3000, 3000, "EPSG:3857"), score_total=0.845),
                _candidate(3, Bounds(3100, 3100, 3900, 3900, "EPSG:3857"), score_total=0.83),
            )
        ),
        original_aoi=original,
    )

    decision = result.decisions[0]
    assert decision.strategy == "topk_union"
    assert decision.source_rank is None
    assert decision.metadata["source_ranks"] == [1, 2, 3]


def test_scores_baixos_caem_em_original_aoi_fallback() -> None:
    original = Bounds(0, 0, 10_000, 10_000, "EPSG:3857")
    result = derive_auto_aoi_decisions(
        batch_result=_batch(
            (
                _candidate(
                    1,
                    Bounds(1000, 1000, 2000, 2000, "EPSG:3857"),
                    score_total=0.50,
                    score_visual=0.50,
                ),
                _candidate(
                    2,
                    Bounds(2100, 2100, 3000, 3000, "EPSG:3857"),
                    score_total=0.49,
                    score_visual=0.49,
                ),
            )
        ),
        original_aoi=original,
    )

    decision = result.decisions[0]
    assert decision.strategy == "rejected_low_score"
    assert decision.confidence == "fallback"
    assert decision.bounds == original


def test_buffer_respeita_min_buffer_m() -> None:
    original = Bounds(0, 0, 10_000, 10_000, "EPSG:3857")
    result = derive_auto_aoi_decisions(
        batch_result=_batch(
            (
                _candidate(1, Bounds(1000, 1000, 1100, 1100, "EPSG:3857"), score_total=0.91),
                _candidate(2, Bounds(3000, 3000, 4000, 4000, "EPSG:3857"), score_total=0.84),
            )
        ),
        original_aoi=original,
        policy=_policy(min_buffer_m=300.0, buffer_percent=0.15),
    )

    decision = result.decisions[0]
    assert decision.bounds.minx == 700
    assert decision.bounds.miny == 700
    assert decision.bounds.maxx == 1400
    assert decision.bounds.maxy == 1400


def test_aoi_final_e_clampada_pela_aoi_original() -> None:
    original = Bounds(0, 0, 1000, 1000, "EPSG:3857")
    result = derive_auto_aoi_decisions(
        batch_result=_batch(
            (
                _candidate(1, Bounds(800, 800, 950, 950, "EPSG:3857"), score_total=0.91),
                _candidate(2, Bounds(100, 100, 200, 200, "EPSG:3857"), score_total=0.84),
            )
        ),
        original_aoi=original,
        policy=_policy(min_buffer_m=300.0, buffer_percent=0.15),
    )

    decision = result.decisions[0]
    assert decision.bounds.maxx == 1000
    assert decision.bounds.maxy == 1000
    assert decision.bounds.minx == 500
    assert decision.bounds.miny == 500


def test_uniao_topk_grande_demais_cai_em_fallback() -> None:
    original = Bounds(0, 0, 10_000, 10_000, "EPSG:3857")
    result = derive_auto_aoi_decisions(
        batch_result=_batch(
            (
                _candidate(1, Bounds(0, 0, 1000, 1000, "EPSG:3857"), score_total=0.86),
                _candidate(2, Bounds(9000, 9000, 10_000, 10_000, "EPSG:3857"), score_total=0.85),
            )
        ),
        original_aoi=original,
        policy=_policy(min_buffer_m=0.0, buffer_percent=0.0, max_auto_aoi_area_ratio=0.60),
    )

    decision = result.decisions[0]
    assert decision.strategy == "rejected_large_union"
    assert decision.confidence == "fallback"
    assert decision.bounds == original


def test_imagem_sem_candidatos_cai_em_fallback() -> None:
    original = Bounds(0, 0, 10_000, 10_000, "EPSG:3857")
    result = derive_auto_aoi_decisions(
        batch_result=_batch(()),
        original_aoi=original,
    )

    decision = result.decisions[0]
    assert decision.strategy == "original_aoi_fallback"
    assert decision.confidence == "fallback"
    assert decision.bounds == original
    assert result.summary.fallback_count == 1


def test_decisao_forte_carrega_bounds_topk_para_fallback() -> None:
    original = Bounds(0, 0, 10_000, 10_000, "EPSG:3857")
    result = derive_auto_aoi_decisions(
        batch_result=_batch(
            (
                _candidate(1, Bounds(1000, 1000, 2000, 2000, "EPSG:3857"), score_total=0.91),
                _candidate(2, Bounds(2200, 2200, 3000, 3000, "EPSG:3857"), score_total=0.86),
                _candidate(3, Bounds(3100, 3100, 3800, 3800, "EPSG:3857"), score_total=0.84),
            )
        ),
        original_aoi=original,
    )

    decision = result.decisions[0]
    assert decision.strategy == "rank1_strong"
    assert "top3_bounds" in decision.metadata
    top3_bounds = decision.metadata["top3_bounds"]
    assert isinstance(top3_bounds, dict)
    assert top3_bounds["crs"] == "EPSG:3857"
    assert float(top3_bounds["minx"]) <= 1000
    assert float(top3_bounds["maxx"]) >= 3800


def test_multicluster_lote_mantem_aoi_por_imagem_sem_consenso_global() -> None:
    original = Bounds(0, 0, 20_000, 20_000, "EPSG:3857")
    west = Bounds(1000, 1000, 2000, 2000, "EPSG:3857")
    east = Bounds(15_000, 15_000, 16_000, 16_000, "EPSG:3857")
    image_west = "upload://img-west"
    image_east = "upload://img-east"
    batch = SampleBatch(
        images=(
            SampleImageCandidates(
                image_id=image_west,
                candidates=(
                    _candidate(1, west, score_total=0.91, patch_id="west-rank1"),
                    _candidate(2, east, score_total=0.82, patch_id="east-rank2"),
                ),
                original_filename="west.tif",
            ),
            SampleImageCandidates(
                image_id=image_east,
                candidates=(
                    _candidate(1, east, score_total=0.91, patch_id="east-rank1"),
                    _candidate(2, west, score_total=0.82, patch_id="west-rank2"),
                ),
                original_filename="east.tif",
            ),
        ),
        clusters=(
            SampleCluster(
                cluster_id="cluster-oeste",
                supporting_images=(image_west,),
                bbox=west,
            ),
            SampleCluster(
                cluster_id="cluster-leste",
                supporting_images=(image_east,),
                bbox=east,
            ),
        ),
        outliers=(),
    )

    result = derive_auto_aoi_decisions(batch_result=batch, original_aoi=original)
    decisions = {decision.image_id: decision for decision in result.decisions}

    assert decisions[image_west].cluster_id == "cluster-oeste"
    assert decisions[image_east].cluster_id == "cluster-leste"
    assert decisions[image_west].bounds.maxx < decisions[image_east].bounds.minx
    assert decisions[image_west].metadata["uses_global_first_image_consensus"] is False
    assert decisions[image_east].metadata["uses_global_first_image_consensus"] is False
    assert result.summary.multiple_consensus_clusters is True
    assert result.summary.consensus_cluster_count == 2
