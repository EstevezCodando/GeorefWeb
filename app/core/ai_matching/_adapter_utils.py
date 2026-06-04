"""Utilitários compartilhados pelos adapters de AI Matching.

Funções extraídas de efficientloftr_adapter.py e matchanything_adapter.py
onde eram duplicadas byte-a-byte. Não deve ser importado diretamente por
código fora do pacote ai_matching — use os adapters públicos.
"""
from __future__ import annotations

import importlib
import importlib.util
from typing import Any, cast

import cv2
import numpy as np
from numpy.typing import NDArray

from app.domain.matching import MatchCandidate

ImageArray = NDArray[np.uint8]


def rgb(image: ImageArray) -> ImageArray:
    """Garante uma imagem RGB de 3 canais (uint8) a partir de gray/RGBA."""
    if image.ndim == 2:
        return np.repeat(image[:, :, None], 3, axis=2).astype(np.uint8)
    if image.shape[2] >= 3:
        return image[:, :, :3].astype(np.uint8, copy=False)
    return np.repeat(image[:, :, :1], 3, axis=2).astype(np.uint8)


def resize_rgb(image: ImageArray, max_side: int) -> tuple[ImageArray, tuple[float, float]]:
    """Redimensiona para `max_side` preservando proporção; retorna (img, escala)."""
    converted = rgb(image)
    height, width = converted.shape[:2]
    side = max(height, width)
    if max_side <= 0 or side <= max_side:
        return converted, (1.0, 1.0)
    scale = max_side / float(side)
    new_width = max(1, round(width * scale))
    new_height = max(1, round(height * scale))
    resized = cv2.resize(converted, (new_width, new_height), interpolation=cv2.INTER_AREA)
    return resized.astype(np.uint8, copy=False), (new_width / width, new_height / height)


def module_installed(module_name: str) -> bool:
    """Retorna True se o módulo Python estiver instalado/importável."""
    try:
        return importlib.util.find_spec(module_name) is not None
    except ModuleNotFoundError:
        return False


def module_version(module: object) -> str | None:
    """Retorna `module.__version__` como string, ou None se ausente."""
    version = getattr(module, "__version__", None)
    return None if version is None else str(version)


def efficientloftr_module_name() -> str | None:
    """Retorna o primeiro módulo EfficientLoFTR/LoFTR instalado, ou None."""
    for module_name in ("efficientloftr", "src.loftr", "src.loftr.loftr"):
        if module_installed(module_name):
            return module_name
    return None


def matchanything_module_name() -> str | None:
    """Retorna o primeiro módulo MatchAnything instalado, ou None."""
    for module_name in ("matchanything", "match_anything", "matchanything.models"):
        if module_installed(module_name):
            return module_name
    return None


def transformers_keypoint_api_available() -> bool:
    """True se a API de keypoint-matching do transformers estiver disponível."""
    try:
        transformers = importlib.import_module("transformers")
    except ImportError:
        return False
    return bool(
        hasattr(transformers, "AutoImageProcessor")
        and hasattr(transformers, "AutoModelForKeypointMatching")
    )


def state_dict(state: object) -> object:
    """Extrai o state_dict de um checkpoint carregado, se presente."""
    if isinstance(state, dict):
        for key in ("state_dict", "model", "model_state_dict"):
            value = state.get(key)
            if isinstance(value, dict):
                return value
    return state


def first_optional_array(
    data: dict[str, object],
    keys: tuple[str, ...],
) -> NDArray[np.float64] | None:
    """Retorna o primeiro array encontrado entre as chaves, ou None."""
    for key in keys:
        if key in data:
            return tensor_to_numpy(data[key]).astype(np.float64, copy=False)
    return None


def tensor_to_numpy(value: object) -> NDArray[np.float64]:
    """Converte tensor PyTorch (ou array-like) para numpy float64."""
    if hasattr(value, "detach"):
        tensor = cast(Any, value)
        array_like = tensor.detach().cpu().numpy()
    else:
        array_like = value
    return np.asarray(array_like, dtype=np.float64)


def build_candidates(
    source_xy: NDArray[np.float64],
    reference_xy: NDArray[np.float64],
    scores: NDArray[np.float64],
    *,
    source_scale: tuple[float, float],
    reference_scale: tuple[float, float],
) -> tuple[MatchCandidate, ...]:
    """Constrói tupla de MatchCandidate a partir de coordenadas e scores."""
    result: list[MatchCandidate] = []
    for index in range(source_xy.shape[0]):
        confidence = float(max(0.0, min(1.0, scores[index])))
        result.append(
            MatchCandidate(
                image_x=float(source_xy[index, 0] / source_scale[0]),
                image_y=float(source_xy[index, 1] / source_scale[1]),
                reference_x=float(reference_xy[index, 0] / reference_scale[0]),
                reference_y=float(reference_xy[index, 1] / reference_scale[1]),
                distance=float(1.0 - confidence),
                confidence=confidence,
                accepted=False,
            )
        )
    return tuple(result)


def confidence_stats(candidates: tuple[MatchCandidate, ...]) -> dict[str, float]:
    """Calcula estatísticas de confiança (min, mean, p95, max)."""
    values = np.asarray([float(c.confidence or 0.0) for c in candidates])
    if values.size == 0:
        return {}
    return {
        "min": float(np.min(values)),
        "mean": float(np.mean(values)),
        "p95": float(np.percentile(values, 95)),
        "max": float(np.max(values)),
    }


__all__ = [
    "build_candidates",
    "confidence_stats",
    "efficientloftr_module_name",
    "first_optional_array",
    "matchanything_module_name",
    "module_installed",
    "module_version",
    "resize_rgb",
    "rgb",
    "state_dict",
    "tensor_to_numpy",
    "transformers_keypoint_api_available",
]
