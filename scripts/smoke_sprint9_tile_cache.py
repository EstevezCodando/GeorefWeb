from __future__ import annotations

import json
import sqlite3
import tempfile
import threading
from collections.abc import Iterator
from contextlib import closing, contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar

import cv2
import numpy as np
from app.core.reference import MBTilesRenderer
from app.core.tiling import TileCacheRequest, TileCacheService, TileSource, TileSourceKind
from app.domain.geometry import Bounds


def _png_tile() -> bytes:
    tile = np.zeros((256, 256, 3), dtype=np.uint8)
    tile[:, :] = (35, 120, 220)
    ok, encoded = cv2.imencode('.png', tile)
    if not ok:
        raise RuntimeError('Falha ao codificar tile PNG de teste.')
    return bytes(encoded)


class _SmokeTileHandler(BaseHTTPRequestHandler):
    requests: ClassVar[list[str]] = []
    user_agents: ClassVar[list[str]] = []

    def do_GET(self) -> None:
        self.__class__.requests.append(self.path)
        self.__class__.user_agents.append(self.headers.get('User-Agent', ''))
        self.send_response(200)
        self.send_header('Content-Type', 'image/png')
        self.end_headers()
        self.wfile.write(_png_tile())

    def log_message(self, format: str, *args: object) -> None:
        return


@contextmanager
def _tile_server() -> Iterator[str]:
    _SmokeTileHandler.requests = []
    _SmokeTileHandler.user_agents = []
    server = ThreadingHTTPServer(('127.0.0.1', 0), _SmokeTileHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = server.server_address
        yield f'http://{host}:{port}'
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()


def main() -> None:
    with (
        tempfile.TemporaryDirectory(prefix='georref_sprint9_') as tmp_dir,
        _tile_server() as base_url,
    ):
        output = Path(tmp_dir) / 'reference.mbtiles'
        source = TileSource(
            id='smoke-xyz',
            kind=TileSourceKind.XYZ,
            url_template=f'{base_url}/tiles/{{z}}/{{x}}/{{y}}.png',
            accepted_terms=True,
            name='Smoke XYZ local',
            provider='fake-local',
            attribution='Local smoke fixture',
        )
        request = TileCacheRequest(
            source=source,
            bounds=Bounds(minx=-170, miny=10, maxx=-100, maxy=60, crs='EPSG:4326'),
            zoom_min=1,
            zoom_max=1,
            output_path=str(output),
            max_tiles=8,
            max_mb=16,
            retries=0,
            user_agent='georref-smoke-sprint9/1.0',
        )
        summary = TileCacheService().create_mbtiles(request)
        rendered = MBTilesRenderer(output, zoom=1, max_tiles=4).render(
            request.bounds,
            width=64,
            height=32,
        )
        with closing(sqlite3.connect(output)) as connection:
            tile_count = connection.execute('SELECT COUNT(*) FROM tiles').fetchone()[0]
            metadata_count = connection.execute('SELECT COUNT(*) FROM metadata').fetchone()[0]
        print(
            json.dumps(
                {
                    'status': 'ok',
                    'mbtiles': str(output),
                    'written_tiles': summary.written_tiles,
                    'missing_tiles': summary.missing_tiles,
                    'tile_count': tile_count,
                    'metadata_count': metadata_count,
                    'render_shape': list(rendered.image.shape),
                    'user_agent': _SmokeTileHandler.user_agents[0],
                },
                ensure_ascii=False,
                sort_keys=True,
            )
        )


if __name__ == '__main__':
    main()
