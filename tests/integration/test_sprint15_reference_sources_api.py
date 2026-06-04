from __future__ import annotations

from app.main import app
from fastapi.testclient import TestClient


def test_reference_sources_api_exposes_google_bing_and_disclaimer() -> None:
    client = TestClient(app)

    response = client.get('/api/v1/reference-sources')

    assert response.status_code == 200
    payload = response.json()
    ids = {source['id'] for source in payload['sources']}
    assert 'google_satellite_xyz' in ids
    assert 'bing_satellite_quadkey' in ids
    assert 'responsável' in payload['disclaimer']


def test_reference_source_validate_accepts_google_after_terms() -> None:
    client = TestClient(app)
    reference = {
        'source_id': 'google_satellite_xyz',
        'type': 'xyz',
        'uri': 'xyz://google-satellite',
    }

    blocked = client.post(
        '/api/v1/reference-sources/validate',
        json={'reference': reference, 'accepted_terms': False},
    )
    accepted = client.post(
        '/api/v1/reference-sources/validate',
        json={'reference': reference, 'accepted_terms': True},
    )

    assert blocked.status_code == 200
    assert blocked.json()['valid'] is False
    assert accepted.status_code == 200
    assert accepted.json()['valid'] is True
