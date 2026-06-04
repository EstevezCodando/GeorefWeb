from __future__ import annotations

import socket
import threading
import time
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

import pytest
import uvicorn
from app.main import app

pytestmark = pytest.mark.e2e


def _free_port() -> int:
    with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as sock:
        sock.bind(('127.0.0.1', 0))
        return int(sock.getsockname()[1])


@pytest.fixture(scope='module')
def live_server() -> Iterator[str]:
    port = _free_port()
    config = uvicorn.Config(app, host='127.0.0.1', port=port, log_level='warning')
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    base_url = f'http://127.0.0.1:{port}'
    deadline = time.time() + 10
    while time.time() < deadline and not server.started:
        time.sleep(0.05)
    if not server.started:
        raise RuntimeError('Servidor de teste não iniciou.')
    yield base_url
    server.should_exit = True
    thread.join(timeout=5)


def test_minimal_ui_flow_with_mocked_job(live_server: str, tmp_path: Path) -> None:
    playwright = pytest.importorskip('playwright.sync_api')

    image_path = tmp_path / 'fixture.png'
    image_path.write_bytes(b'\x89PNG\r\n\x1a\nfixture')

    with playwright.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as exc:  # pragma: no cover - depends on local browser install
            pytest.skip(f'Chromium do Playwright indisponível: {exc}')
        page = browser.new_page()

        page.route(
            '**/api/v1/uploads/images',
            lambda route: route.fulfill(
                status=201,
                content_type='application/json',
                body=(
                    '{"upload_id":"u1","asset_uri":"upload://u1",'
                    '"filename":"fixture.png","content_type":"image/png","size_bytes":15}'
                ),
            ),
        )
        page.route(
            '**/api/v1/georeferencing/jobs',
            lambda route: route.fulfill(
                status=202,
                content_type='application/json',
                body='{"job_id":"job-ui-1","status":"succeeded"}',
            ),
        )
        page.route(
            '**/api/v1/jobs/job-ui-1',
            lambda route: route.fulfill(
                status=200,
                content_type='application/json',
                body=(
                    '{"job_id":"job-ui-1","kind":"georeference","status":"succeeded",'
                    '"request_payload":{},"result_payload":{"artifact_count":2},'
                    '"error_message":null,"artifacts":[],"created_at":"2026-01-01T00:00:00Z",'
                    '"updated_at":"2026-01-01T00:00:00Z"}'
                ),
            ),
        )
        page.route(
            '**/api/v1/jobs/job-ui-1/artifacts',
            lambda route: route.fulfill(
                status=200,
                content_type='application/json',
                body=(
                    '{"job_id":"job-ui-1","artifacts":['
                    '{"name":"georeferenced_output.cog.tif","uri":"/tmp/a",'
                    '"media_type":"image/tiff","size_bytes":2048,'
                    '"created_at":"2026-01-01T00:00:00Z"}]}'
                ),
            ),
        )

        page.goto(f'{live_server}/ui/')
        page.wait_for_selector('#reference-source', state='visible')
        page.wait_for_selector('#reference-source option[value="custom_xyz"]', state='attached')
        page.locator('#reference-source').select_option('custom_xyz')
        page.wait_for_selector('#custom-reference-url', state='visible')
        page.locator('#custom-reference-url').fill(
            'https://example.invalid/tiles/{z}/{x}/{y}.png'
        )
        page.locator('#image-input').set_input_files(str(image_path))
        page.get_by_label('Declaro que sou responsável').check()
        page.get_by_role('button', name='Desenhar AOI').click()
        box = page.get_by_label('Mapa para desenhar AOI').bounding_box()
        assert box is not None
        page.mouse.move(box['x'] + 80, box['y'] + 80)
        page.mouse.down()
        page.mouse.move(box['x'] + 260, box['y'] + 220)
        page.mouse.up()
        page.get_by_role("button", name="Criar job", exact=True).click()

        page.get_by_text('Job criado com sucesso.').wait_for(timeout=5000)
        expect = playwright.expect
        expect(page.get_by_label('Lote e jobs').get_by_text('job-ui-1')).to_be_visible()
        expect(page.locator('#result-job-id')).to_have_text('job-ui-1')
        expect(page.get_by_text('georeferenced_output.cog.tif')).to_be_visible()
        browser.close()
