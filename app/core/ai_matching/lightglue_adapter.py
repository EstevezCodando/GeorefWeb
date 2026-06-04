from __future__ import annotations

import importlib
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Any, cast

import numpy as np
from numpy.typing import NDArray

from app.core.ai_matching._adapter_utils import confidence_stats as _confidence_stats
from app.core.ai_matching._adapter_utils import module_installed as _module_installed
from app.core.ai_matching._adapter_utils import module_version as _module_version
from app.core.ai_matching._adapter_utils import resize_rgb as _resize_rgb
from app.core.ai_matching.config import AIMatchingConfig
from app.core.ai_matching.contracts import AIMatchingInput, AIMatchingOutput, ImageArray, JsonObject
from app.domain.matching import MatchCandidate

_LightGlueModelCacheValue = tuple[object, object, str | None]
_LIGHTGLUE_MODEL_CACHE: dict[
    tuple[str, int, float, str | None, str], _LightGlueModelCacheValue
] = {}

_EXTRACTOR_CLASSES = {
    "superpoint": "SuperPoint",
    "disk": "DISK",
    "aliked": "ALIKED",
}


@dataclass(frozen=True, slots=True)
class LightGlueAIMatcher:
    """Adapter LightGlue opcional com imports pesados apenas no momento de inferência."""

    extractor: str = "superpoint"
    max_keypoints: int = 2048
    filter_threshold: float = 0.1
    device: str = "auto"
    fallback_device: str = "cpu"
    max_seconds_per_pair: float = 30.0
    weights_path: str | None = None
    allow_download: bool = False

    @classmethod
    def from_config(cls, config: AIMatchingConfig) -> LightGlueAIMatcher:
        return cls(
            extractor=config.lightglue_extractor,
            max_keypoints=config.lightglue_max_keypoints,
            filter_threshold=config.lightglue_filter_threshold,
            device=config.device,
            fallback_device=config.fallback_device,
            max_seconds_per_pair=config.max_seconds_per_pair,
            weights_path=config.lightglue_weights_path,
            allow_download=config.lightglue_allow_download,
        )

    @property
    def name(self) -> str:
        return "lightglue"

    @property
    def model_name(self) -> str:
        return f"lightglue_{self.extractor}"

    def is_available(self) -> bool:
        return _module_installed("torch") and _module_installed("lightglue")

    def match(self, payload: AIMatchingInput) -> AIMatchingOutput:
        if not self.is_available():
            return self._empty(
                payload,
                status="ai_unavailable",
                error_message="LightGlue/PyTorch não instalado no ambiente atual.",
            )
        if self.weights_path is not None and not Path(self.weights_path).exists():
            return self._empty(
                payload,
                status="ai_unavailable",
                error_message=f"lightglue_weights_path não encontrado: {self.weights_path}",
            )
        if self.weights_path is None and not self.allow_download:
            return self._empty(
                payload,
                status="ai_unavailable",
                error_message=(
                    "lightglue_download_disabled: informe lightglue_weights_path ou rode "
                    "scripts/precache_lightglue.py antes de executar jobs reais."
                ),
            )
        started = perf_counter()
        try:
            output = self._match_real(payload, started_at=started)
        except Exception as exc:  # pragma: no cover - depende do pacote LightGlue real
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
                    "LightGlue excedeu ai_max_seconds_per_pair "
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
        started_at: float,
    ) -> AIMatchingOutput:
        torch = cast(Any, importlib.import_module("torch"))
        lightglue_module = cast(Any, importlib.import_module("lightglue"))
        utils_module = cast(Any, importlib.import_module("lightglue.utils"))
        device = self._resolve_device(torch)
        source, source_scale = _resize_rgb(payload.source_image, payload.max_image_side)
        reference, reference_scale = _resize_rgb(payload.reference_image, payload.max_image_side)
        source_tensor = _numpy_image_to_torch(utils_module, source, device)
        reference_tensor = _numpy_image_to_torch(utils_module, reference, device)
        extractor, matcher, model_version, model_cache_hit = _load_models_from_cache(
            lightglue_module,
            extractor=self.extractor,
            max_keypoints=self.max_keypoints,
            filter_threshold=self.filter_threshold,
            weights_path=self.weights_path,
            device=device,
        )
        extractor_any = cast(Any, extractor)
        matcher_any = cast(Any, matcher)
        with torch.inference_mode():
            features0 = extractor_any.extract(source_tensor)
            features1 = extractor_any.extract(reference_tensor)
            raw_matches = matcher_any({"image0": features0, "image1": features1})
        rbd = getattr(utils_module, "rbd", _identity)
        features0 = rbd(features0)
        features1 = rbd(features1)
        raw_matches = rbd(raw_matches)
        candidates = _lightglue_candidates(
            features0,
            features1,
            raw_matches,
            max_matches=payload.max_matches,
            source_scale=source_scale,
            reference_scale=reference_scale,
        )
        inference_seconds = perf_counter() - started_at
        return AIMatchingOutput(
            matcher_name=self.name,
            matcher_family="ai",
            status="succeeded" if candidates else "failed",
            candidates=candidates,
            raw_match_count=len(candidates),
            inference_seconds=inference_seconds,
            device=device,
            model_name=self.model_name,
            model_version=model_version,
            confidence_stats=_confidence_stats(candidates),
            error_message=None if candidates else "LightGlue não retornou matches.",
            production_safe=True,
            warnings=("lightglue_requires_strong_verifier",),
            diagnostic_metadata={
                "matcher": "lightglue",
                "extractor": self.extractor,
                "device": device,
                "model_path": self.weights_path,
                "model_version": model_version,
                "inference_seconds": inference_seconds,
                "model_cache_hit": model_cache_hit,
                "lightglue_allow_download": self.allow_download,
                "max_keypoints": self.max_keypoints,
                "filter_threshold": self.filter_threshold,
                "input_resize": {
                    "source_scale": source_scale[0],
                    "reference_scale": reference_scale[0],
                },
                "resized_source_shape": [int(item) for item in source.shape],
                "resized_reference_shape": [int(item) for item in reference.shape],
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
            "matcher": "lightglue",
            "extractor": self.extractor,
            "device": payload.device,
            "model_path": self.weights_path,
            "model_version": None,
            "inference_seconds": inference_seconds,
            "max_keypoints": self.max_keypoints,
            "filter_threshold": self.filter_threshold,
            "model_cache_hit": False,
            "lightglue_allow_download": self.allow_download,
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


def _load_models_from_cache(
    lightglue_module: object,
    *,
    extractor: str,
    max_keypoints: int,
    filter_threshold: float,
    weights_path: str | None,
    device: str,
) -> tuple[object, object, str | None, bool]:
    cache_key = (extractor, max_keypoints, filter_threshold, weights_path, device)
    cached = _LIGHTGLUE_MODEL_CACHE.get(cache_key)
    if cached is not None:
        cached_extractor, cached_matcher, cached_version = cached
        return cached_extractor, cached_matcher, cached_version, True

    module_any = cast(Any, lightglue_module)
    extractor_cls = getattr(module_any, _EXTRACTOR_CLASSES[extractor])
    matcher_cls = module_any.LightGlue
    loaded_extractor = extractor_cls(max_num_keypoints=max_keypoints).eval().to(device)
    loaded_matcher = (
        matcher_cls(
            features=extractor,
            filter_threshold=filter_threshold,
        )
        .eval()
        .to(device)
    )
    model_version = _module_version(lightglue_module)
    _LIGHTGLUE_MODEL_CACHE[cache_key] = (
        cast(object, loaded_extractor),
        cast(object, loaded_matcher),
        model_version,
    )
    return cast(object, loaded_extractor), cast(object, loaded_matcher), model_version, False


def clear_ai_model_cache() -> None:
    _LIGHTGLUE_MODEL_CACHE.clear()




def _identity(value: object) -> object:
    return value


def _numpy_image_to_torch(utils_module: object, image: ImageArray, device: str) -> object:
    utils_any = cast(Any, utils_module)
    converter = utils_any.numpy_image_to_torch
    tensor = cast(Any, converter(image))
    return cast(object, tensor.to(device))


def _lightglue_candidates(
    features0: object,
    features1: object,
    raw_matches: object,
    *,
    max_matches: int,
    source_scale: tuple[float, float],
    reference_scale: tuple[float, float],
) -> tuple[MatchCandidate, ...]:
    feature_dict0 = cast(dict[str, object], features0)
    feature_dict1 = cast(dict[str, object], features1)
    match_dict = cast(dict[str, object], raw_matches)
    kpts0 = _tensor_to_numpy(feature_dict0["keypoints"])
    kpts1 = _tensor_to_numpy(feature_dict1["keypoints"])
    matches = _tensor_to_numpy(match_dict["matches"]).astype(np.int64, copy=False)
    scores = _scores(match_dict, matches.shape[0])
    if matches.ndim != 2 or matches.shape[1] < 2:
        return ()
    order = np.argsort(-scores)[:max(0, max_matches)]
    result: list[MatchCandidate] = []
    for index in order:
        src_index = int(matches[index, 0])
        ref_index = int(matches[index, 1])
        if src_index < 0 or ref_index < 0 or src_index >= len(kpts0) or ref_index >= len(kpts1):
            continue
        confidence = float(max(0.0, min(1.0, scores[index])))
        result.append(
            MatchCandidate(
                image_x=float(kpts0[src_index, 0] / source_scale[0]),
                image_y=float(kpts0[src_index, 1] / source_scale[1]),
                reference_x=float(kpts1[ref_index, 0] / reference_scale[0]),
                reference_y=float(kpts1[ref_index, 1] / reference_scale[1]),
                distance=float(1.0 - confidence),
                confidence=confidence,
                accepted=False,
            )
        )
    return tuple(result)


def _tensor_to_numpy(value: object) -> NDArray[np.float64]:
    if hasattr(value, "detach"):
        tensor = cast(Any, value)
        array_like = tensor.detach().cpu().numpy()
    else:
        array_like = value
    return np.asarray(array_like, dtype=np.float64)


def _scores(match_dict: dict[str, object], count: int) -> NDArray[np.float64]:
    raw_scores = match_dict.get("scores")
    if raw_scores is None:
        raw_scores = match_dict.get("matching_scores")
    if raw_scores is None:
        return np.ones(count, dtype=np.float64)
    scores = _tensor_to_numpy(raw_scores).reshape(-1)
    if scores.shape[0] != count:
        return np.ones(count, dtype=np.float64)
    return scores.astype(np.float64, copy=False)




__all__ = ["LightGlueAIMatcher", "clear_ai_model_cache"]
