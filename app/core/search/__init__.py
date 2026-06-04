from app.core.search.exports import (
    candidates_to_geojson,
    write_candidates_geojson,
    write_candidates_gpkg,
)
from app.core.search.index import PatchInput, ReferenceIndexBuilder, compute_global_descriptor
from app.core.search.service import BRAZIL_BOUNDS, LocationSearchService
from app.core.search.tile_index import TileReferenceIndexConfig, build_tile_patch_inputs
from app.core.search.types import (
    CandidateRegion,
    LocationSearchConfig,
    LocationSearchResult,
    ReferenceIndex,
    ReferenceIndexStatus,
    ReferenceIndexSummary,
    ReferencePatch,
    SearchStatus,
)

__all__ = [
    "BRAZIL_BOUNDS",
    "CandidateRegion",
    "LocationSearchConfig",
    "LocationSearchResult",
    "LocationSearchService",
    "PatchInput",
    "ReferenceIndex",
    "ReferenceIndexBuilder",
    "ReferenceIndexStatus",
    "ReferenceIndexSummary",
    "ReferencePatch",
    "SearchStatus",
    "TileReferenceIndexConfig",
    "build_tile_patch_inputs",
    "candidates_to_geojson",
    "compute_global_descriptor",
    "write_candidates_geojson",
    "write_candidates_gpkg",
]
