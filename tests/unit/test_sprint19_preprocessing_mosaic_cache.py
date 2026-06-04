from __future__ import annotations

from pathlib import Path

import numpy as np
from app.core.cv.feature_cache import FeatureCache
from app.core.cv.features import RootSIFTDetector
from app.core.cv.preprocessing import preprocess_for_matching
from app.core.georeferencing import CandidateGeoreferenceConfig, RealReferenceJobInput
from app.core.georeferencing.candidate_pipeline import georeference_from_reference_tiles
from app.core.search.mock_tiles import mock_tile_image
from app.core.tiling.math import tile_bounds
from app.core.tiling.types import TileCoord, TileSourceKind


def test_sprint19_preprocessing_modes_return_grayscale_uint8() -> None:
    image = np.zeros((96, 96, 3), dtype=np.uint8)
    image[20:76, 20:76, :] = 220
    image[40:56, :, :] = 40

    for mode in ("gray", "gray_clahe", "gray_edges", "gray_clahe_edges"):
        processed = preprocess_for_matching(image, mode=mode)
        assert processed.shape == image.shape[:2]
        assert processed.dtype == np.uint8


def test_sprint19_feature_cache_reuses_descriptors(tmp_path: Path) -> None:
    coord = TileCoord(z=4, x=4, y=5)
    image = mock_tile_image(coord)
    cache = FeatureCache(tmp_path / "features")
    detector = RootSIFTDetector(nfeatures=200)

    first, first_hit, _ = cache.get_or_compute(
        image=image,
        identity="tile-z4-x4-y5",
        mode="gray_clahe_edges",
        detector=detector,
    )
    second, second_hit, _ = cache.get_or_compute(
        image=image,
        identity="tile-z4-x4-y5",
        mode="gray_clahe_edges",
        detector=detector,
    )

    assert not first_hit
    assert second_hit
    assert cache.misses == 1
    assert cache.hits == 1
    assert first.count == second.count
    assert second.descriptors.shape == first.descriptors.shape


def test_sprint19_attempt_report_includes_preprocess_context_and_cache(tmp_path: Path) -> None:
    coord = TileCoord(z=3, x=2, y=3)
    result = georeference_from_reference_tiles(
        source_image=mock_tile_image(coord),
        reference=RealReferenceJobInput(
            source_id="mock_xyz",
            kind=TileSourceKind.XYZ,
            url_template="mock://tiles/{z}/{x}/{y}",
            bounds=tile_bounds(coord),
            accepted_terms=True,
            zoom=coord.z,
            max_tiles=4,
            allow_demo=True,
        ),
        output_dir=tmp_path,
        config=CandidateGeoreferenceConfig(
            max_candidates=3,
            max_tiles=4,
            zoom=coord.z,
            strict_validation=False,
            mosaic_radius=1,
            mosaic_retry_radii=(0, 1),
            preprocess_modes=("gray", "gray_clahe_edges"),
            max_match_dimension=1000,
        ),
    )

    assert not hasattr(result, "reason")
    report = result.attempts[-1].to_json()
    assert report["preprocess_mode"] in {"gray", "gray_clahe_edges"}
    assert report["reference_context"] in {"tile", "mosaic_3x3"}
    assert "source_feature_count" in report
    assert "reference_feature_count" in report
    assert (tmp_path / "feature_cache").exists()
