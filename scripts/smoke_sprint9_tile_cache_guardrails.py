from __future__ import annotations

import json
import tempfile
from pathlib import Path

from app.core.tiling import (
    TileCacheError,
    TileCacheRequest,
    TileCacheService,
    TileSource,
    TileSourceKind,
)
from app.domain.geometry import Bounds


def _request(source: TileSource, output: Path, *, max_tiles: int = 8) -> TileCacheRequest:
    return TileCacheRequest(
        source=source,
        bounds=Bounds(minx=-170, miny=10, maxx=-100, maxy=60, crs='EPSG:4326'),
        zoom_min=1,
        zoom_max=1,
        output_path=str(output),
        max_tiles=max_tiles,
        retries=0,
    )


def _reason(func: object) -> str:
    try:
        assert callable(func)
        func()
    except TileCacheError as exc:
        return str(exc)
    raise RuntimeError('Guardrail deveria ter bloqueado a requisição.')


def main() -> None:
    with tempfile.TemporaryDirectory(prefix='georref_sprint9_guardrails_') as tmp_dir:
        tmp = Path(tmp_dir)
        no_terms = TileSource(
            id='no-terms',
            kind=TileSourceKind.XYZ,
            url_template='https://example.invalid/{z}/{x}/{y}.png',
            accepted_terms=False,
        )
        google_without_key = TileSource(
            id='google-user-source',
            kind=TileSourceKind.XYZ,
            url_template='https://example.invalid/{z}/{x}/{y}.png',
            accepted_terms=True,
            provider='Google Satellite',
        )
        quota_source = TileSource(
            id='quota-source',
            kind=TileSourceKind.XYZ,
            url_template='https://example.invalid/{z}/{x}/{y}.png',
            accepted_terms=True,
            provider='fake-local',
        )
        quota_request = TileCacheRequest(
            source=quota_source,
            bounds=Bounds(minx=-180, miny=-80, maxx=180, maxy=80, crs='EPSG:4326'),
            zoom_min=1,
            zoom_max=1,
            output_path=str(tmp / 'quota.mbtiles'),
            max_tiles=1,
            retries=0,
        )
        result = {
            'status': 'ok',
            'no_terms_reason': _reason(
                lambda: TileCacheService().create_mbtiles(_request(no_terms, tmp / 'a.mbtiles'))
            ),
            'google_without_key_reason': _reason(
                lambda: TileCacheService().create_mbtiles(
                    _request(google_without_key, tmp / 'b.mbtiles')
                )
            ),
            'quota_reason': _reason(lambda: TileCacheService().create_mbtiles(quota_request)),
        }
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
