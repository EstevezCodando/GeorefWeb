from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import fiona
import numpy as np
from app.core.search import (
    LocationSearchConfig,
    LocationSearchService,
    PatchInput,
    ReferenceIndexBuilder,
    ReferenceIndexStatus,
    candidates_to_geojson,
    write_candidates_geojson,
    write_candidates_gpkg,
)
from app.domain.geometry import Bounds


def _image(value: int) -> np.ndarray:
    image = np.full((32, 32, 3), value, dtype=np.uint8)
    image[8:24, 14:18, :] = min(255, value + 40)
    return image


def _patches() -> tuple[PatchInput, ...]:
    return (
        PatchInput(
            "brasilia",
            _image(180),
            Bounds(-48.1, -16.1, -47.7, -15.6, "EPSG:4326"),
            zoom=12,
        ),
        PatchInput(
            "rio",
            _image(80),
            Bounds(-43.8, -23.2, -43.0, -22.6, "EPSG:4326"),
            zoom=12,
        ),
        PatchInput(
            "manaus",
            _image(30),
            Bounds(-60.3, -3.3, -59.7, -2.8, "EPSG:4326"),
            zoom=12,
        ),
    )


def test_reference_index_builds_once_and_search_returns_expected_candidate(tmp_path: Path) -> None:
    index = ReferenceIndexBuilder().build(
        index_id="br-fixture",
        patches=_patches(),
        storage_dir=tmp_path / "index",
    )

    result = LocationSearchService().search(
        index=index,
        query_id="q1",
        query_image=_image(180),
        search_bounds=Bounds(-74.0, -34.0, -34.0, 6.0, "EPSG:4326"),
        config=LocationSearchConfig(max_candidates=2),
    )

    assert result.used_precomputed_index is True
    assert result.rendered_whole_brazil is False
    assert result.candidates[0].patch_id == "brasilia"
    assert result.candidates[0].score_visual >= result.candidates[1].score_visual


def test_cache_hit_miss_is_reported(tmp_path: Path) -> None:
    index = ReferenceIndexBuilder().build(
        index_id="cache-test",
        patches=_patches(),
        storage_dir=tmp_path / "index",
    )
    service = LocationSearchService()
    bounds = Bounds(-74.0, -34.0, -34.0, 6.0, "EPSG:4326")

    first = service.search(
        index=index,
        query_id="q1",
        query_image=_image(180),
        search_bounds=bounds,
    )
    second = service.search(
        index=index,
        query_id="q2",
        query_image=_image(180),
        search_bounds=bounds,
    )

    assert first.cache_misses == 3
    assert second.cache_hits == 3


def test_search_requires_prepared_index_for_brazil(tmp_path: Path) -> None:
    canceled = ReferenceIndexBuilder().build(
        index_id="empty",
        patches=(),
        storage_dir=tmp_path / "empty",
    )
    object.__setattr__(canceled, "status", ReferenceIndexStatus.CANCELED)

    result = LocationSearchService().search(
        index=canceled,
        query_id="q",
        query_image=_image(180),
        search_bounds=Bounds(-74.0, -34.0, -34.0, 6.0, "EPSG:4326"),
    )

    assert result.reason == "brazil_search_requires_precomputed_index"
    assert result.candidates == ()


def test_candidate_geojson_and_gpkg_are_valid(tmp_path: Path) -> None:
    index = ReferenceIndexBuilder().build(
        index_id="exports",
        patches=_patches(),
        storage_dir=tmp_path / "index",
    )
    result = LocationSearchService().search(
        index=index,
        query_id="q",
        query_image=_image(180),
        search_bounds=Bounds(-74.0, -34.0, -34.0, 6.0, "EPSG:4326"),
    )

    geojson = candidates_to_geojson(result.candidates)
    assert geojson["type"] == "FeatureCollection"
    assert len(geojson["features"]) == 3

    geojson_path = write_candidates_geojson(result, tmp_path / "candidates.geojson")
    gpkg_path = write_candidates_gpkg(result, tmp_path / "candidates.gpkg")
    assert geojson_path.exists()
    with fiona.open(gpkg_path) as source:
        assert len(source) == 3
        assert source.schema["geometry"] == "Polygon"


@dataclass(slots=True)
class _CanceledToken:
    is_canceled: bool = True


def test_index_build_can_be_canceled(tmp_path: Path) -> None:
    index = ReferenceIndexBuilder().build(
        index_id="cancel",
        patches=_patches(),
        storage_dir=tmp_path / "index",
        cancellation_token=_CanceledToken(),
    )

    assert index.status == ReferenceIndexStatus.CANCELED
    assert len(index.patches) == 0
