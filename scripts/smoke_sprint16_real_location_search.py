from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.search import LocationSearchService, ReferenceIndexBuilder, TileReferenceIndexConfig
from app.core.search.tile_index import build_tile_patch_inputs, mock_tile_image
from app.core.tiling.math import tile_bounds
from app.core.tiling.types import TileCoord, TileSourceKind


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="georref_sprint16_") as directory:
        root = Path(directory)
        coord = TileCoord(z=3, x=2, y=3)
        bounds = tile_bounds(coord)
        patches = build_tile_patch_inputs(
            TileReferenceIndexConfig(
                source_id="mock_xyz",
                kind=TileSourceKind.XYZ,
                url_template="mock://tiles/{z}/{x}/{y}",
                bounds=bounds,
                zoom=coord.z,
                accepted_terms=True,
                max_tiles=4,
                provider="mock",
                allow_demo=True,
            )
        )
        index = ReferenceIndexBuilder().build(
            index_id="real-mock-smoke",
            patches=patches,
            storage_dir=root / "index",
            source_id="mock_xyz",
            index_kind="real_tile_index",
            real_reference_index=True,
        )
        result = LocationSearchService().search(
            index=index,
            query_id="query-mock-tile",
            query_image=mock_tile_image(coord),
            search_bounds=bounds,
        )
        top = result.candidates[0]
        print(
            json.dumps(
                {
                    "status": "ok",
                    "index_kind": index.index_kind,
                    "real_reference_index": index.real_reference_index,
                    "patch_count": len(index.patches),
                    "top_candidate": top.patch_id,
                    "score_visual": top.score_visual,
                    "score_geom": top.score_geom,
                    "method": top.method,
                    "warning": (
                        "Busca real retorna candidatos visuais; "
                        "COG exige etapa posterior de matching/warp."
                    ),
                },
                ensure_ascii=False,
                sort_keys=True,
            )
        )


if __name__ == "__main__":
    main()
