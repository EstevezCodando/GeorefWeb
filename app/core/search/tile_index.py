from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import cast

import cv2
import numpy as np
from numpy.typing import NDArray

from app.core.runtime import reject_mock_tile_source_if_disabled
from app.core.search.index import PatchInput
from app.core.search.mock_tiles import mock_tile_image
from app.core.tiling.fetcher import RateLimiter, TileFetcher
from app.core.tiling.math import iter_tiles, tile_bounds_epsg3857
from app.core.tiling.types import TileCoord, TileSource, TileSourceKind
from app.domain.geometry import Bounds

ImageArray = NDArray[np.uint8]


@dataclass(frozen=True, slots=True)
class TileReferenceIndexConfig:
    source_id: str
    kind: TileSourceKind
    url_template: str
    bounds: Bounds
    zoom: int
    accepted_terms: bool
    max_tiles: int = 128
    timeout_seconds: float = 10.0
    retries: int = 1
    min_interval_seconds: float = 0.0
    user_agent: str = "georref-saas-location-search/0.1"
    provider: str | None = None
    allow_demo: bool = False


def build_tile_patch_inputs(config: TileReferenceIndexConfig) -> tuple[PatchInput, ...]:
    reject_mock_tile_source_if_disabled(config.url_template, allow_demo=config.allow_demo)
    coords = iter_tiles(config.bounds, config.zoom, config.zoom)
    if len(coords) > config.max_tiles:
        msg = f"Cota excedida: {len(coords)} tiles solicitados > limite {config.max_tiles}."
        raise ValueError(msg)
    source = TileSource(
        id=config.source_id,
        kind=config.kind,
        url_template=config.url_template,
        accepted_terms=config.accepted_terms,
        provider=config.provider,
    )
    fetcher = TileFetcher(
        source=source,
        timeout_seconds=config.timeout_seconds,
        retries=config.retries,
        user_agent=config.user_agent,
        rate_limiter=RateLimiter(config.min_interval_seconds),
    )
    patches: list[PatchInput] = []
    for coord in coords:
        image: ImageArray | None
        if _is_mock_template(config.url_template):
            image = mock_tile_image(coord)
        else:
            image = _fetch_image(fetcher, coord)
        if image is None:
            continue
        patches.append(
            PatchInput(
                patch_id=f"{config.source_id}-z{coord.z}-x{coord.x}-y{coord.y}",
                image=image,
                bounds=tile_bounds_epsg3857(coord),
                source_id=config.source_id,
                zoom=coord.z,
                quality_score=_quality_score(image),
            )
        )
    if not patches:
        raise ValueError("Nenhum tile válido foi obtido para construir o índice real.")
    return tuple(patches)


def _is_mock_template(url_template: str) -> bool:
    return url_template.startswith("mock://") or url_template.startswith("fixture://")


def _fetch_image(fetcher: TileFetcher, coord: TileCoord) -> ImageArray | None:
    tile = fetcher.fetch(coord)
    if tile is None:
        return None
    buffer = np.frombuffer(tile.content, dtype=np.uint8)
    decoded = cv2.imdecode(buffer, cv2.IMREAD_COLOR)
    if decoded is None:
        return None
    rgb = cv2.cvtColor(decoded, cv2.COLOR_BGR2RGB)
    return cast(ImageArray, rgb)


def write_debug_patch_images(patches: tuple[PatchInput, ...], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for patch in patches:
        rgb = np.asarray(patch.image, dtype=np.uint8)
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        cv2.imwrite(str(output_dir / f"{patch.patch_id}.png"), bgr)


def _quality_score(image: ImageArray) -> float:
    gray = image.mean(axis=2) if image.ndim == 3 else image
    std = float(np.std(gray)) / 128.0
    return max(0.05, min(1.0, std))


__all__ = [
    "TileReferenceIndexConfig",
    "build_tile_patch_inputs",
    "write_debug_patch_images",
]
