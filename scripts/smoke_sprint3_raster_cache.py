from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import rasterio
from app.core.reference.cache import CachedReferenceRenderer
from app.core.reference.raster import RasterWindowRenderer
from app.core.reference.types import ReferenceRenderer, RenderedReference
from app.domain.geometry import Bounds
from rasterio.transform import from_origin


@dataclass(slots=True)
class CountingRenderer:
    renderer: ReferenceRenderer
    calls: int = 0

    def cache_key(self) -> str:
        return self.renderer.cache_key()

    def render(self, bounds: Bounds, width: int, height: int) -> RenderedReference:
        self.calls += 1
        return self.renderer.render(bounds, width, height)


def create_test_raster(path: Path) -> None:
    width = 128
    height = 128

    band_r = np.tile(np.arange(width, dtype=np.uint8), (height, 1))
    band_g = np.tile(np.arange(height, dtype=np.uint8).reshape(height, 1), (1, width))
    band_b = np.full((height, width), 120, dtype=np.uint8)
    data = np.stack([band_r, band_g, band_b])

    transform = from_origin(0.0, 128.0, 1.0, 1.0)

    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=width,
        height=height,
        count=3,
        dtype="uint8",
        crs="EPSG:3857",
        transform=transform,
    ) as dataset:
        dataset.write(data)


def main() -> None:
    with TemporaryDirectory() as temp_dir:
        base_dir = Path(temp_dir)
        raster_path = base_dir / "reference.tif"
        cache_dir = base_dir / "reference-cache"

        create_test_raster(raster_path)

        bounds = Bounds(
            minx=10.0,
            miny=20.0,
            maxx=90.0,
            maxy=100.0,
            crs="EPSG:3857",
        )

        counting = CountingRenderer(RasterWindowRenderer(raster_path))
        cached = CachedReferenceRenderer(counting, cache_dir)

        first = cached.render(bounds, width=96, height=96)
        second = cached.render(bounds, width=96, height=96)

        print("renderer calls:", counting.calls)
        print("first shape:", first.image.shape)
        print("second shape:", second.image.shape)
        print("source type:", first.source_type)
        print("crs:", first.crs)
        print("pixel size:", first.pixel_size_x, first.pixel_size_y)
        print("cache files:", len(list(cache_dir.iterdir())))
        print("images equal:", bool(np.array_equal(first.image, second.image)))


if __name__ == "__main__":
    main()