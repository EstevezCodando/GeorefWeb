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
    from app.core.config import get_settings
    from app.main import app
    from fastapi.testclient import TestClient

    with TemporaryDirectory(prefix='georref_sprint15_guardrails_') as tmp_dir:
        tmp = Path(tmp_dir)
        get_settings.cache_clear()
        client = TestClient(app)
        reference = {
            'source_id': 'google_satellite_xyz',
            'type': 'xyz',
            'kind': 'xyz',
            'uri': 'xyz://google-satellite',
            'url_template': 'https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}',
            'provider': 'Google',
            'accepted_terms': True,
        }
        aoi = {
            'crs': 'EPSG:4326',
            'geometry': {
                'type': 'Polygon',
                'coordinates': [[[-48, -16], [-47, -16], [-47, -15], [-48, -15], [-48, -16]]],
            },
        }
        blocked = client.post(
            '/api/v1/georeferencing/jobs',
            json={
                'idempotency_key': 'sprint15-no-terms-smoke',
                'images': ['upload://img-1'],
                'reference': {**reference, 'accepted_terms': False},
                'aoi': aoi,
                'config': {'mode': 'balanced', 'accepted_reference_terms': False},
            },
        )
        accepted = client.post(
            '/api/v1/georeferencing/jobs',
            json={
                'idempotency_key': 'sprint15-real-source-smoke',
                'images': ['upload://img-1'],
                'reference': reference,
                'aoi': aoi,
                'config': {'mode': 'balanced', 'accepted_reference_terms': True},
            },
        )
        assert blocked.status_code == 422, blocked.text
        assert accepted.status_code == 202, accepted.text
        job_id = accepted.json()['job_id']
        job = client.get(f'/api/v1/jobs/{job_id}')
        artifacts = client.get(f'/api/v1/jobs/{job_id}/artifacts')
        assert job.status_code == 200, job.text
        assert artifacts.status_code == 200, artifacts.text
        artifact_names = {artifact['name'] for artifact in artifacts.json()['artifacts']}
        result = job.json()['result_payload']
        assert job.json()['status'] == 'failed'
        assert artifact_names == {'job_report.json'}
        assert result['artifact_origin'] == 'no_synthetic_georeferencing_output'
        print(
            json.dumps(
                {
                    'status': 'ok',
                    'blocked_without_terms': True,
                    'accepted_with_terms_status': job.json()['status'],
                    'artifact_names': sorted(artifact_names),
                    'artifact_origin': result['artifact_origin'],
                    'tmp': str(tmp),
                },
                ensure_ascii=False,
                sort_keys=True,
            )
        )


if __name__ == '__main__':
    main()
