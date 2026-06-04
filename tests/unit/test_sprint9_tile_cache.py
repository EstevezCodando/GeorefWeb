from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar

import cv2
import numpy as np
import pytest
from app.core.reference import MBTilesRenderer
from app.core.tiling import (
    TileCacheError,
    TileCacheRequest,
    TileCacheService,
    TileSource,
    TileSourceKind,
)
from app.domain.geometry import Bounds


def _png_tile(color: tuple[int, int, int] = (10, 120, 240)) -> bytes:
    tile = np.zeros((256, 256, 3), dtype=np.uint8)
    tile[:, :] = color
    ok, encoded = cv2.imencode('.png', tile)
    assert ok
    return bytes(encoded)


class _TileHandler(BaseHTTPRequestHandler):
    body: ClassVar[bytes] = _png_tile()
    content_type: ClassVar[str] = 'image/png'
    status_code: ClassVar[int] = 200
    requests: ClassVar[list[str]] = []
    user_agents: ClassVar[list[str]] = []

    def do_GET(self) -> None:
        self.__class__.requests.append(self.path)
        self.__class__.user_agents.append(self.headers.get('User-Agent', ''))
        self.send_response(self.__class__.status_code)
        self.send_header('Content-Type', self.__class__.content_type)
        self.end_headers()
        if self.__class__.status_code != 404:
            self.wfile.write(self.__class__.body)

    def log_message(self, format: str, *args: object) -> None:
        return


