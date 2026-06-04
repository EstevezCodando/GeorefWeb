from __future__ import annotations

import importlib
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Any, cast

import cv2
import numpy as np
from numpy.typing import NDArray

from app.core.ai_matching._adapter_utils import (
    build_candidates as _candidates,
)
from app.core.ai_matching._adapter_utils import (
    confidence_stats as _confidence_stats,
)
from app.core.ai_matching._adapter_utils import (
    efficientloftr_module_name as _efficientloftr_module_name,
)
from app.core.ai_matching._adapter_utils import (
    first_optional_array as _first_optional_array,
)
from app.core.ai_matching._adapter_utils import (
    module_installed as _module_installed,
)
from app.core.ai_matching._adapter_utils import (
    module_version as _module_version,
)
from app.core.ai_matching._adapter_utils import (
    state_dict as _state_dict,
)
from app.core.ai_matching._adapter_utils import (
    tensor_to_numpy as _tensor_to_numpy,
)
from app.core.ai_matching.config import AIMatchingConfig
from app.core.ai_matching.contracts import AIMatchingInput, AIMatchingOutput, ImageArray, JsonObject

_EfficientLoFTRModelCacheValue = tuple[object, str | None]
_EFFICIENTLOFTR_MODEL_CACHE: dict[tuple[str, str | None, str], _EfficientLoFTRModelCacheValue] = {}


