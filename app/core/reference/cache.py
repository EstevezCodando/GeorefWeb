from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from app.core.reference.types import ReferenceRenderer, ReferenceRenderError, RenderedReference
from app.domain.geometry import Bounds


@dataclass(frozen=True, slots=True)
class CachedReferenceRenderer:
    """Cache local de renderizações por hash da fonte, bbox e dimensões."""

    renderer: ReferenceRenderer
    cache_dir: Path

    def __init__(self, renderer: ReferenceRenderer, cache_dir: str | Path) -> None:
        object.__setattr__(self, "renderer", renderer)
        object.__setattr__(self, "cache_dir", Path(cache_dir))

    def cache_key(self) -> str:
        return f"cache:{self.renderer.cache_key()}:{self.cache_dir.resolve()}"

    def render(self, bounds: Bounds, width: int, height: int) -> RenderedReference:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        key = self._render_hash(bounds, width, height)
        image_path = self.cache_dir / f"{key}.npy"
        metadata_path = self.cache_dir / f"{key}.json"
        if image_path.exists() and metadata_path.exists():
            return self._load(image_path, metadata_path)
        rendered = self.renderer.render(bounds, width, height)
        np.save(image_path, rendered.image)
        metadata = {
            "bounds": {
                "minx": rendered.bounds.minx,
                "miny": rendered.bounds.miny,
                "maxx": rendered.bounds.maxx,
                "maxy": rendered.bounds.maxy,
                "crs": rendered.bounds.crs,
            },
            "crs": rendered.crs,
            "pixel_size_x": rendered.pixel_size_x,
            "pixel_size_y": rendered.pixel_size_y,
            "color_space": rendered.color_space,
            "source_type": rendered.source_type,
            "metadata": rendered.metadata,
        }
        metadata_text = json.dumps(metadata, ensure_ascii=False, indent=2)
        metadata_path.write_text(metadata_text, encoding="utf-8")
        return rendered

    def _render_hash(self, bounds: Bounds, width: int, height: int) -> str:
        payload = {
            "renderer": self.renderer.cache_key(),
            "bounds": [bounds.minx, bounds.miny, bounds.maxx, bounds.maxy, bounds.crs],
            "width": width,
            "height": height,
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    @staticmethod
    def _load(image_path: Path, metadata_path: Path) -> RenderedReference:
        try:
            image = np.load(image_path)
            metadata: dict[str, Any] = json.loads(metadata_path.read_text(encoding="utf-8"))
            bounds_data = metadata["bounds"]
            bounds = Bounds(
                minx=float(bounds_data["minx"]),
                miny=float(bounds_data["miny"]),
                maxx=float(bounds_data["maxx"]),
                maxy=float(bounds_data["maxy"]),
                crs=str(bounds_data["crs"]),
            )
            return RenderedReference(
                image=image,
                bounds=bounds,
                crs=str(metadata["crs"]),
                pixel_size_x=float(metadata["pixel_size_x"]),
                pixel_size_y=float(metadata["pixel_size_y"]),
                color_space="RGB",
                source_type=str(metadata["source_type"]),
                metadata=dict(metadata.get("metadata", {})),
            )
        except Exception as exc:
            msg = f"Cache de referência inválido: {metadata_path}."
            raise ReferenceRenderError(msg) from exc


__all__ = ["CachedReferenceRenderer"]
