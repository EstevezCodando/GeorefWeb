from __future__ import annotations

import numpy as np
from app.core.georeferencing.candidate_pipeline import (
    CandidateGeoreferenceConfig,
    _warp_source_to_tight_georeferenced_output,
)
from app.core.search.index import PatchInput
from app.domain.geometry import Bounds


def test_output_warp_crops_reference_context_and_preserves_source_resolution() -> None:
    source = np.zeros((100, 120, 3), dtype=np.uint8)
    source[10:90, 20:100] = [200, 100, 50]
    reference_context = np.zeros((512, 512, 3), dtype=np.uint8)
    homography = np.array(
        [[1.0, 0.0, 200.0], [0.0, 1.0, 180.0], [0.0, 0.0, 1.0]],
        dtype=np.float32,
    )
    patch = PatchInput(
        patch_id="mosaic-r1-z1-x1-y1",
        image=reference_context,
        bounds=Bounds(minx=0, miny=0, maxx=512, maxy=512, crs="EPSG:3857"),
        source_id="test",
        zoom=1,
        quality_score=1.0,
    )

    result = _warp_source_to_tight_georeferenced_output(
        source_image=source,
        homography=homography,
        patch=patch,
        config=CandidateGeoreferenceConfig(max_output_dimension=1024),
    )

    assert result.image.shape[2] == 4
    assert result.image.shape[0] < reference_context.shape[0]
    assert result.image.shape[1] < reference_context.shape[1]
    assert result.image.shape[0] >= source.shape[0] - 8
    assert result.image.shape[1] >= source.shape[1] - 8
    assert result.bounds.minx >= 195
    assert result.bounds.maxy <= 337
    assert result.metadata["has_alpha_nodata"] is True
