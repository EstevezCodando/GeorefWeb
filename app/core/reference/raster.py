from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import rasterio  # type: ignore[import-untyped]
from rasterio.windows import from_bounds  # type: ignore[import-untyped]

from app.core.reference.normalization import bands_first_to_rgb
from app.core.reference.types import ReferenceRenderError, RenderedReference
from app.domain.geometry import Bounds


def _validate_dimensions(width: int, height: int, max_pixels: int) -> None:
    if width <= 0 or height <= 0:
        msg = "Dimensões de renderização devem ser positivas."
        raise ReferenceRenderError(msg)
    if width * height > max_pixels:
        msg = f"Renderização excede limite de pixels: {width * height} > {max_pixels}."
        raise ReferenceRenderError(msg)


@dataclass(frozen=True, slots=True)
class RasterWindowRenderer:
    """Renderiza janelas de GeoTIFF/COG local com Rasterio, sem QGIS."""

    raster_path: Path
    max_pixels: int = 25_000_000

    def __init__(self, raster_path: str | Path, max_pixels: int = 25_000_000) -> None:
        object.__setattr__(self, "raster_path", Path(raster_path))
        object.__setattr__(self, "max_pixels", max_pixels)

    def cache_key(self) -> str:
        return f"raster:{self.raster_path.resolve()}"

    def render(self, bounds: Bounds, width: int, height: int) -> RenderedReference:
        _validate_dimensions(width, height, self.max_pixels)
        if not self.raster_path.exists():
            msg = f"Raster de referência não encontrado: {self.raster_path}."
            raise ReferenceRenderError(msg)
        try:
            with rasterio.open(self.raster_path) as dataset:
                dataset_crs = dataset.crs.to_string() if dataset.crs else ""
                if not dataset_crs:
                    msg = "Raster de referência não possui CRS."
                    raise ReferenceRenderError(msg)
                if dataset_crs.upper() != bounds.crs.upper():
                    msg = (
                        "CRS da bbox não coincide com o CRS do raster: "
                        f"{bounds.crs!r} != {dataset_crs!r}."
                    )
                    raise ReferenceRenderError(msg)
                indexes = list(range(1, min(int(dataset.count), 3) + 1))
                if not indexes:
                    msg = "Raster de referência não possui bandas."
                    raise ReferenceRenderError(msg)
                window = from_bounds(
                    bounds.minx,
                    bounds.miny,
                    bounds.maxx,
                    bounds.maxy,
                    transform=dataset.transform,
                )
                data = dataset.read(
                    indexes=indexes,
                    window=window,
                    out_shape=(len(indexes), height, width),
                    boundless=True,
                    fill_value=0,
                )
        except ReferenceRenderError:
            raise
        except Exception as exc:
            msg = f"Falha ao renderizar raster de referência: {exc}."
            raise ReferenceRenderError(msg) from exc
        image = bands_first_to_rgb(data)
        return RenderedReference(
            image=image,
            bounds=bounds,
            crs=bounds.crs,
            pixel_size_x=bounds.width / width,
            pixel_size_y=bounds.height / height,
            color_space="RGB",
            source_type="raster",
            metadata={"path": str(self.raster_path)},
        )
