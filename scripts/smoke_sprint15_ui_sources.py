from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.reference_sources import (
    DISCLAIMER,
    default_reference_sources,
    validate_reference_selection,
)
from app.core.tiling import (
    TileCoord,
    TileFetcher,
    TileSource,
    TileSourceKind,
    tile_coord_to_quadkey,
)


def main() -> None:
    sources = {source.id: source for source in default_reference_sources()}
    google = sources['google_satellite_xyz']
    bing = sources['bing_satellite_quadkey']
    valid_without_terms, reason_without_terms = validate_reference_selection(
        {'source_id': google.id, 'type': google.kind.value, 'uri': google.uri},
        accepted_terms=False,
    )
    valid_with_terms, _ = validate_reference_selection(
        {'source_id': google.id, 'type': google.kind.value, 'uri': google.uri},
        accepted_terms=True,
    )
    coord = TileCoord(z=3, x=2, y=5)
    bing_source = TileSource(
        id=bing.id,
        kind=TileSourceKind.QUADKEY,
        url_template=bing.url_template or '',
        accepted_terms=True,
        provider=bing.provider,
    )
    print(
        json.dumps(
            {
                'status': 'ok',
                'google_template': google.url_template,
                'bing_template': bing.url_template,
                'bing_quadkey': tile_coord_to_quadkey(coord),
                'bing_url': TileFetcher(source=bing_source).build_url(coord),
                'blocked_without_terms': not valid_without_terms,
                'without_terms_reason': reason_without_terms,
                'accepted_with_terms': valid_with_terms,
                'disclaimer_present': 'responsável' in DISCLAIMER,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )


if __name__ == '__main__':
    main()
