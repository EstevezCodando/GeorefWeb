from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2
from app.application.location_search import LocationSearchRegistry, MBTilesIndexRequest
from app.core.search.tile_index import mock_tile_image
from app.core.tiling.persistent_cache import PersistentTileCacheService
from app.core.tiling.types import TileCacheRequest, TileCoord, TileSource, TileSourceKind
from app.domain.geometry import Bounds


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="georref_sprint17_exports_") as tmp:
        root = Path(tmp)
        mbtiles = root / "reference.mbtiles"
        PersistentTileCacheService().create_or_resume(
            TileCacheRequest(
                source=TileSource(
                    id="mock_xyz",
                    kind=TileSourceKind.XYZ,
                    url_template="mock://tiles/{z}/{x}/{y}.png",
                    accepted_terms=True,
                ),
                bounds=Bounds(minx=-48.2, miny=-16.1, maxx=-47.7, maxy=-15.6, crs="EPSG:4326"),
                zoom_min=3,
                zoom_max=3,
                output_path=str(mbtiles),
                max_tiles=16,
                allow_demo=True,
            )
        )
        upload_dir = root / "uploads" / "images" / "img1"
        upload_dir.mkdir(parents=True, exist_ok=True)
        image = mock_tile_image(TileCoord(z=3, x=2, y=3))
        cv2.imwrite(str(upload_dir / "query.png"), cv2.cvtColor(image, cv2.COLOR_RGB2BGR))
        registry = LocationSearchRegistry(root=root / "indexes", upload_dir=root / "uploads")
        index = registry.build_mbtiles_index(
            index_id="idx-mbtiles",
            request=MBTilesIndexRequest(mbtiles_path=mbtiles, zoom=3, max_patches=16),
        )
        result = registry.search_uploaded_batch(
            index_id=index.index_id,
            query_asset_uris=("upload://img1",),
            max_candidates_per_image=3,
            min_images_supporting_cluster=1,
        )
        existing = [path for path in result.artifacts if Path(path).exists()]
        print(
            json.dumps(
                {
                    "status": "ok",
                    "artifact_count": len(existing),
                    "artifacts": [Path(path).name for path in existing],
                },
                ensure_ascii=False,
                sort_keys=True,
            )
        )


if __name__ == "__main__":
    main()
