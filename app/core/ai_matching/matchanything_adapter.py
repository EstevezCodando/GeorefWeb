from __future__ import annotations

import importlib
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Any, cast

import numpy as np
from numpy.typing import NDArray

from app.core.ai_matching._adapter_utils import (
    build_candidates as _candidates,
)
from app.core.ai_matching._adapter_utils import (
    confidence_stats as _confidence_stats,
)
from app.core.ai_matching._adapter_utils import (
    first_optional_array as _first_optional_array,
)
from app.core.ai_matching._adapter_utils import (
    matchanything_module_name as _matchanything_module_name,
)
from app.core.ai_matching._adapter_utils import (
    module_installed as _module_installed,
)
from app.core.ai_matching._adapter_utils import (
    module_version as _module_version,
)
from app.core.ai_matching._adapter_utils import (
    resize_rgb as _resize_rgb,
)
from app.core.ai_matching._adapter_utils import (
    state_dict as _state_dict,
)
from app.core.ai_matching._adapter_utils import (
    tensor_to_numpy as _tensor_to_numpy,
)
from app.core.ai_matching._adapter_utils import (
    transformers_keypoint_api_available as _transformers_keypoint_api_available,
)
from app.core.ai_matching.config import AIMatchingConfig
from app.core.ai_matching.contracts import AIMatchingInput, AIMatchingOutput, ImageArray, JsonObject
from app.domain.matching import MatchCandidate

_MatchAnythingHFCacheValue = tuple[object, object, str | None]
_MATCHANYTHING_HF_MODEL_CACHE: dict[tuple[str, str], _MatchAnythingHFCacheValue] = {}
_MatchAnythingClassicCacheValue = tuple[object, str | None]
_MATCHANYTHING_CLASSIC_MODEL_CACHE: dict[
    tuple[str, str | None, str], _MatchAnythingClassicCacheValue
] = {}

_HF_THRESHOLD = 0.2


