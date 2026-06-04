from __future__ import annotations

from pathlib import Path

import cv2
from app.application.location_search import LocationSearchRegistry, MBTilesIndexRequest
from app.core.search.mock_tiles import mock_tile_image
from app.core.tiling.persistent_cache import PersistentTileCacheService
from app.core.tiling.types import TileCacheRequest, TileCoord, TileSource, TileSourceKind
from app.domain.geometry import Bounds


def _cache_request(path: Path) -> TileCacheRequest:
    return TileCacheRequest(
        source=TileSource(
            id="mock_xyz",
            kind=TileSourceKind.XYZ,
            url_template="mock://tiles/{z}/{x}/{y}.png",
            accepted_terms=True,
        ),
        bounds=Bounds(minx=-48.2, miny=-16.1, maxx=-47.7, maxy=-15.6, crs="EPSG:4326"),
        zoom_min=3,
        zoom_max=3,
        output_path=str(path),
        max_tiles=16,
        allow_demo=True,
    )


def _write_upload(upload_dir: Path, upload_id: str) -> None:
    target = upload_dir / "images" / upload_id
    target.mkdir(parents=True, exist_ok=True)
    rgb = mock_tile_image(TileCoord(z=3, x=2, y=3))
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    cv2.imwrite(str(target / "query.png"), bgr)


def test_batch_location_search_exports_candidates_and_consensus(tmp_path: Path) -> None:
    mbtiles = tmp_path / "reference.mbtiles"
    PersistentTileCacheService().create_or_resume(_cache_request(mbtiles))

    upload_dir = tmp_path / "uploads"
    _write_upload(upload_dir, "img1")
    _write_upload(upload_dir, "img2")

    registry = LocationSearchRegistry(root=tmp_path / "indexes", upload_dir=upload_dir)
    index = registry.build_mbtiles_index(
        index_id="idx-mbtiles",
        request=MBTilesIndexRequest(mbtiles_path=mbtiles, zoom=3, max_patches=16),
    )
    result = registry.search_uploaded_batch(
        index_id=index.index_id,
        query_asset_uris=("upload://img1", "upload://img2"),
        max_candidates_per_image=5,
        cluster_distance_degrees=60.0,
        min_images_supporting_cluster=2,
    )

    assert len(result.images) == 2
    assert result.clusters
    assert any(path.endswith(".geojson") for path in result.artifacts)
    for image in result.images:
        assert image.geojson_path.exists()
