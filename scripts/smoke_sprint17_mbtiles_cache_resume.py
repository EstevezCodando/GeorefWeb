from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.tiling.persistent_cache import PersistentTileCacheService, read_progress
from app.core.tiling.types import TileCacheRequest, TileSource, TileSourceKind
from app.domain.geometry import Bounds


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="georref_sprint17_cache_") as tmp:
        mbtiles = Path(tmp) / "reference.mbtiles"
        request = TileCacheRequest(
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
        first = PersistentTileCacheService().create_or_resume(request)
        second = PersistentTileCacheService().create_or_resume(request)
        progress = read_progress(mbtiles)
        print(
            json.dumps(
                {
                    "status": "ok",
                    "mbtiles": str(mbtiles),
                    "requested": progress.requested_tiles,
                    "downloaded": progress.downloaded_tiles,
                    "failed": progress.failed_tiles,
                    "complete": progress.complete,
                    "first_percent": first.percent_complete,
                    "second_percent": second.percent_complete,
                },
                ensure_ascii=False,
                sort_keys=True,
            )
        )


if __name__ == "__main__":
    main()
