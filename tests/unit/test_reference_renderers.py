from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.error import URLError

import cv2
import numpy as np
import pytest
import rasterio  # type: ignore[import-untyped]
from app.core.reference import (
    CachedReferenceRenderer,
    MBTilesRenderer,
    RasterWindowRenderer,
    ReferenceRenderError,
    RenderedReference,
    WMSGetMapRenderer,
)
from app.core.reference.wms import WMSGetMapRenderer as WMSModuleRenderer
from app.domain.geometry import Bounds
from rasterio.transform import from_origin  # type: ignore[import-untyped]


def _write_test_raster(path: Path) -> None:
    data = np.zeros((3, 20, 20), dtype=np.uint8)
    data[0] = np.arange(400, dtype=np.uint16).reshape(20, 20) % 255
    data[1] = 120
    data[2] = 240
    transform = from_origin(0.0, 100.0, 5.0, 5.0)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=20,
        width=20,
        count=3,
        dtype="uint8",
        crs="EPSG:3857",
        transform=transform,
    ) as dataset:
        dataset.write(data)


def test_raster_window_renderer_reads_bbox(tmp_path: Path) -> None:
    raster_path = tmp_path / "reference.tif"
    _write_test_raster(raster_path)
    renderer = RasterWindowRenderer(raster_path)

    bounds = Bounds(minx=10, miny=20, maxx=70, maxy=80, crs="EPSG:3857")
    rendered = renderer.render(bounds=bounds, width=32, height=16)

    assert rendered.image.shape == (16, 32, 3)
    assert rendered.color_space == "RGB"
    assert rendered.source_type == "raster"
    assert rendered.bounds == bounds
    assert rendered.pixel_size_x == pytest.approx(60 / 32)
    assert rendered.pixel_size_y == pytest.approx(60 / 16)


def test_raster_window_renderer_rejects_crs_mismatch(tmp_path: Path) -> None:
    raster_path = tmp_path / "reference.tif"
    _write_test_raster(raster_path)
    renderer = RasterWindowRenderer(raster_path)

    bounds = Bounds(minx=-10, miny=-10, maxx=10, maxy=10, crs="EPSG:4326")
    with pytest.raises(ReferenceRenderError, match="CRS da bbox"):
        renderer.render(bounds=bounds, width=16, height=16)


def _png_tile(color: tuple[int, int, int]) -> bytes:
    tile = np.zeros((256, 256, 3), dtype=np.uint8)
    tile[:, :] = color
    ok, encoded = cv2.imencode(".png", tile)
    assert ok
    return bytes(encoded)


def _write_minimal_mbtiles(path: Path) -> None:
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE metadata (name TEXT, value TEXT)")
        connection.execute(
            "CREATE TABLE tiles (zoom_level INTEGER, tile_column INTEGER, "
            "tile_row INTEGER, tile_data BLOB)"
        )
        connection.execute("INSERT INTO metadata VALUES ('format', 'png')")
        # XYZ tile z=1/x=0/y=0 is stored as TMS row 1 in MBTiles.
        connection.execute(
            "INSERT INTO tiles VALUES (?, ?, ?, ?)",
            (1, 0, 1, _png_tile((10, 120, 240))),
        )
        connection.commit()


def test_mbtiles_renderer_stitches_tile(tmp_path: Path) -> None:
    mbtiles_path = tmp_path / "reference.mbtiles"
    _write_minimal_mbtiles(mbtiles_path)
    renderer = MBTilesRenderer(mbtiles_path, zoom=1, max_tiles=4)
    bounds = Bounds(minx=-170, miny=10, maxx=-100, maxy=60, crs="EPSG:4326")

    rendered = renderer.render(bounds=bounds, width=64, height=32)

    assert rendered.image.shape == (32, 64, 3)
    assert rendered.bounds == bounds
    assert rendered.source_type == "mbtiles"
    assert rendered.metadata["zoom"] == 1


def test_mbtiles_renderer_enforces_tile_limit(tmp_path: Path) -> None:
    mbtiles_path = tmp_path / "reference.mbtiles"
    _write_minimal_mbtiles(mbtiles_path)
    renderer = MBTilesRenderer(mbtiles_path, zoom=3, max_tiles=1)
    bounds = Bounds(minx=-180, miny=-80, maxx=180, maxy=80, crs="EPSG:4326")

    with pytest.raises(ReferenceRenderError, match="Quantidade de tiles"):
        renderer.render(bounds=bounds, width=64, height=64)


