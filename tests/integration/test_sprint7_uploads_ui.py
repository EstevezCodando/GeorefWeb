from __future__ import annotations

from pathlib import Path

from app.main import app
from fastapi.testclient import TestClient
from pytest import MonkeyPatch


def test_ui_index_is_served() -> None:
    client = TestClient(app)

    response = client.get('/ui/')

    assert response.status_code == 200
    assert 'Novo georreferenciamento' in response.text
    assert 'Upload de imagens' in response.text
    assert 'Mapa para desenhar AOI' in response.text


def test_upload_image_fixture(tmp_path: Path, monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv('GEORREF_UPLOAD_DIR', str(tmp_path / 'uploads'))
    from app.core.config import get_settings

    get_settings.cache_clear()
    client = TestClient(app)

    response = client.post(
        '/api/v1/uploads/images',
        files={'file': ('fixture.png', b'\x89PNG\r\n\x1a\nfixture', 'image/png')},
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload['asset_uri'].startswith('upload://')
    assert payload['filename'] == 'fixture.png'
    assert payload['size_bytes'] > 0


def test_upload_rejects_unsupported_content_type() -> None:
    client = TestClient(app)

    response = client.post(
        '/api/v1/uploads/images',
        files={'file': ('notes.txt', b'not an image', 'text/plain')},
    )

    assert response.status_code == 415
    assert 'Formato não suportado' in response.text