@dataclass(frozen=True, slots=True)
class MatchAnythingAIMatcher:
    """Adapter MatchAnything experimental, com suporte a pacote clássico e HF."""

    weights_path: str | None = None
    experimental: bool = True
    allow_auto_accept: bool = False
    max_image_side: int = 1280
    max_matches: int = 5000
    device: str = "auto"
    fallback_device: str = "cpu"
    max_seconds_per_pair: float = 60.0

    @classmethod
    def from_config(cls, config: AIMatchingConfig) -> MatchAnythingAIMatcher:
        return cls(
            weights_path=config.matchanything_weights_path,
            experimental=config.matchanything_experimental,
            allow_auto_accept=config.matchanything_allow_auto_accept,
            max_image_side=config.max_image_side,
            max_matches=config.max_matches,
            device=config.device,
            fallback_device=config.fallback_device,
            max_seconds_per_pair=config.max_seconds_per_pair,
        )

    @property
    def name(self) -> str:
        return "matchanything"

    @property
    def model_name(self) -> str:
        return "matchanything_experimental"

    def is_available(self) -> bool:
        if self.weights_path is None or not Path(self.weights_path).exists():
            return False
        return _hf_backend_available(self.weights_path) or _classic_backend_available()

    def match(self, payload: AIMatchingInput) -> AIMatchingOutput:
        if self.weights_path is None:
            return self._empty(
                payload,
                status="ai_unavailable",
                error_message="matchanything_weights_path não informado.",
            )
        if not Path(self.weights_path).exists():
            return self._empty(
                payload,
                status="ai_unavailable",
                error_message=f"matchanything_weights_path não encontrado: {self.weights_path}",
            )
        if not _module_installed("torch"):
            return self._empty(
                payload,
                status="ai_unavailable",
                error_message="PyTorch indisponível para MatchAnything.",
            )
        started = perf_counter()
        try:
            if _hf_backend_available(self.weights_path):
                output = self._match_huggingface(payload, started_at=started)
            else:
                module_name = _matchanything_module_name()
                if module_name is None:
                    return self._empty(
                        payload,
                        status="ai_unavailable",
                        error_message=(
                            "MatchAnything indisponível: instale transformers/safetensors "
                            "com modelo HF local ou exponha matchanything|match_anything."
                        ),
                    )
                output = self._match_classic(
                    payload,
                    module_name=module_name,
                    started_at=started,
                )
        except Exception as exc:  # pragma: no cover - depende do modelo real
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
                    "MatchAnything excedeu ai_max_seconds_per_pair "
                    f"({output.inference_seconds:.3f}s > {self.max_seconds_per_pair:.3f}s)."
                ),
                inference_seconds=output.inference_seconds,
                diagnostic_metadata=output.diagnostic_metadata,
            )
        return output

    def _match_huggingface(
        self,
        payload: AIMatchingInput,
        *,
        started_at: float,
    ) -> AIMatchingOutput:
        torch = cast(Any, importlib.import_module("torch"))
        transformers = cast(Any, importlib.import_module("transformers"))
        device = self._resolve_device(torch)
        model_dir = _hf_model_dir(self.weights_path)
        if model_dir is None:
            msg = "Diretório HF MatchAnything incompleto ou não encontrado."
            raise RuntimeError(msg)
        source, source_scale = _resize_rgb(payload.source_image, self.max_image_side)
        reference, reference_scale = _resize_rgb(payload.reference_image, self.max_image_side)
        source_pil = _pil_from_rgb(source)
        reference_pil = _pil_from_rgb(reference)
        processor, model, model_version, model_cache_hit = _load_hf_model_from_cache(
            transformers,
            model_dir=model_dir,
            device=device,
        )
        processor_any = cast(Any, processor)
        model_any = cast(Any, model)
        inputs = processor_any([source_pil, reference_pil], return_tensors="pt")
        inputs = _move_batch_to_device(inputs, device)
        with torch.inference_mode():
            raw_outputs = model_any(**cast(Any, inputs))
        source_pil_any = cast(Any, source_pil)
        reference_pil_any = cast(Any, reference_pil)
        image_sizes = [
            [
                (source_pil_any.height, source_pil_any.width),
                (reference_pil_any.height, reference_pil_any.width),
            ]
        ]
        processed = processor_any.post_process_keypoint_matching(
            raw_outputs,
            image_sizes,
            threshold=_HF_THRESHOLD,
        )
        raw = processed[0] if processed else {}
        return self._output_from_raw(
            raw,
            started_at=started_at,
            source_scale=source_scale,
            reference_scale=reference_scale,
            source_shape=source.shape,
            reference_shape=reference.shape,
            device=device,
            model_version=model_version,
            backend="transformers_hf",
            extra_metadata={
                "model_dir": str(model_dir),
                "hf_threshold": _HF_THRESHOLD,
                "model_cache_hit": model_cache_hit,
            },
        )

    def _match_classic(
        self,
        payload: AIMatchingInput,
        *,
        module_name: str,
        started_at: float,
    ) -> AIMatchingOutput:
        torch = cast(Any, importlib.import_module("torch"))
        model_module = cast(Any, importlib.import_module(module_name))
        device = self._resolve_device(torch)
        source, source_scale = _resize_rgb(payload.source_image, self.max_image_side)
        reference, reference_scale = _resize_rgb(payload.reference_image, self.max_image_side)
        source_tensor = _rgb_to_tensor(torch, source, device)
        reference_tensor = _rgb_to_tensor(torch, reference, device)
        model, model_version, model_cache_hit = _load_classic_model_from_cache(
            model_module,
            torch,
            module_name=module_name,
            weights_path=self.weights_path,
            device=device,
        )
        with torch.inference_mode():
            raw = _run_model(model, source_tensor, reference_tensor)
        return self._output_from_raw(
            raw,
            started_at=started_at,
            source_scale=source_scale,
            reference_scale=reference_scale,
            source_shape=source.shape,
            reference_shape=reference.shape,
            device=device,
            model_version=model_version,
            backend=f"classic:{module_name}",
            extra_metadata={"model_cache_hit": model_cache_hit},
        )

    def _output_from_raw(
        self,
        raw: object,
        *,
        started_at: float,
        source_scale: tuple[float, float],
        reference_scale: tuple[float, float],
        source_shape: tuple[int, ...],
        reference_shape: tuple[int, ...],
        device: str,
        model_version: str | None,
        backend: str,
        extra_metadata: JsonObject,
    ) -> AIMatchingOutput:
        source_xy, reference_xy, scores = _extract_matches(raw)
        raw_count = int(source_xy.shape[0])
        source_xy, reference_xy, scores = _limit_matches(
            source_xy,
            reference_xy,
            scores,
            max_matches=self.max_matches,
        )
        candidates = _candidates(
            source_xy,
            reference_xy,
            scores,
            source_scale=source_scale,
            reference_scale=reference_scale,
        )
        inference_seconds = perf_counter() - started_at
        metadata: JsonObject = {
            "matcher": "matchanything",
            "backend": backend,
            "device": device,
            "model_path": self.weights_path,
            "model_version": model_version,
            "inference_seconds": inference_seconds,
            "raw_match_count": raw_count,
            "filtered_match_count": len(candidates),
            "max_matches": self.max_matches,
            "experimental": self.experimental,
            "auto_accept_allowed": self.allow_auto_accept,
            "recommended_action": _recommended_action(candidates, self.allow_auto_accept),
            "input_resize": {
                "source_scale": source_scale[0],
                "reference_scale": reference_scale[0],
            },
            "resized_source_shape": [int(item) for item in source_shape],
            "resized_reference_shape": [int(item) for item in reference_shape],
        }
        metadata.update(extra_metadata)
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
            error_message=None if candidates else "MatchAnything não retornou matches.",
            production_safe=self.allow_auto_accept,
            warnings=("matchanything_experimental", "strong_verifier_required"),
            diagnostic_metadata=metadata,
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
            "matcher": "matchanything",
            "device": payload.device,
            "model_path": self.weights_path,
            "model_version": None,
            "inference_seconds": inference_seconds,
            "experimental": self.experimental,
            "auto_accept_allowed": self.allow_auto_accept,
            "recommended_action": "reject" if status == "ai_unavailable" else "manual_review",
            "max_matches": self.max_matches,
            "model_cache_hit": False,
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
            warnings=("ai_unavailable", "matchanything_experimental"),
            diagnostic_metadata=metadata,
        )


