from __future__ import annotations

import json
import tempfile
from pathlib import Path

import numpy as np
from app.core.search import (
    LocationSearchConfig,
    LocationSearchService,
    PatchInput,
    ReferenceIndexBuilder,
    write_candidates_geojson,
    write_candidates_gpkg,
)
from app.domain.geometry import Bounds


def image(value: int) -> np.ndarray:
    arr = np.full((32, 32, 3), value, dtype=np.uint8)
    arr[8:24, 14:18, :] = min(255, value + 40)
    return arr


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="georref_sprint13_") as directory:
        root = Path(directory)
        patches = (
            PatchInput(
                "brasilia",
                image(180),
                Bounds(-48.1, -16.1, -47.7, -15.6, "EPSG:4326"),
                zoom=12,
            ),
            PatchInput(
                "rio",
                image(80),
                Bounds(-43.8, -23.2, -43.0, -22.6, "EPSG:4326"),
                zoom=12,
            ),
            PatchInput(
                "manaus",
                image(30),
                Bounds(-60.3, -3.3, -59.7, -2.8, "EPSG:4326"),
                zoom=12,
            ),
        )
        index = ReferenceIndexBuilder().build(
            index_id="brasil-fixture",
            patches=patches,
            storage_dir=root / "index",
        )
        service = LocationSearchService()
        result = service.search(
            index=index,
            query_id="query-brasilia",
            query_image=image(180),
            search_bounds=Bounds(-74.0, -34.0, -34.0, 6.0, "EPSG:4326"),
            config=LocationSearchConfig(max_candidates=3),
        )
        geojson = write_candidates_geojson(result, root / "candidates.geojson")
        gpkg = write_candidates_gpkg(result, root / "candidates.gpkg")
        print(
            json.dumps(
                {
                    "status": "ok",
                    "index_status": index.status.value,
                    "patch_count": len(index.patches),
                    "top_candidate": result.candidates[0].patch_id,
                    "candidate_count": len(result.candidates),
                    "rendered_whole_brazil": result.rendered_whole_brazil,
                    "cost_estimate": result.cost_estimate,
                    "geojson": str(geojson),
                    "gpkg": str(gpkg),
                },
                ensure_ascii=False,
                sort_keys=True,
            )
        )


if __name__ == "__main__":
    main()
