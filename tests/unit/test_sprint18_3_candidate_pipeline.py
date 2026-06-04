from __future__ import annotations

from pathlib import Path

from app.core.georeferencing import CandidateGeoreferenceConfig, RealReferenceJobInput
from app.core.georeferencing.candidate_pipeline import georeference_from_reference_tiles
from app.core.search.mock_tiles import mock_tile_image
from app.core.tiling.math import tile_bounds
from app.core.tiling.types import TileCoord, TileSourceKind


def test_candidate_pipeline_accepts_mock_candidate_with_mosaic_and_resizing(tmp_path: Path) -> None:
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
            max_match_dimension=1000,
        ),
    )

    assert not hasattr(result, "reason")
    assert (tmp_path / "georeferenced_output.cog.tif").exists()