@dataclass(frozen=True, slots=True)
class EfficientLoFTRAIMatcher:
    """Adapter EfficientLoFTR opcional, semi-denso e restrito por guardrails."""

    weights_path: str | None = None
    max_image_side: int = 1280
    max_matches: int = 3000
    confidence_threshold: float = 0.2
    spatial_nms_px: int = 12
    device: str = "auto"
    fallback_device: str = "cpu"
    max_seconds_per_pair: float = 45.0

    @classmethod
    def from_config(cls, config: AIMatchingConfig) -> EfficientLoFTRAIMatcher:
        return cls(
            weights_path=config.efficientloftr_weights_path,
            max_image_side=config.efficientloftr_max_image_side,
            max_matches=config.efficientloftr_max_matches,
            confidence_threshold=config.efficientloftr_confidence_threshold,
            spatial_nms_px=config.efficientloftr_spatial_nms_px,
            device=config.device,
            fallback_device=config.fallback_device,
            max_seconds_per_pair=config.max_seconds_per_pair,
        )

    @property
    def name(self) -> str:
        return "efficientloftr"

    @property
    def model_name(self) -> str:
        return "efficientloftr_outdoor"

    def is_available(self) -> bool:
        if self.weights_path is None or not Path(self.weights_path).exists():
            return False
        return _module_installed("torch") and _efficientloftr_module_name() is not None

    def match(self, payload: AIMatchingInput) -> AIMatchingOutput:
        if self.weights_path is None:
            return self._empty(
                payload,
                status="ai_unavailable",
                error_message="efficientloftr_weights_path não informado.",
            )
        if not Path(self.weights_path).exists():
            return self._empty(
                payload,
                status="ai_unavailable",
                error_message=f"efficientloftr_weights_path não encontrado: {self.weights_path}",
            )
        module_name = _efficientloftr_module_name()
        if not _module_installed("torch") or module_name is None:
            return self._empty(
                payload,
                status="ai_unavailable",
                error_message=(
                    "EfficientLoFTR/PyTorch indisponível. Instale o pacote efficientloftr "
                    "ou exponha src.loftr no PYTHONPATH."
                ),
            )
        started = perf_counter()
        try:
            output = self._match_real(payload, module_name=module_name, started_at=started)
        except Exception as exc:  # pragma: no cover - depende do pacote EfficientLoFTR real
            return self._empty(
                payload,
                status="ai_unavailable",
                error_message=f"{type(exc).__name__}: {exc}",
                inference_seconds=perf_counter() - started,
            )
        if output.inference_seconds > self.max_seconds_per_pair:
            return self._empty(
                payload,
                status="timeout",
                error_message=(
                    "EfficientLoFTR excedeu ai_max_seconds_per_pair "
                    f"({output.inference_seconds:.3f}s > {self.max_seconds_per_pair:.3f}s)."
                ),
                inference_seconds=output.inference_seconds,
                diagnostic_metadata=output.diagnostic_metadata,
            )
        return output

    def _match_real(
        self,
        payload: AIMatchingInput,
        *,
        module_name: str,
        started_at: float,
    ) -> AIMatchingOutput:
        torch = cast(Any, importlib.import_module("torch"))
        model_module = cast(Any, importlib.import_module(module_name))
        device = self._resolve_device(torch)
        source_resized, source_scale = _resize_gray(payload.source_image, self.max_image_side)
        reference_resized, reference_scale = _resize_gray(
            payload.reference_image,
            self.max_image_side,
        )
        source, source_padding = _pad_to_multiple(source_resized, multiple=32)
        reference, reference_padding = _pad_to_multiple(reference_resized, multiple=32)
        source_tensor = _gray_to_tensor(torch, source, device)
        reference_tensor = _gray_to_tensor(torch, reference, device)
        model, model_version, model_cache_hit = _load_model_from_cache(
            model_module,
            torch,
            module_name=module_name,
            weights_path=self.weights_path,
            device=device,
        )
        with torch.inference_mode():
            raw = _run_model(model, source_tensor, reference_tensor)
        source_xy, reference_xy, scores = _extract_matches(raw)
        raw_count = int(source_xy.shape[0])
        source_xy, reference_xy, scores = _filter_unpadded_matches(
            source_xy,
            reference_xy,
            scores,
            source_shape=source_resized.shape,
            reference_shape=reference_resized.shape,
        )
        kept_source, kept_reference, kept_scores, density_grid, clustered = _filter_matches(
            source_xy,
            reference_xy,
            scores,
            max_matches=min(payload.max_matches, self.max_matches),
            confidence_threshold=self.confidence_threshold,
            spatial_nms_px=self.spatial_nms_px,
            source_shape=source_resized.shape,
        )
        candidates = _candidates(
            kept_source,
            kept_reference,
            kept_scores,
            source_scale=source_scale,
            reference_scale=reference_scale,
        )
        inference_seconds = perf_counter() - started_at
        warnings = ["efficientloftr_requires_strong_verifier", "semi_dense_matches_spatial_filter"]
        if clustered:
            warnings.append("spatially_clustered_matches")
        return AIMatchingOutput(
            matcher_name=self.name,
            matcher_family="ai",
            status="succeeded" if candidates else "failed",
            candidates=candidates,
            raw_match_count=raw_count,
            inference_seconds=inference_seconds,
            device=device,
            model_name=self.model_name,
            model_version=model_version,
            confidence_stats=_confidence_stats(candidates),
            error_message=None if candidates else "EfficientLoFTR não retornou matches filtrados.",
            production_safe=True,
            warnings=tuple(warnings),
            diagnostic_metadata={
                "matcher": "efficientloftr",
                "device": device,
                "model_path": self.weights_path,
                "model_version": model_version,
                "inference_seconds": inference_seconds,
                "model_cache_hit": model_cache_hit,
                "raw_match_count": raw_count,
                "filtered_match_count": len(candidates),
                "max_matches": self.max_matches,
                "confidence_threshold": self.confidence_threshold,
                "spatial_nms_px": self.spatial_nms_px,
                "spatially_clustered_matches": clustered,
                "density_grid": density_grid,
                "input_resize": {
                    "source_scale": source_scale[0],
                    "reference_scale": reference_scale[0],
                },
                "resized_source_shape": [int(item) for item in source_resized.shape],
                "resized_reference_shape": [int(item) for item in reference_resized.shape],
                "padded_source_shape": [int(item) for item in source.shape],
                "padded_reference_shape": [int(item) for item in reference.shape],
                "source_padding": [
                    int(source_padding["bottom"]),
                    int(source_padding["right"]),
                    int(source_padding["multiple"]),
                ],
                "reference_padding": [
                    int(reference_padding["bottom"]),
                    int(reference_padding["right"]),
                    int(reference_padding["multiple"]),
                ],
            },
        )

    def _resolve_device(self, torch_module: object) -> str:
        torch_any = cast(Any, torch_module)
        if self.device == "cuda":
            return "cuda" if bool(torch_any.cuda.is_available()) else self.fallback_device
        if self.device == "auto":
            return "cuda" if bool(torch_any.cuda.is_available()) else self.fallback_device
        return self.device

    def _empty(
        self,
        payload: AIMatchingInput,
        *,
        status: str,
        error_message: str,
        inference_seconds: float = 0.0,
        diagnostic_metadata: JsonObject | None = None,
    ) -> AIMatchingOutput:
        metadata: JsonObject = {
            "matcher": "efficientloftr",
            "device": payload.device,
            "model_path": self.weights_path,
            "model_version": None,
            "inference_seconds": inference_seconds,
            "max_matches": self.max_matches,
            "confidence_threshold": self.confidence_threshold,
            "spatial_nms_px": self.spatial_nms_px,
            "model_cache_hit": False,
            "density_grid": _density_grid(
                np.zeros((0, 2), dtype=np.float64),
                source_shape=payload.source_image.shape,
            ),
        }
        if diagnostic_metadata is not None:
            metadata.update(diagnostic_metadata)
        return AIMatchingOutput(
            matcher_name=self.name,
            matcher_family="ai",
            status=status,
            candidates=(),
            raw_match_count=0,
            inference_seconds=inference_seconds,
            device=payload.device,
            model_name=self.model_name,
            model_version=None,
            confidence_stats={},
            error_message=error_message,
            production_safe=False,
            warnings=("ai_unavailable",),
            diagnostic_metadata=metadata,
        )