@pytest.fixture()
def tile_server() -> Iterator[str]:
    _TileHandler.body = _png_tile()
    _TileHandler.content_type = 'image/png'
    _TileHandler.status_code = 200
    _TileHandler.requests = []
    _TileHandler.user_agents = []
    server = ThreadingHTTPServer(('127.0.0.1', 0), _TileHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    yield f'http://{host}:{port}'
    server.shutdown()
    thread.join(timeout=5)
    server.server_close()


def _request(tile_server: str, output: Path, *, max_tiles: int = 8) -> TileCacheRequest:
    source = TileSource(
        id='fake-xyz',
        kind=TileSourceKind.XYZ,
        url_template=f'{tile_server}/tiles/{{z}}/{{x}}/{{y}}.png',
        accepted_terms=True,
        name='Fonte fake CI',
        provider='fake-local',
        attribution='Fixture local',
    )
    return TileCacheRequest(
        source=source,
        bounds=Bounds(minx=-170, miny=10, maxx=-100, maxy=60, crs='EPSG:4326'),
        zoom_min=1,
        zoom_max=1,
        output_path=str(output),
        max_tiles=max_tiles,
        max_mb=16,
        retries=0,
        user_agent='georref-test-agent/1.0',
    )


def test_xyz_tile_cache_writes_mbtiles_readable_by_renderer(
    tile_server: str,
    tmp_path: Path,
) -> None:
    output = tmp_path / 'reference.mbtiles'
    summary = TileCacheService().create_mbtiles(_request(tile_server, output))

    assert summary.written_tiles == 1
    assert summary.missing_tiles == 0
    assert output.exists()
    assert _TileHandler.user_agents == ['georref-test-agent/1.0']

    rendered = MBTilesRenderer(output, zoom=1, max_tiles=4).render(
        Bounds(minx=-170, miny=10, maxx=-100, maxy=60, crs='EPSG:4326'),
        width=64,
        height=32,
    )
    assert rendered.image.shape == (32, 64, 3)
    assert rendered.source_type == 'mbtiles'


def test_cache_rejects_when_terms_not_accepted(tile_server: str, tmp_path: Path) -> None:
    source = TileSource(
        id='no-terms',
        kind=TileSourceKind.XYZ,
        url_template=f'{tile_server}/{{z}}/{{x}}/{{y}}.png',
        accepted_terms=False,
    )
    request = TileCacheRequest(
        source=source,
        bounds=Bounds(minx=-170, miny=10, maxx=-100, maxy=60, crs='EPSG:4326'),
        zoom_min=1,
        zoom_max=1,
        output_path=str(tmp_path / 'blocked.mbtiles'),
    )

    with pytest.raises(TileCacheError, match='aceite'):
        TileCacheService().create_mbtiles(request)


def test_cache_allows_google_or_bing_after_user_terms(tile_server: str, tmp_path: Path) -> None:
    source = TileSource(
        id='google-user-source',
        kind=TileSourceKind.XYZ,
        url_template=f'{tile_server}/{{z}}/{{x}}/{{y}}.png',
        accepted_terms=True,
        provider='Google Satellite',
    )
    request = TileCacheRequest(
        source=source,
        bounds=Bounds(minx=-170, miny=10, maxx=-100, maxy=60, crs='EPSG:4326'),
        zoom_min=1,
        zoom_max=1,
        output_path=str(tmp_path / 'google.mbtiles'),
        max_tiles=4,
        retries=0,
    )

    summary = TileCacheService().create_mbtiles(request)

    assert summary.written_tiles == 1


def test_cache_enforces_quota_before_network(tile_server: str, tmp_path: Path) -> None:
    with pytest.raises(TileCacheError, match='Cota excedida'):
        source_request = _request(tile_server, tmp_path / 'quota.mbtiles', max_tiles=1)
        large_request = TileCacheRequest(
            source=source_request.source,
            bounds=Bounds(minx=-180, miny=-80, maxx=180, maxy=80, crs='EPSG:4326'),
            zoom_min=1,
            zoom_max=1,
            output_path=source_request.output_path,
            max_tiles=1,
            retries=0,
        )
        TileCacheService().create_mbtiles(large_request)
    assert _TileHandler.requests == []


def test_cache_rejects_invalid_content_type(tile_server: str, tmp_path: Path) -> None:
    _TileHandler.content_type = 'text/plain'

    with pytest.raises(TileCacheError, match='Content-Type inválido'):
        TileCacheService().create_mbtiles(_request(tile_server, tmp_path / 'invalid.mbtiles'))


def test_cache_records_missing_tiles_but_keeps_valid_mbtiles_schema(
    tile_server: str,
    tmp_path: Path,
) -> None:
    _TileHandler.status_code = 404
    output = tmp_path / 'missing.mbtiles'
    summary = TileCacheService().create_mbtiles(_request(tile_server, output))

    assert summary.written_tiles == 0
    assert summary.missing_tiles == 1
    with closing(sqlite3.connect(output)) as connection:
        metadata_count = connection.execute('SELECT COUNT(*) FROM metadata').fetchone()[0]
        tile_count = connection.execute('SELECT COUNT(*) FROM tiles').fetchone()[0]
    assert metadata_count > 0
    assert tile_count == 0
    rendered = MBTilesRenderer(output, zoom=1, max_tiles=4).render(
        Bounds(minx=-170, miny=10, maxx=-100, maxy=60, crs='EPSG:4326'),
        width=64,
        height=32,
    )
    assert rendered.image.shape == (32, 64, 3)


def test_wms_cache_uses_getmap_query(tile_server: str, tmp_path: Path) -> None:
    source = TileSource(
        id='fake-wms',
        kind=TileSourceKind.WMS,
        url_template=f'{tile_server}/wms',
        accepted_terms=True,
        layers='layer_a',
        provider='fake-local',
    )
    request = TileCacheRequest(
        source=source,
        bounds=Bounds(minx=-170, miny=10, maxx=-100, maxy=60, crs='EPSG:4326'),
        zoom_min=1,
        zoom_max=1,
        output_path=str(tmp_path / 'wms.mbtiles'),
        max_tiles=4,
        retries=0,
    )
    summary = TileCacheService().create_mbtiles(request)

    assert summary.written_tiles == 1
    assert 'SERVICE=WMS' in _TileHandler.requests[0]
    assert 'REQUEST=GetMap' in _TileHandler.requests[0]