@dataclass(slots=True)
class _FakeHeaders:
    content_type: str

    def get(self, key: str, default: str) -> str:
        if key.lower() == "content-type":
            return self.content_type
        return default


class _FakeResponse:
    def __init__(self, body: bytes, content_type: str = "image/png") -> None:
        self.body = body
        self.headers = _FakeHeaders(content_type)

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return self.body


def _valid_png_response() -> bytes:
    image = np.zeros((10, 20, 3), dtype=np.uint8)
    image[:, :] = (50, 100, 150)
    ok, encoded = cv2.imencode(".png", image)
    assert ok
    return bytes(encoded)


def test_wms_getmap_renderer_valid_response(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    def fake_urlopen(url: str, timeout: float) -> _FakeResponse:
        captured["url"] = url
        captured["timeout"] = timeout
        return _FakeResponse(_valid_png_response())

    monkeypatch.setattr("app.core.reference.wms.urlopen", fake_urlopen)
    renderer = WMSGetMapRenderer(
        "https://example.test/wms",
        layers="test_layer",
        timeout_seconds=2.5,
    )
    bounds = Bounds(minx=0, miny=0, maxx=10, maxy=10, crs="EPSG:3857")

    rendered = renderer.render(bounds=bounds, width=20, height=10)

    assert rendered.image.shape == (10, 20, 3)
    assert rendered.source_type == "wms"
    assert "REQUEST=GetMap" in str(captured["url"])
    assert captured["timeout"] == 2.5


def test_wms_getmap_renderer_invalid_content_type(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_urlopen(url: str, timeout: float) -> _FakeResponse:
        return _FakeResponse(b"not an image", content_type="text/xml")

    monkeypatch.setattr("app.core.reference.wms.urlopen", fake_urlopen)
    renderer = WMSGetMapRenderer("https://example.test/wms", layers="test_layer")
    bounds = Bounds(minx=0, miny=0, maxx=10, maxy=10, crs="EPSG:3857")

    with pytest.raises(ReferenceRenderError, match="content-type"):
        renderer.render(bounds=bounds, width=20, height=10)


def test_wms_getmap_renderer_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_urlopen(url: str, timeout: float) -> _FakeResponse:
        raise TimeoutError("timeout")

    monkeypatch.setattr("app.core.reference.wms.urlopen", fake_urlopen)
    renderer = WMSModuleRenderer("https://example.test/wms", layers="test_layer", retries=0)
    bounds = Bounds(minx=0, miny=0, maxx=10, maxy=10, crs="EPSG:3857")

    with pytest.raises(ReferenceRenderError, match="Falha ao acessar WMS"):
        renderer.render(bounds=bounds, width=20, height=10)


def test_wms_getmap_renderer_network_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_urlopen(url: str, timeout: float) -> _FakeResponse:
        raise URLError("not found")

    monkeypatch.setattr("app.core.reference.wms.urlopen", fake_urlopen)
    renderer = WMSGetMapRenderer("https://example.test/wms", layers="test_layer", retries=0)
    bounds = Bounds(minx=0, miny=0, maxx=10, maxy=10, crs="EPSG:3857")

    with pytest.raises(ReferenceRenderError, match="Falha ao acessar WMS"):
        renderer.render(bounds=bounds, width=20, height=10)


@dataclass(slots=True)
class _CountingRenderer:
    calls: int = 0

    def cache_key(self) -> str:
        return "counting-renderer"

    def render(self, bounds: Bounds, width: int, height: int) -> RenderedReference:
        self.calls += 1
        image = np.full((height, width, 3), 128, dtype=np.uint8)
        return RenderedReference(
            image=image,
            bounds=bounds,
            crs=bounds.crs,
            pixel_size_x=bounds.width / width,
            pixel_size_y=bounds.height / height,
            color_space="RGB",
            source_type="fake",
        )


def test_cached_reference_renderer_reuses_render(tmp_path: Path) -> None:
    inner = _CountingRenderer()
    renderer = CachedReferenceRenderer(inner, tmp_path / "cache")
    bounds = Bounds(minx=0, miny=0, maxx=100, maxy=100, crs="EPSG:3857")

    first = renderer.render(bounds=bounds, width=8, height=8)
    second = renderer.render(bounds=bounds, width=8, height=8)

    assert inner.calls == 1
    assert np.array_equal(first.image, second.image)
    assert second.bounds == bounds
