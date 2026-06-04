from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.core.tiling.math import tile_bounds_epsg3857, tile_coord_to_quadkey
from app.core.tiling.types import CachedTile, TileCacheError, TileCoord, TileSource, TileSourceKind


@dataclass(slots=True)
class RateLimiter:
    min_interval_seconds: float = 0.0
    _last_request_at: float | None = field(default=None, init=False)

    def wait(self) -> None:
        if self.min_interval_seconds <= 0:
            return
        now = time.monotonic()
        if self._last_request_at is not None:
            elapsed = now - self._last_request_at
            remaining = self.min_interval_seconds - elapsed
            if remaining > 0:
                time.sleep(remaining)
        self._last_request_at = time.monotonic()


@dataclass(frozen=True, slots=True)
class TileFetcher:
    source: TileSource
    timeout_seconds: float = 10.0
    retries: int = 1
    backoff_seconds: float = 0.05
    user_agent: str = "georref-saas/0.1 (+https://example.invalid/georref)"
    rate_limiter: RateLimiter = field(default_factory=RateLimiter)

    def build_url(self, coord: TileCoord) -> str:
        if self.source.kind in {TileSourceKind.XYZ, TileSourceKind.WMTS}:
            return self.source.url_template.format(
                z=coord.z,
                x=coord.x,
                y=coord.y,
                q=tile_coord_to_quadkey(coord),
                api_key=self.source.api_key or "",
            )
        if self.source.kind == TileSourceKind.QUADKEY:
            return self.source.url_template.format(
                z=coord.z,
                x=coord.x,
                y=coord.y,
                q=tile_coord_to_quadkey(coord),
                api_key=self.source.api_key or "",
            )
        bounds = tile_bounds_epsg3857(coord)
        params: dict[str, str | int] = {
            "SERVICE": "WMS",
            "VERSION": self.source.version,
            "REQUEST": "GetMap",
            "LAYERS": self.source.layers or "",
            "STYLES": self.source.styles,
            "FORMAT": self.source.image_format,
            "WIDTH": 256,
            "HEIGHT": 256,
            "BBOX": f"{bounds.minx},{bounds.miny},{bounds.maxx},{bounds.maxy}",
        }
        params["CRS" if self.source.version.startswith("1.3") else "SRS"] = bounds.crs
        separator = "&" if "?" in self.source.url_template else "?"
        return f"{self.source.url_template}{separator}{urlencode(params)}"

    def fetch(self, coord: TileCoord) -> CachedTile | None:
        url = self.build_url(coord)
        attempts = max(1, self.retries + 1)
        last_error: Exception | None = None
        for attempt in range(attempts):
            try:
                self.rate_limiter.wait()
                headers = {"User-Agent": self.user_agent, **self.source.headers}
                request = Request(url, headers=headers)
                with urlopen(request, timeout=self.timeout_seconds) as response:
                    response_headers: Any = response.headers
                    content_type = str(
                        response_headers.get("Content-Type", "application/octet-stream")
                    )
                    if not content_type.lower().startswith("image/"):
                        raise TileCacheError(
                            f"Content-Type inválido para tile {coord}: {content_type!r}."
                        )
                    return CachedTile(
                        coord=coord,
                        content=response.read(),
                        content_type=content_type,
                        url=url,
                    )
            except HTTPError as exc:
                if exc.code == 404:
                    return None
                last_error = exc
            except TileCacheError:
                raise
            except (TimeoutError, URLError, OSError) as exc:
                last_error = exc
            if attempt + 1 < attempts and self.backoff_seconds > 0:
                time.sleep(self.backoff_seconds * (2**attempt))
        raise TileCacheError(
            f"Falha ao baixar tile {coord} após {attempts} tentativa(s): {last_error}."
        )


__all__ = ["RateLimiter", "TileFetcher"]
