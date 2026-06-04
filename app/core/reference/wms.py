from __future__ import annotations

from dataclasses import dataclass
from typing import Any, cast
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

import cv2
import numpy as np
from numpy.typing import NDArray

from app.core.reference.normalization import to_rgb_uint8
from app.core.reference.types import ReferenceRenderError, RenderedReference
from app.domain.geometry import Bounds


@dataclass(frozen=True, slots=True)
class WMSGetMapRenderer:
    """Renderizador WMS GetMap com timeout, retry e limite de pixels."""

    base_url: str
    layers: str
    styles: str = ""
    image_format: str = "image/png"
    version: str = "1.1.1"
    timeout_seconds: float = 10.0
    retries: int = 1
    max_pixels: int = 16_000_000

    def cache_key(self) -> str:
        return f"wms:{self.base_url}:{self.layers}:{self.styles}:{self.version}"

    def render(self, bounds: Bounds, width: int, height: int) -> RenderedReference:
        if width <= 0 or height <= 0:
            msg = "Dimensões de renderização devem ser positivas."
            raise ReferenceRenderError(msg)
        if width * height > self.max_pixels:
            msg = f"WMS GetMap excede limite de pixels: {width * height} > {self.max_pixels}."
            raise ReferenceRenderError(msg)
        url = self._build_url(bounds, width, height)
        content, content_type = self._fetch_with_retry(url)
        if not content_type.lower().startswith("image/"):
            msg = f"WMS retornou content-type inválido: {content_type!r}."
            raise ReferenceRenderError(msg)
        encoded = np.frombuffer(content, dtype=np.uint8)
        decoded = cast(NDArray[Any] | None, cv2.imdecode(encoded, cv2.IMREAD_UNCHANGED))
        if decoded is None:
            msg = "WMS retornou imagem inválida ou não decodificável."
            raise ReferenceRenderError(msg)
        image = to_rgb_uint8(decoded, input_order="BGR" if decoded.ndim == 3 else "RGB")
        return RenderedReference(
            image=image,
            bounds=bounds,
            crs=bounds.crs,
            pixel_size_x=bounds.width / width,
            pixel_size_y=bounds.height / height,
            color_space="RGB",
            source_type="wms",
            metadata={"url": url, "layers": self.layers},
        )

    def _build_url(self, bounds: Bounds, width: int, height: int) -> str:
        params: dict[str, str | int] = {
            "SERVICE": "WMS",
            "VERSION": self.version,
            "REQUEST": "GetMap",
            "LAYERS": self.layers,
            "STYLES": self.styles,
            "FORMAT": self.image_format,
            "WIDTH": width,
            "HEIGHT": height,
            "BBOX": f"{bounds.minx},{bounds.miny},{bounds.maxx},{bounds.maxy}",
        }
        crs_key = "CRS" if self.version.startswith("1.3") else "SRS"
        params[crs_key] = bounds.crs
        separator = "&" if "?" in self.base_url else "?"
        return f"{self.base_url}{separator}{urlencode(params)}"

    def _fetch_with_retry(self, url: str) -> tuple[bytes, str]:
        attempts = max(1, self.retries + 1)
        last_error: Exception | None = None
        for _ in range(attempts):
            try:
                with urlopen(url, timeout=self.timeout_seconds) as response:
                    headers: Any = response.headers
                    content_type = str(headers.get("Content-Type", "application/octet-stream"))
                    return response.read(), content_type
            except HTTPError as exc:
                msg = f"WMS retornou HTTP {exc.code}."
                raise ReferenceRenderError(msg) from exc
            except (TimeoutError, URLError, OSError) as exc:
                last_error = exc
        msg = f"Falha ao acessar WMS após {attempts} tentativa(s): {last_error}."
        raise ReferenceRenderError(msg)


__all__ = ["WMSGetMapRenderer"]
