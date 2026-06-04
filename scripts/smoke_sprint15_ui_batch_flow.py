from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.setdefault('GEORREF_JOB_REPOSITORY_BACKEND', 'json')
os.environ.setdefault('GEORREF_JOB_REPOSITORY_DIR', str(Path('.smoke-workdir/jobs').resolve()))
os.environ.setdefault('GEORREF_UPLOAD_DIR', str(Path('.smoke-workdir/uploads').resolve()))
os.environ.setdefault('GEORREF_ARTIFACT_DIR', str(Path('.smoke-workdir/artifacts').resolve()))
os.environ.setdefault('GEORREF_CELERY_TASK_ALWAYS_EAGER', 'true')



def main() -> None:
    from app.main import app
    from fastapi.testclient import TestClient

    with TemporaryDirectory(prefix='georref_sprint15_ui_') as tmp_dir:
        tmp = Path(tmp_dir)
        client = TestClient(app)
        index = client.get('/ui/')
        sources = client.get('/api/v1/reference-sources')
        assert index.status_code == 200
        assert sources.status_code == 200
        fixture = b'\x89PNG\r\n\x1a\nfixture'
        first = client.post(
            '/api/v1/uploads/images',
            files={'file': ('a.png', fixture, 'image/png')},
        )
        second = client.post(
            '/api/v1/uploads/images',
            files={'file': ('b.png', fixture, 'image/png')},
        )
        assert first.status_code == 201
        assert second.status_code == 201
        first_payload = first.json()
        second_payload = second.json()
        blocked = client.post(
            '/api/v1/georeferencing/jobs',
            json={
                'idempotency_key': 'sprint15-blocked',
                'images': [first_payload['asset_uri']],
                'reference': {
                    'source_id': 'google_satellite_xyz',
                    'type': 'xyz',
                    'uri': 'xyz://google-satellite',
                },
                'aoi': {
                    'crs': 'EPSG:4326',
                    'geometry': {
                        'type': 'Polygon',
                        'coordinates': [
                            [[-48, -16], [-47, -16], [-47, -15], [-48, -15], [-48, -16]],
                        ],
                    },
                },
                'config': {'mode': 'balanced', 'accepted_reference_terms': False},
            },
        )
        print(
            json.dumps(
                {
                    'status': 'ok',
                    'ui_served': 'UI operacional v2' in index.text,
                    'source_count': len(sources.json()['sources']),
                    'uploaded': [first_payload['asset_uri'], second_payload['asset_uri']],
                    'blocked_without_terms_status': blocked.status_code,
                    'blocked_without_terms_detail': blocked.json().get('detail'),
                    'blocked_without_terms': blocked.status_code == 422,
                    'tmp': str(tmp),
                },
                ensure_ascii=False,
                sort_keys=True,
            )
        )


if __name__ == '__main__':
    main()
