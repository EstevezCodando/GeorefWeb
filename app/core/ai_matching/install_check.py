from __future__ import annotations

import importlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from app.core.ai_matching._adapter_utils import (
    efficientloftr_module_name as _efficientloftr_module_name,
)
from app.core.ai_matching._adapter_utils import (
    matchanything_module_name as _matchanything_module_name,
)
from app.core.ai_matching._adapter_utils import (
    module_installed as _module_installed,
)
from app.core.ai_matching._adapter_utils import (
    transformers_keypoint_api_available as _transformers_keypoint_api_available,
)
from app.core.ai_matching.config import AIMatchingConfig


@dataclass(frozen=True, slots=True)
class AIMatcherInstallStatus:
    name: str
    registered: bool
    available: bool
    production_safe: bool
    required_modules: tuple[str, ...]
    missing_modules: tuple[str, ...]
    device: str
    model_name: str
    model_path: str | None = None
    model_path_exists: bool | None = None
    note: str | None = None

    def to_json(self) -> dict[str, object]:
        return {
            "name": self.name,
            "registered": self.registered,
            "available": self.available,
            "production_safe": self.production_safe,
            "required_modules": list(self.required_modules),
            "missing_modules": list(self.missing_modules),
            "device": self.device,
            "model_name": self.model_name,
            "model_path": self.model_path,
            "model_path_exists": self.model_path_exists,
            "note": self.note,
        }


@dataclass(frozen=True, slots=True)
class AIMatchingInstallReport:
    matchers: tuple[AIMatcherInstallStatus, ...]
    torch_version: str | None
    cuda_available: bool
    device_name: str | None

    def to_json(self) -> dict[str, object]:
        return {
            "matchers": [item.to_json() for item in self.matchers],
            "matchers_available": [item.name for item in self.matchers if item.available],
            "torch_version": self.torch_version,
            "cuda_available": self.cuda_available,
            "device_name": self.device_name,
        }


def check_ai_matchers(config: AIMatchingConfig | None = None) -> AIMatchingInstallReport:
    resolved = config or AIMatchingConfig()
    torch_version, cuda_available, device_name = _torch_runtime_info()
    return AIMatchingInstallReport(
        matchers=(
            _fake_status(resolved),
            _lightglue_status(resolved),
            _efficientloftr_status(resolved),
            _matchanything_status(resolved),
        ),
        torch_version=torch_version,
        cuda_available=cuda_available,
        device_name=device_name,
    )


def _fake_status(config: AIMatchingConfig) -> AIMatcherInstallStatus:
    return AIMatcherInstallStatus(
        name="fake_ai",
        registered=True,
        available=config.fake_mode != "unavailable",
        production_safe=False,
        required_modules=(),
        missing_modules=(),
        device="cpu",
        model_name="fake_ai_matcher",
        note="Determinístico para smoke/contrato; não usar como produção.",
    )


def _lightglue_status(config: AIMatchingConfig) -> AIMatcherInstallStatus:
    required = ("torch", "lightglue")
    missing = tuple(module for module in required if not _module_installed(module))
    path = config.lightglue_weights_path
    path_exists = None if path is None else Path(path).exists()
    explicit_weights = path_exists is True
    available = not missing and (explicit_weights or config.lightglue_allow_download)
    note = None
    if missing:
        note = "Instale dependências opcionais LightGlue/PyTorch para executar o adapter real."
    elif path_exists is False:
        note = "lightglue_weights_path informado, mas arquivo não existe."
    elif not config.lightglue_allow_download and not explicit_weights:
        note = (
            "LightGlue instalado, mas download implícito está bloqueado. "
            "Rode scripts/precache_lightglue.py ou habilite lightglue_allow_download=true."
        )
    else:
        note = "Disponível para execução controlada; aceite ainda exige StrongGeometricVerifier."
    return AIMatcherInstallStatus(
        name="lightglue",
        registered=True,
        available=available,
        production_safe=True,
        required_modules=required,
        missing_modules=missing,
        device=config.device,
        model_name=f"lightglue_{config.lightglue_extractor}",
        model_path=path,
        model_path_exists=path_exists,
        note=note,
    )