def _load_model_from_cache(
    module: object,
    torch_module: object,
    *,
    module_name: str,
    weights_path: str | None,
    device: str,
) -> tuple[object, str | None, bool]:
    cache_key = (module_name, weights_path, device)
    cached = _EFFICIENTLOFTR_MODEL_CACHE.get(cache_key)
    if cached is not None:
        cached_model, cached_version = cached
        return cached_model, cached_version, True

    loaded_model = _build_model(module, torch_module, weights_path, device)
    model_version = _module_version(module)
    _EFFICIENTLOFTR_MODEL_CACHE[cache_key] = (loaded_model, model_version)
    return loaded_model, model_version, False


def clear_ai_model_cache() -> None:
    _EFFICIENTLOFTR_MODEL_CACHE.clear()




def _resize_gray(image: ImageArray, max_side: int) -> tuple[NDArray[np.uint8], tuple[float, float]]:
    gray = _gray(image)
    height, width = gray.shape[:2]
    side = max(height, width)
    if max_side <= 0 or side <= max_side:
        return gray, (1.0, 1.0)
    scale = max_side / float(side)
    new_width = max(1, round(width * scale))
    new_height = max(1, round(height * scale))
    resized = cv2.resize(gray, (new_width, new_height), interpolation=cv2.INTER_AREA)
    return resized.astype(np.uint8, copy=False), (new_width / width, new_height / height)


def _gray(image: ImageArray) -> NDArray[np.uint8]:
    if image.ndim == 2:
        return image.astype(np.uint8, copy=False)
    if image.shape[2] >= 3:
        return cv2.cvtColor(image[:, :, :3], cv2.COLOR_RGB2GRAY).astype(np.uint8, copy=False)
    return image[:, :, 0].astype(np.uint8, copy=False)


def _pad_to_multiple(
    image: NDArray[np.uint8],
    *,
    multiple: int,
) -> tuple[NDArray[np.uint8], dict[str, int]]:
    height, width = image.shape[:2]
    if multiple <= 1:
        return image, {"bottom": 0, "right": 0, "multiple": multiple}
    pad_h = (multiple - height % multiple) % multiple
    pad_w = (multiple - width % multiple) % multiple
    if pad_h == 0 and pad_w == 0:
        return image, {"bottom": 0, "right": 0, "multiple": multiple}
    padded = cv2.copyMakeBorder(
        image,
        0,
        pad_h,
        0,
        pad_w,
        cv2.BORDER_REFLECT_101,
    )
    return padded.astype(np.uint8, copy=False), {
        "bottom": int(pad_h),
        "right": int(pad_w),
        "multiple": int(multiple),
    }


