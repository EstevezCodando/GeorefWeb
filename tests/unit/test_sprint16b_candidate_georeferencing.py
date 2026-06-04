from __future__ import annotations

from pathlib import Path

from app.core.georeferencing import (
    CandidateGeoreferenceConfig,
    CandidateGeoreferenceSuccess,
    RealReferenceJobInput,
    georeference_from_reference_tiles,
)
from app.core.search.mock_tiles import mock_tile_image
from app.core.tiling.math import tile_bounds
from app.core.tiling.types import TileCoord, TileSourceKind


def test_candidate_pipeline_generates_real_cog_from_mock_tile_candidate(tmp_path: Path) -> None:
    coord = TileCoord(z=3, x=2, y=3)
    bounds = tile_bounds(coord)
    source = mock_tile_image(coord)

    result = georeference_from_reference_tiles(
        source_image=source,
        reference=RealReferenceJobInput(
            source_id="mock_xyz",
            kind=TileSourceKind.XYZ,
            url_template="mock://tiles/{z}/{x}/{y}",
            bounds=bounds,
            accepted_terms=True,
            provider="mock",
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
        ),
    )

    assert isinstance(result, CandidateGeoreferenceSuccess)
    assert result.patch.patch_id == "mock_xyz-z3-x2-y3"
    assert result.match_set.inlier_count >= 8
    assert result.cog_validation["readable"] is True
    assert (tmp_path / "georeferenced_output.cog.tif").exists()