def _efficientloftr_status(config: AIMatchingConfig) -> AIMatcherInstallStatus:
    module_name = _efficientloftr_module_name()
    required = ("torch", module_name or "efficientloftr|src.loftr")
    missing = tuple(
        module
        for module in required
        if module.startswith("torch") and not _module_installed(module)
    )
    if module_name is None:
        missing = (*missing, "efficientloftr|src.loftr")
    path = config.efficientloftr_weights_path
    path_exists = None if path is None else Path(path).exists()
    available = not missing and path_exists is True
    if missing:
        note = "Instale PyTorch e EfficientLoFTR, ou exponha src.loftr no PYTHONPATH."
    elif path is None:
        note = "efficientloftr_weights_path é obrigatório; não há download automático de pesos."
    elif path_exists is False:
        note = "efficientloftr_weights_path informado, mas arquivo não existe."
    else:
        note = "Disponível para execução controlada; aceite ainda exige StrongGeometricVerifier."
    return AIMatcherInstallStatus(
        name="efficientloftr",
        registered=True,
        available=available,
        production_safe=True,
        required_modules=required,
        missing_modules=missing,
        device=config.device,
        model_name="efficientloftr_outdoor",
        model_path=path,
        model_path_exists=path_exists,
        note=note,
    )


def _matchanything_status(config: AIMatchingConfig) -> AIMatcherInstallStatus:
    path = config.matchanything_weights_path
    path_exists = None if path is None else Path(path).exists()
    hf_files_ready = _matchanything_hf_files_ready(path)
    hf_missing = _matchanything_hf_missing_modules()
    module_name = _matchanything_module_name()
    if path_exists is True and hf_files_ready:
        required: tuple[str, ...] = ("torch", "transformers", "safetensors")
        missing = hf_missing
        available = not missing
        if missing:
            note = "Instale PyTorch, Transformers e SafeTensors compatíveis."
        else:
            note = (
                "Disponível via Hugging Face/Transformers; diagnóstico experimental "
                "e StrongGeometricVerifier continuam obrigatórios."
            )
    else:
        required = ("torch", module_name or "matchanything|match_anything")
        missing = tuple(
            module
            for module in required
            if module.startswith("torch") and not _module_installed(module)
        )
        if module_name is None:
            missing = (*missing, "matchanything|match_anything")
        available = not missing and path_exists is True
        if missing and path_exists is True:
            note = (
                "Modelo local existe, mas faltam backend HF/Transformers compatível "
                "ou pacote clássico matchanything|match_anything."
            )
        elif path is None:
            note = "matchanything_weights_path é obrigatório; não há download automático."
        elif path_exists is False:
            note = "matchanything_weights_path informado, mas arquivo não existe."
        else:
            note = "Disponível para diagnóstico experimental via pacote clássico."
    return AIMatcherInstallStatus(
        name="matchanything",
        registered=True,
        available=available,
        production_safe=config.matchanything_allow_auto_accept,
        required_modules=required,
        missing_modules=missing,
        device=config.device,
        model_name="matchanything_experimental",
        model_path=path,
        model_path_exists=path_exists,
        note=note,
    )


def _matchanything_hf_files_ready(weights_path: str | None) -> bool:
    model_dir = _matchanything_hf_model_dir(weights_path)
    return model_dir is not None


def _matchanything_hf_model_dir(weights_path: str | None) -> Path | None:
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


def _matchanything_hf_missing_modules() -> tuple[str, ...]:
    missing = [
        module
        for module in ("torch", "transformers", "safetensors")
        if not _module_installed(module)
    ]
    if "transformers" not in missing and not _transformers_keypoint_api_available():
        missing.append("transformers.AutoModelForKeypointMatching")
    return tuple(missing)




def _torch_runtime_info() -> tuple[str | None, bool, str | None]:
    if not _module_installed("torch"):
        return None, False, None
    try:
        torch = cast(Any, importlib.import_module("torch"))
        cuda_available = bool(torch.cuda.is_available())
        device_name = str(torch.cuda.get_device_name(0)) if cuda_available else None
        return str(torch.__version__), cuda_available, device_name
    except (ImportError, RuntimeError, AttributeError):
        return None, False, None


__all__ = [
    "AIMatcherInstallStatus",
    "AIMatchingInstallReport",
    "check_ai_matchers",
]
