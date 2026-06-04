from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Literal, TypedDict, cast

import numpy as np
import rasterio  # type: ignore[import-untyped]
from numpy.typing import NDArray
from rasterio.enums import ColorInterp  # type: ignore[import-untyped]
from rasterio.transform import Affine  # type: ignore[import-untyped]

from app.core.cv.image_utils import ensure_uint8_image
from app.domain.geometry import Bounds


class CogValidationResult(TypedDict):
    path: str
    readable: bool
    driver: str
    crs: str | None
    width: int
    height: int
    count: int
    tiled: bool
    block_shapes: list[tuple[int, int]]
    overviews: list[list[int]]
    checksum: str | None
    gdalinfo_available: bool
    gdalinfo_valid: bool | None
    errors: list[str]


def export_cog(
    image: NDArray[Any],
    output_path: str | Path,
    bounds: Bounds,
    *,
    blocksize: int = 512,
    compress: Literal["DEFLATE", "LZW", "ZSTD", "JPEG"] = "DEFLATE",
) -> Path:
    """Exporta imagem como Cloud Optimized GeoTIFF usando o driver COG do GDAL."""
    if blocksize <= 0:
        msg = "blocksize deve ser positivo."
        raise ValueError(msg)
    normalized = ensure_uint8_image(image)
    height, width = normalized.shape[:2]
    if height <= 0 or width <= 0:
        msg = "Imagem vazia não pode ser exportada como COG."
        raise ValueError(msg)
    data = _image_to_bands(normalized)
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    transform = Affine.translation(bounds.minx, bounds.maxy) * Affine.scale(
        bounds.width / width,
        -bounds.height / height,
    )
    with rasterio.open(
        path,
        "w",
        driver="COG",
        height=height,
        width=width,
        count=int(data.shape[0]),
        dtype="uint8",
        crs=bounds.crs,
        transform=transform,
        BLOCKSIZE=blocksize,
        COMPRESS=compress,
        OVERVIEWS="AUTO",
        RESAMPLING="NEAREST",
        BIGTIFF="IF_SAFER",
    ) as dataset:
        dataset.write(data)
        if int(data.shape[0]) == 4:
            dataset.colorinterp = (
                ColorInterp.red,
                ColorInterp.green,
                ColorInterp.blue,
                ColorInterp.alpha,
            )
    return path


def validate_cog(path: str | Path) -> CogValidationResult:
    """Valida propriedades práticas de COG com Rasterio e `gdalinfo` quando disponível."""
    output_path = Path(path)
    errors: list[str] = []
    gdalinfo_available = shutil.which("gdalinfo") is not None
    gdalinfo_valid: bool | None = None
    with rasterio.open(output_path) as dataset:
        block_shapes = [
            (int(shape[0]), int(shape[1]))
            for shape in dataset.block_shapes
        ]
        overviews = [list(dataset.overviews(index)) for index in range(1, dataset.count + 1)]
        driver = str(dataset.driver)
        tiled = bool(dataset.is_tiled)
        if dataset.crs is None:
            errors.append("COG sem CRS.")
        if not tiled:
            errors.append("COG sem tiling interno.")
        if dataset.width >= 512 or dataset.height >= 512:
            if not any(len(levels) > 0 for levels in overviews):
                errors.append("COG sem overviews para raster grande.")
        checksum = str(dataset.checksum(1)) if dataset.count >= 1 else None
        result: CogValidationResult = {
            "path": str(output_path),
            "readable": True,
            "driver": driver,
            "crs": dataset.crs.to_string() if dataset.crs is not None else None,
            "width": int(dataset.width),
            "height": int(dataset.height),
            "count": int(dataset.count),
            "tiled": tiled,
            "block_shapes": block_shapes,
            "overviews": overviews,
            "checksum": checksum,
            "gdalinfo_available": gdalinfo_available,
            "gdalinfo_valid": gdalinfo_valid,
            "errors": errors,
        }
    if gdalinfo_available:
        completed = subprocess.run(
            ["gdalinfo", "-json", str(output_path)],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
        if completed.returncode == 0:
            payload = json.loads(completed.stdout)
            gdalinfo_valid = bool(payload.get("driverShortName"))
        else:
            gdalinfo_valid = False
            errors.append("gdalinfo não conseguiu ler o COG.")
        result["gdalinfo_valid"] = gdalinfo_valid
        result["errors"] = errors
    return result


def _image_to_bands(image: NDArray[Any]) -> NDArray[np.uint8]:
    normalized = ensure_uint8_image(image)
    if normalized.ndim == 2:
        reshaped = normalized.reshape(1, normalized.shape[0], normalized.shape[1])
        return cast(NDArray[np.uint8], reshaped)
    return np.moveaxis(normalized, -1, 0)


__all__ = ["CogValidationResult", "export_cog", "validate_cog"]