def _filter_unpadded_matches(
    source_xy: NDArray[np.float64],
    reference_xy: NDArray[np.float64],
    scores: NDArray[np.float64],
    *,
    source_shape: tuple[int, ...],
    reference_shape: tuple[int, ...],
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    if source_xy.size == 0:
        return source_xy, reference_xy, scores
    source_h, source_w = int(source_shape[0]), int(source_shape[1])
    reference_h, reference_w = int(reference_shape[0]), int(reference_shape[1])
    mask = (
        (source_xy[:, 0] >= 0)
        & (source_xy[:, 0] < source_w)
        & (source_xy[:, 1] >= 0)
        & (source_xy[:, 1] < source_h)
        & (reference_xy[:, 0] >= 0)
        & (reference_xy[:, 0] < reference_w)
        & (reference_xy[:, 1] >= 0)
        & (reference_xy[:, 1] < reference_h)
    )
    return source_xy[mask], reference_xy[mask], scores[mask]


def _gray_to_tensor(torch_module: object, image: NDArray[np.uint8], device: str) -> object:
    torch_any = cast(Any, torch_module)
    array = image.astype(np.float32, copy=False) / 255.0
    tensor = torch_any.from_numpy(array)[None, None]
    return cast(object, tensor.to(device))


def _build_model(
    module: object,
    torch_module: object,
    weights_path: str | None,
    device: str,
) -> object:
    module_any = cast(Any, module)
    torch_any = cast(Any, torch_module)
    cls = cast(Any, _model_class(module_any))
    config = _load_efficientloftr_config(module_any)

    if callable(cls):
        try:
            model = cls(config=config)
        except TypeError:
            model = cls(config)
    else:
        model = module_any

    state = _torch_load_checkpoint(torch_any, weights_path, device)
    state_dict = _state_dict(state)
    if hasattr(model, "load_state_dict"):
        model.load_state_dict(state_dict, strict=False)

    if hasattr(module_any, "reparameter"):
        model = module_any.reparameter(model)

    if hasattr(model, "eval"):
        model = model.eval()
    if hasattr(model, "to"):
        model = model.to(device)
    return cast(object, model)


def _torch_load_checkpoint(torch_module: object, weights_path: str | None, device: str) -> object:
    torch_any = cast(Any, torch_module)
    try:
        return cast(
            object,
            torch_any.load(
                weights_path,
                map_location=device,
                weights_only=False,
            ),
        )
    except TypeError:
        return cast(object, torch_any.load(weights_path, map_location=device))
    

def _load_efficientloftr_config(module: object) -> object:
    module_any = cast(Any, module)

    for attr_name in ("full_default_cfg", "default_cfg", "opt_default_cfg"):
        if hasattr(module_any, attr_name):
            return cast(object, deepcopy(getattr(module_any, attr_name)))

    candidates = (
        ("src.loftr", "full_default_cfg"),
        ("src.loftr", "default_cfg"),
        ("src.loftr", "opt_default_cfg"),
    )

    last_error: ImportError | AttributeError | None = None
    for module_name, attr_name in candidates:
        try:
            config_module = cast(Any, importlib.import_module(module_name))
            return cast(object, deepcopy(getattr(config_module, attr_name)))
        except (ImportError, AttributeError) as exc:
            last_error = exc

    msg = "Não foi possível carregar full_default_cfg/default_cfg do EfficientLoFTR."
    raise RuntimeError(msg) from last_error


def _model_class(module: object) -> object:
    module_any = cast(Any, module)
    for attr in ("EfficientLoFTR", "EfficientLoFTRMatcher", "LoFTR"):
        if hasattr(module_any, attr):
            return cast(object, getattr(module_any, attr))
    if hasattr(module_any, "default_cfg") and hasattr(module_any, "LoFTR"):
        return cast(object, module_any.LoFTR)
    msg = "Módulo EfficientLoFTR carregado, mas classe EfficientLoFTR/LoFTR não encontrada."
    raise RuntimeError(msg)


def _run_model(model: object, source_tensor: object, reference_tensor: object) -> object:
    model_any = cast(Any, model)
    batch: dict[str, object] = {"image0": source_tensor, "image1": reference_tensor}
    result = model_any(batch)
    if result is None:
        return batch
    return cast(object, result)


def _extract_matches(
    raw: object,
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    data = cast(dict[str, object], raw)
    source = _first_array(data, ("mkpts0_f", "mkpts0", "keypoints0", "points0"))
    reference = _first_array(data, ("mkpts1_f", "mkpts1", "keypoints1", "points1"))
    if source.shape[0] != reference.shape[0]:
        msg = "EfficientLoFTR retornou quantidades diferentes de pontos fonte/referência."
        raise RuntimeError(msg)
    scores = _first_optional_array(data, ("mconf", "confidence", "confidences", "scores"))
    if scores is None or scores.reshape(-1).shape[0] != source.shape[0]:
        scores = np.ones(source.shape[0], dtype=np.float64)
    return source.reshape((-1, 2)), reference.reshape((-1, 2)), scores.reshape(-1)


def _first_array(data: dict[str, object], keys: tuple[str, ...]) -> NDArray[np.float64]:
    for key in keys:
        if key in data:
            return _tensor_to_numpy(data[key]).astype(np.float64, copy=False)
    msg = f"EfficientLoFTR não retornou nenhuma chave esperada: {', '.join(keys)}."
    raise RuntimeError(msg)


def _filter_matches(
    source_xy: NDArray[np.float64],
    reference_xy: NDArray[np.float64],
    scores: NDArray[np.float64],
    *,
    max_matches: int,
    confidence_threshold: float,
    spatial_nms_px: int,
    source_shape: tuple[int, ...],
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64], JsonObject, bool]:
    valid = scores >= confidence_threshold
    source_xy = source_xy[valid]
    reference_xy = reference_xy[valid]
    scores = scores[valid]
    if scores.size == 0:
        density = _density_grid(source_xy, source_shape=source_shape)
        return source_xy, reference_xy, scores, density, False
    order = np.argsort(-scores)
    source_xy = source_xy[order]
    reference_xy = reference_xy[order]
    scores = scores[order]
    kept_indices = _spatial_nms_indices(source_xy, spatial_nms_px, max_matches)
    kept_source = source_xy[kept_indices]
    kept_reference = reference_xy[kept_indices]
    kept_scores = scores[kept_indices]
    density = _density_grid(kept_source, source_shape=source_shape)
    clustered = _is_clustered(density)
    return kept_source, kept_reference, kept_scores, density, clustered


def _spatial_nms_indices(
    source_xy: NDArray[np.float64],
    spatial_nms_px: int,
    max_matches: int,
) -> NDArray[np.int64]:
    if max_matches <= 0:
        return np.zeros(0, dtype=np.int64)
    if spatial_nms_px <= 0:
        return np.arange(min(max_matches, source_xy.shape[0]), dtype=np.int64)
    occupied: set[tuple[int, int]] = set()
    kept: list[int] = []
    for index, point in enumerate(source_xy):
        cell = (int(point[0] // spatial_nms_px), int(point[1] // spatial_nms_px))
        if cell in occupied:
            continue
        occupied.add(cell)
        kept.append(index)
        if len(kept) >= max_matches:
            break
    return np.asarray(kept, dtype=np.int64)


def _density_grid(
    source_xy: NDArray[np.float64],
    *,
    source_shape: tuple[int, ...],
    grid_size: int = 8,
) -> JsonObject:
    height = max(1, int(source_shape[0]))
    width = max(1, int(source_shape[1]))
    counts = np.zeros((grid_size, grid_size), dtype=np.int64)
    for point in source_xy:
        col = min(grid_size - 1, max(0, int(point[0] / width * grid_size)))
        row = min(grid_size - 1, max(0, int(point[1] / height * grid_size)))
        counts[row, col] += 1
    total = int(counts.sum())
    max_cell = int(counts.max()) if total else 0
    return cast(
        JsonObject,
        {
            "grid_size": grid_size,
            "counts": counts.tolist(),
            "total": total,
            "max_cell_count": max_cell,
            "max_cell_ratio": float(max_cell / total) if total else 0.0,
            "occupied_cells": int(np.count_nonzero(counts)),
        },
    )


def _json_int(value: object, default: int = 0) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float, str, bytes, bytearray)):
        try:
            return int(value)
        except (TypeError, ValueError):
            return default
    return default


def _json_float(value: object, default: float = 0.0) -> float:
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float, str, bytes, bytearray)):
        try:
            return float(value)
        except (TypeError, ValueError):
            return default
    return default


def _is_clustered(density: JsonObject) -> bool:
    total = _json_int(density.get("total"))
    if total < 8:
        return False
    max_cell_ratio = _json_float(density.get("max_cell_ratio"))
    occupied_cells = _json_int(density.get("occupied_cells"))
    return max_cell_ratio > 0.55 or occupied_cells < 4


__all__ = ["EfficientLoFTRAIMatcher", "clear_ai_model_cache"]