def _load_hf_model_from_cache(
    transformers_module: object,
    *,
    model_dir: Path,
    device: str,
) -> tuple[object, object, str | None, bool]:
    cache_key = (str(model_dir.resolve()), device)
    cached = _MATCHANYTHING_HF_MODEL_CACHE.get(cache_key)
    if cached is not None:
        cached_processor, cached_model, cached_version = cached
        return cached_processor, cached_model, cached_version, True

    transformers_any = cast(Any, transformers_module)
    processor = transformers_any.AutoImageProcessor.from_pretrained(
        str(model_dir),
        local_files_only=True,
    )
    model = transformers_any.AutoModelForKeypointMatching.from_pretrained(
        str(model_dir),
        local_files_only=True,
    )
    model = model.eval().to(device)
    model_version = _module_version(transformers_module)
    _MATCHANYTHING_HF_MODEL_CACHE[cache_key] = (
        cast(object, processor),
        cast(object, model),
        model_version,
    )
    return cast(object, processor), cast(object, model), model_version, False


def _load_classic_model_from_cache(
    module: object,
    torch_module: object,
    *,
    module_name: str,
    weights_path: str | None,
    device: str,
) -> tuple[object, str | None, bool]:
    cache_key = (module_name, weights_path, device)
    cached = _MATCHANYTHING_CLASSIC_MODEL_CACHE.get(cache_key)
    if cached is not None:
        cached_model, cached_version = cached
        return cached_model, cached_version, True

    loaded_model = _build_model(module, torch_module, weights_path, device)
    model_version = _module_version(module)
    _MATCHANYTHING_CLASSIC_MODEL_CACHE[cache_key] = (loaded_model, model_version)
    return loaded_model, model_version, False


def clear_ai_model_cache() -> None:
    _MATCHANYTHING_HF_MODEL_CACHE.clear()
    _MATCHANYTHING_CLASSIC_MODEL_CACHE.clear()


def _classic_backend_available() -> bool:
    return _module_installed("torch") and _matchanything_module_name() is not None


def _hf_backend_available(weights_path: str | None) -> bool:
    if not _module_installed("torch"):
        return False
    if not _module_installed("transformers") or not _module_installed("safetensors"):
        return False
    if not _transformers_keypoint_api_available():
        return False
    return _hf_model_dir(weights_path) is not None


def _hf_model_dir(weights_path: str | None) -> Path | None:
    if weights_path is None:
        return None
    path = Path(weights_path)
    model_dir = path if path.is_dir() else path.parent
    required = (
        model_dir / "config.json",
        model_dir / "model.safetensors",
        model_dir / "preprocessor_config.json",
    )
    if all(item.exists() for item in required):
        return model_dir
    return None


