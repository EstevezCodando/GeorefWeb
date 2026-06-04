from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import httpx
from httpx._types import RequestFiles

BASE_URL = os.environ.get('GEORREF_SMOKE_BASE_URL', 'http://127.0.0.1:8000')

JsonObject = dict[str, Any]


def request_json(
    client: httpx.Client,
    method: str,
    path: str,
    *,
    json_body: JsonObject | None = None,
    files: RequestFiles | None = None,
) -> JsonObject:
    response = client.request(method, f'{BASE_URL}{path}', json=json_body, files=files)
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise AssertionError(f'Resposta JSON não é objeto: {payload!r}')
    return payload


def main() -> None:
    with tempfile.TemporaryDirectory(prefix='georref_sprint7_') as tmp:
        image_path = Path(tmp) / 'fixture.png'
        image_path.write_bytes(b'\x89PNG\r\n\x1a\nsmoke-ui')

        with httpx.Client(timeout=30.0) as client:
            ui = client.get(f'{BASE_URL}/ui/')
            ui.raise_for_status()
            if 'Novo georreferenciamento' not in ui.text:
                raise AssertionError('UI não retornou a tela inicial esperada.')

            with image_path.open('rb') as file_obj:
                upload = request_json(
                    client,
                    'POST',
                    '/api/v1/uploads/images',
                    files={'file': ('fixture.png', file_obj, 'image/png')},
                )
            if not str(upload.get('asset_uri', '')).startswith('upload://'):
                raise AssertionError(f'Upload não retornou asset_uri válido: {upload}')

            job = request_json(
                client,
                'POST',
                '/api/v1/georeferencing/jobs',
                json_body={
                    'idempotency_key': f'smoke-sprint7-{int(time.time())}',
                    'images': [upload['asset_uri']],
                    'reference': {'type': 'raster', 'uri': 'asset://reference-smoke'},
                    'aoi': {
                        'crs': 'EPSG:4326',
                        'geometry': {
                            'type': 'Polygon',
                            'coordinates': [[
                                [-43.25, -22.95], [-43.15, -22.95],
                                [-43.15, -22.85], [-43.25, -22.85], [-43.25, -22.95],
                            ]],
                        },
                    },
                    'config': {'mode': 'fast', 'ui': 'sprint7-smoke'},
                },
            )
            job_id = str(job['job_id'])
            status = request_json(client, 'GET', f'/api/v1/jobs/{job_id}')
            artifacts = request_json(client, 'GET', f'/api/v1/jobs/{job_id}/artifacts')

        print(json.dumps({
            'status': 'ok',
            'ui': '/ui/',
            'upload': upload['asset_uri'],
            'job_id': job_id,
            'job_status': status['status'],
            'artifact_count': len(artifacts.get('artifacts', [])),
        }, ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        error_payload = {'status': 'error', 'error': str(exc)}
        print(json.dumps(error_payload, ensure_ascii=False), file=sys.stderr)
        raise
