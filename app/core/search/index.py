from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, cast

import cv2
import numpy as np
from numpy.typing import NDArray

from app.core.search.types import (
    ReferenceIndex,
    ReferenceIndexStatus,
    ReferenceIndexSummary,
    ReferencePatch,
)
from app.domain.geometry import Bounds

FloatVector = NDArray[np.float64]
ImageArray = NDArray[np.uint8]


class CancellationTokenLike(Protocol):
    @property
    def is_canceled(self) -> bool: ...


@dataclass(frozen=True, slots=True)
class PatchInput:
    patch_id: str
    image: ImageArray
    bounds: Bounds
    source_id: str = "fixture"
    zoom: int = 0
    quality_score: float = 1.0


@dataclass(slots=True)
class DescriptorStore:
    root: Path
    _cache: dict[str, FloatVector] = field(default_factory=dict)
    cache_hits: int = 0
    cache_misses: int = 0

    def save(self, patch_id: str, descriptor: FloatVector) -> Path:
        self.root.mkdir(parents=True, exist_ok=True)
        path = self.root / f"{patch_id}.npy"
        np.save(path, descriptor.astype(np.float64))
        self._cache[patch_id] = descriptor.astype(np.float64)
        return path

    def load(self, patch_id: str, path: Path, *, use_cache: bool = True) -> FloatVector:
        if use_cache and patch_id in self._cache:
            self.cache_hits += 1
            return self._cache[patch_id]
        self.cache_misses += 1
        descriptor = np.asarray(np.load(path), dtype=np.float64)
        if use_cache:
            self._cache[patch_id] = descriptor
        return descriptor


def compute_global_descriptor(image: ImageArray, *, bins: int = 16) -> FloatVector:
    array = np.asarray(image)
    if array.ndim not in (2, 3):
        raise ValueError(f"Imagem deve ter 2 ou 3 dimensões, recebido {array.shape}.")

    working: NDArray[np.uint8] = array
    max_side = max(int(working.shape[0]), int(working.shape[1]))
    if max_side > 512:
        scale = 512.0 / float(max_side)
        new_width = max(1, round(float(working.shape[1]) * scale))
        new_height = max(1, round(float(working.shape[0]) * scale))
        resized = cv2.resize(
            working,
            (new_width, new_height),
            interpolation=cv2.INTER_AREA,
        )
        working = cast(NDArray[np.uint8], resized)

    if working.ndim == 3:
        gray = working.astype(np.float32).mean(axis=2)
    else:
        gray = working.astype(np.float32)

    normalized = np.clip(gray, np.float32(0.0), np.float32(255.0)) / np.float32(255.0)
    hist, _ = np.histogram(normalized, bins=bins, range=(0.0, 1.0), density=False)
    moments = np.array(
        [
            float(np.mean(normalized, dtype=np.float32)),
            float(np.std(normalized, dtype=np.float32)),
            float(np.min(normalized)),
            float(np.max(normalized)),
        ],
        dtype=np.float64,
    )
    descriptor = np.concatenate([hist.astype(np.float64), moments])
    norm = float(np.linalg.norm(descriptor))
    if norm <= 1e-12:
        return descriptor
    return descriptor / norm


@dataclass(frozen=True, slots=True)
class ReferenceIndexBuilder:
    descriptor_bins: int = 16

    def build(
        self,
        *,
        index_id: str,
        patches: tuple[PatchInput, ...],
        storage_dir: Path,
        source_id: str = "fixture-reference",
        version: str = "v1",
        terms_metadata: dict[str, str] | None = None,
        cancellation_token: CancellationTokenLike | None = None,
        index_kind: str = "demo",
        real_reference_index: bool = False,
    ) -> ReferenceIndex:
        descriptor_dir = storage_dir / "descriptors"
        store = DescriptorStore(descriptor_dir)
        indexed: list[ReferencePatch] = []
        dimension = 0
        for patch in patches:
            if cancellation_token is not None and cancellation_token.is_canceled:
                return ReferenceIndex(
                    index_id=index_id,
                    version=version,
                    source_id=source_id,
                    crs=_index_crs(patches),
                    storage_dir=storage_dir,
                    status=ReferenceIndexStatus.CANCELED,
                    patches=tuple(indexed),
                    descriptor_dimension=dimension,
                    terms_metadata=terms_metadata or {},
                    cache_hits=store.cache_hits,
                    cache_misses=store.cache_misses,
                    index_kind=index_kind,
                    real_reference_index=real_reference_index,
                )
            descriptor = compute_global_descriptor(patch.image, bins=self.descriptor_bins)
            dimension = int(descriptor.shape[0])
            descriptor_path = store.save(patch.patch_id, descriptor)
            indexed.append(
                ReferencePatch(
                    patch_id=patch.patch_id,
                    bounds=patch.bounds,
                    descriptor_uri=str(descriptor_path),
                    feature_count=_feature_count(patch.image),
                    quality_score=patch.quality_score,
                    source_id=patch.source_id,
                    zoom=patch.zoom,
                )
            )
        index = ReferenceIndex(
            index_id=index_id,
            version=version,
            source_id=source_id,
            crs=_index_crs(patches),
            storage_dir=storage_dir,
            status=ReferenceIndexStatus.READY,
            patches=tuple(indexed),
            descriptor_dimension=dimension,
            terms_metadata=terms_metadata or {},
            cache_hits=store.cache_hits,
            cache_misses=store.cache_misses,
            index_kind=index_kind,
            real_reference_index=real_reference_index,
        )
        storage_dir.mkdir(parents=True, exist_ok=True)
        (storage_dir / "reference_index.json").write_text(
            json.dumps(index.to_json(), ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        return index

    def summary(self, index: ReferenceIndex) -> ReferenceIndexSummary:
        return ReferenceIndexSummary(
            index_id=index.index_id,
            status=index.status,
            patch_count=len(index.patches),
            descriptor_dimension=index.descriptor_dimension,
            storage_dir=index.storage_dir,
            cache_hits=index.cache_hits,
            cache_misses=index.cache_misses,
            index_kind=index.index_kind,
            real_reference_index=index.real_reference_index,
        )


def _index_crs(patches: tuple[PatchInput, ...]) -> str:
    return patches[0].bounds.crs if patches else "EPSG:3857"


def _feature_count(image: ImageArray) -> int:
    array = np.asarray(image)
    if array.ndim == 3:
        gray = array.mean(axis=2)
    else:
        gray = array
    gx = np.abs(np.diff(gray.astype(np.float32), axis=1)).sum()
    gy = np.abs(np.diff(gray.astype(np.float32), axis=0)).sum()
    return int(min(max((gx + gy) / 255.0, 0.0), 1_000_000.0))