def _pil_from_rgb(image: ImageArray) -> object:
    pil_image = cast(Any, importlib.import_module("PIL.Image"))
    return cast(object, pil_image.fromarray(image.astype(np.uint8, copy=False)))


def _move_batch_to_device(batch: object, device: str) -> object:
    batch_any = cast(Any, batch)
    if hasattr(batch_any, "to"):
        return cast(object, batch_any.to(device))
    if isinstance(batch, dict):
        return {
            key: cast(Any, value).to(device) if hasattr(value, "to") else value
            for key, value in batch.items()
        }
    return batch


def _rgb_to_tensor(torch_module: object, image: ImageArray, device: str) -> object:
    torch_any = cast(Any, torch_module)
    array = image.astype(np.float32, copy=False) / 255.0
    chw = np.transpose(array, (2, 0, 1))
    tensor = torch_any.from_numpy(chw)[None]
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
    model = cls() if callable(cls) else module_any
    state = torch_any.load(weights_path, map_location=device)
    state_dict = _state_dict(state)
    if hasattr(model, "load_state_dict"):
        model.load_state_dict(state_dict, strict=False)
    if hasattr(model, "eval"):
        model = model.eval()
    if hasattr(model, "to"):
        model = model.to(device)
    return cast(object, model)


def _model_class(module: object) -> object:
    module_any = cast(Any, module)
    for attr in ("MatchAnything", "MatchAnythingMatcher", "Matcher", "Model"):
        if hasattr(module_any, attr):
            return cast(object, getattr(module_any, attr))
    msg = "Módulo MatchAnything carregado, mas classe de matcher não foi encontrada."
    raise RuntimeError(msg)


def _run_model(model: object, source_tensor: object, reference_tensor: object) -> object:
    model_any = cast(Any, model)
    for method_name in ("match", "infer", "forward"):
        method = getattr(model_any, method_name, None)
        if callable(method):
            try:
                return cast(object, method(source_tensor, reference_tensor))
            except TypeError:
                return cast(object, method({"image0": source_tensor, "image1": reference_tensor}))
    try:
        return cast(object, model_any({"image0": source_tensor, "image1": reference_tensor}))
    except TypeError:
        return cast(object, model_any(source_tensor, reference_tensor))


def _extract_matches(
    raw: object,
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    if isinstance(raw, list):
        data = cast(dict[str, object], raw[0] if raw else {})
    else:
        data = cast(dict[str, object], raw)
    source = _first_array(data, ("mkpts0_f", "mkpts0", "keypoints0", "points0", "pts0"))
    reference = _first_array(data, ("mkpts1_f", "mkpts1", "keypoints1", "points1", "pts1"))
    if source.shape[0] != reference.shape[0]:
        msg = "MatchAnything retornou quantidades diferentes de pontos fonte/referência."
        raise RuntimeError(msg)
    scores = _first_optional_array(
        data,
        ("mconf", "confidence", "confidences", "scores", "matching_scores"),
    )
    if scores is None or scores.reshape(-1).shape[0] != source.shape[0]:
        scores = np.ones(source.shape[0], dtype=np.float64)
    return source.reshape((-1, 2)), reference.reshape((-1, 2)), scores.reshape(-1)


def _first_array(data: dict[str, object], keys: tuple[str, ...]) -> NDArray[np.float64]:
    for key in keys:
        if key in data:
            return _tensor_to_numpy(data[key]).astype(np.float64, copy=False)
    msg = f"MatchAnything não retornou nenhuma chave esperada: {', '.join(keys)}."
    raise RuntimeError(msg)


def _limit_matches(
    source_xy: NDArray[np.float64],
    reference_xy: NDArray[np.float64],
    scores: NDArray[np.float64],
    *,
    max_matches: int,
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    if scores.size == 0 or max_matches <= 0:
        return source_xy[:0], reference_xy[:0], scores[:0]
    order = np.argsort(-scores)[:max_matches]
    return source_xy[order], reference_xy[order], scores[order]


def _recommended_action(
    candidates: tuple[MatchCandidate, ...],
    allow_auto_accept: bool,
) -> str:
    if not candidates:
        return "reject"
    if allow_auto_accept:
        return "candidate_promising"
    return "manual_review"


__all__ = ["MatchAnythingAIMatcher", "clear_ai_model_cache"]
