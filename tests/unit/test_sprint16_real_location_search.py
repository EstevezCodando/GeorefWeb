from __future__ import annotations

from pathlib import Path

from app.core.search import LocationSearchService, ReferenceIndexBuilder, TileReferenceIndexConfig
from app.core.search.tile_index import build_tile_patch_inputs, mock_tile_image
from app.core.tiling.math import tile_bounds
from app.core.tiling.types import TileCoord, TileSourceKind


def test_real_tile_index_uses_query_image_and_returns_matching_tile(tmp_path: Path) -> None:
    coord = TileCoord(z=3, x=2, y=3)
    patches = build_tile_patch_inputs(
        TileReferenceIndexConfig(
            source_id="mock_xyz",
            kind=TileSourceKind.XYZ,
            url_template="mock://tiles/{z}/{x}/{y}",
            bounds=tile_bounds(coord),
            zoom=coord.z,
            accepted_terms=True,
            max_tiles=4,
            allow_demo=True,
        )
    )
    index = ReferenceIndexBuilder().build(
        index_id="real-mock",
        patches=patches,
        storage_dir=tmp_path / "index",
        source_id="mock_xyz",
        index_kind="real_tile_index",
        real_reference_index=True,
    )

    result = LocationSearchService().search(
        index=index,
        query_id="uploaded-real-image",
        query_image=mock_tile_image(coord),
        search_bounds=tile_bounds(coord),
    )

    assert index.real_reference_index is True
    assert index.index_kind == "real_tile_index"
    assert result.candidates[0].patch_id == "mock_xyz-z3-x2-y3"
    assert result.candidates[0].method == "global_descriptor_topk_then_geometric_placeholder"
    assert result.candidates[0].score_visual > 0.99
