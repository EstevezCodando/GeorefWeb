from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

_ALLOWED_POLICIES = {
    "off",
    "diagnostic_only",
    "failed_candidates_only",
    "cascade",
    "force_ai",
}
_ALLOWED_DEVICES = {"auto", "cpu", "cuda"}
_ALLOWED_FAKE_MODES = {"success", "failure", "timeout", "unavailable"}
_ALLOWED_LIGHTGLUE_EXTRACTORS = {"superpoint", "disk", "aliked"}
_DEFAULT_RUN_AFTER_REASONS = (
    "too_few_matches",
    "too_few_inliers",
    "low_inlier_ratio",
    "high_leave_one_out_rmse",
    "homography_estimation_failed",
    "ill_conditioned_homography",
    "degenerate_homography",
    "implausible_projected_area",
    "excessive_shear",
)
_DEFAULT_SKIP_AFTER_REASONS = (
    "no_candidate_patches",
    "reference_unavailable",
    "low_visual_score",
)


@dataclass(frozen=True, slots=True)
class AIMatchingConfig:
    enabled: bool = False
    policy: str = "off"
    matchers: tuple[str, ...] = ()
    top_failed_attempts: int = 3
    max_candidates: int = 3
    max_pairs_per_image: int = 3
    max_seconds_per_pair: float = 30.0
    max_image_side: int = 1600
    max_matches: int = 5000
    device: str = "auto"
    fallback_device: str = "cpu"
    min_classical_score_visual: float = 0.85
    run_after_reasons: tuple[str, ...] = _DEFAULT_RUN_AFTER_REASONS
    skip_after_reasons: tuple[str, ...] = _DEFAULT_SKIP_AFTER_REASONS
    save_diagnostics: bool = True
    acceptance_requires_strong_verifier: bool = True
    warnings: tuple[str, ...] = field(default_factory=tuple)
    requested: bool = False
    fake_mode: str = "success"
    lightglue_extractor: str = "superpoint"
    lightglue_max_keypoints: int = 2048
    lightglue_filter_threshold: float = 0.1
    lightglue_weights_path: str | None = None
    lightglue_allow_download: bool = False
    efficientloftr_weights_path: str | None = None
    efficientloftr_max_image_side: int = 1280
    efficientloftr_max_matches: int = 3000
    efficientloftr_confidence_threshold: float = 0.2
    efficientloftr_spatial_nms_px: int = 12
    matchanything_weights_path: str | None = None
    matchanything_experimental: bool = True
    matchanything_allow_auto_accept: bool = False

    def to_json(self) -> dict[str, object]:
        return {
            "enabled": self.enabled,
            "policy": self.policy,
            "matchers": list(self.matchers),
            "top_failed_attempts": self.top_failed_attempts,
            "max_candidates": self.max_candidates,
            "max_pairs_per_image": self.max_pairs_per_image,
            "max_seconds_per_pair": self.max_seconds_per_pair,
            "max_image_side": self.max_image_side,
            "max_matches": self.max_matches,
            "device": self.device,
            "fallback_device": self.fallback_device,
            "min_classical_score_visual": self.min_classical_score_visual,
            "run_after_reasons": list(self.run_after_reasons),
            "skip_after_reasons": list(self.skip_after_reasons),
            "save_diagnostics": self.save_diagnostics,
            "acceptance_requires_strong_verifier": self.acceptance_requires_strong_verifier,
            "warnings": list(self.warnings),
            "fake_mode": self.fake_mode,
            "lightglue_extractor": self.lightglue_extractor,
            "lightglue_max_keypoints": self.lightglue_max_keypoints,
            "lightglue_filter_threshold": self.lightglue_filter_threshold,
            "lightglue_weights_path": self.lightglue_weights_path,
            "lightglue_allow_download": self.lightglue_allow_download,
            "efficientloftr_weights_path": self.efficientloftr_weights_path,
            "efficientloftr_max_image_side": self.efficientloftr_max_image_side,
            "efficientloftr_max_matches": self.efficientloftr_max_matches,
            "efficientloftr_confidence_threshold": self.efficientloftr_confidence_threshold,
            "efficientloftr_spatial_nms_px": self.efficientloftr_spatial_nms_px,
            "matchanything_weights_path": self.matchanything_weights_path,
            "matchanything_experimental": self.matchanything_experimental,
            "matchanything_allow_auto_accept": self.matchanything_allow_auto_accept,
        }


def parse_ai_matching_config(
    payload: Mapping[str, object] | None,
    *,
    processing_mode: str = "balanced",
) -> AIMatchingConfig:
    """Parseia `ai_*` de forma tolerante, com defaults seguros e sem crash."""

    source = payload or {}
    warnings: list[str] = []
    requested = _has_ai_request(source)
    enabled = _as_bool(source.get("ai_enabled"), False)
    raw_policy = str(source.get("ai_policy") or ("diagnostic_only" if enabled else "off")).lower()
    policy = raw_policy if raw_policy in _ALLOWED_POLICIES else "off"
    if policy != raw_policy:
        warnings.append(f"invalid_ai_policy:{raw_policy}")
    if policy == "off":
        enabled = False

    mode = str(processing_mode or source.get("mode") or "balanced").lower()
    # Patch 29.3: IA explicitamente solicitada não é desligada silenciosamente
    # no modo rápido. O modo rápido continua barato no clássico; se o usuário
    # ligar IA, o relatório deve refletir tentativa real ou erro real do matcher.
    if enabled and mode == "fast":
        warnings.append("ai_enabled_in_fast_mode_explicitly_respected")

    matchers = _as_str_tuple(source.get("ai_matchers"))
    if enabled and not matchers:
        matchers = ("lightglue",)
        warnings.append("ai_matchers_defaulted_to_lightglue")
    matchers = _dedupe(matchers)

    device = _device_or_default(source.get("ai_device"), "auto", warnings, "ai_device")
    fallback_device = _device_or_default(
        source.get("ai_fallback_device"), "cpu", warnings, "ai_fallback_device"
    )
    acceptance_requires = _as_bool(source.get("ai_acceptance_requires_strong_verifier"), True)
    if not acceptance_requires:
        acceptance_requires = True
        warnings.append("ai_acceptance_requires_strong_verifier_forced_true")

    fake_mode = str(source.get("ai_fake_mode") or "success").lower()
    if fake_mode not in _ALLOWED_FAKE_MODES:
        warnings.append(f"invalid_ai_fake_mode:{fake_mode}")
        fake_mode = "success"

    lightglue_extractor = str(source.get("lightglue_extractor") or "superpoint").lower()
    if lightglue_extractor not in _ALLOWED_LIGHTGLUE_EXTRACTORS:
        warnings.append(f"invalid_lightglue_extractor:{lightglue_extractor}")
        lightglue_extractor = "superpoint"

    lightglue_max_keypoints = _bounded_int(
        source.get("lightglue_max_keypoints"),
        2048,
        minimum=128,
        maximum=8192,
        warnings=warnings,
    )
    lightglue_filter_threshold = _bounded_float(
        source.get("lightglue_filter_threshold"),
        0.1,
        minimum=0.0,
        maximum=1.0,
        warnings=warnings,
    )

    efficientloftr_max_image_side = _bounded_int(
        source.get("efficientloftr_max_image_side"),
        1280,
        minimum=128,
        maximum=4096,
        warnings=warnings,
    )
    efficientloftr_max_matches = _bounded_int(
        source.get("efficientloftr_max_matches"),
        3000,
        minimum=8,
        maximum=50_000,
        warnings=warnings,
    )
    efficientloftr_confidence_threshold = _bounded_float(
        source.get("efficientloftr_confidence_threshold"),
        0.2,
        minimum=0.0,
        maximum=1.0,
        warnings=warnings,
    )
    efficientloftr_spatial_nms_px = _bounded_int(
        source.get("efficientloftr_spatial_nms_px"),
        12,
        minimum=0,
        maximum=256,
        warnings=warnings,
    )

    return AIMatchingConfig(
        enabled=enabled,
        policy=policy,
        matchers=matchers,
        top_failed_attempts=_bounded_int(
            source.get("ai_top_failed_attempts"), 3, minimum=0, maximum=20, warnings=warnings
        ),
        max_candidates=_bounded_int(
            source.get("ai_max_candidates"), 3, minimum=1, maximum=50, warnings=warnings
        ),
        max_pairs_per_image=_bounded_int(
            source.get("ai_max_pairs_per_image"), 3, minimum=0, maximum=50, warnings=warnings
        ),
        max_seconds_per_pair=_bounded_float(
            source.get("ai_max_seconds_per_pair"),
            30.0,
            minimum=0.1,
            maximum=600.0,
            warnings=warnings,
        ),
        max_image_side=_bounded_int(
            source.get("ai_max_image_side"),
            1600,
            minimum=128,
            maximum=4096,
            warnings=warnings,
        ),
        max_matches=_bounded_int(
            source.get("ai_max_matches"),
            5000,
            minimum=8,
            maximum=100_000,
            warnings=warnings,
        ),
        device=device,
        fallback_device=fallback_device,
        min_classical_score_visual=_bounded_float(
            source.get("ai_min_classical_score_visual"),
            0.0 if enabled and requested else 0.85,
            minimum=0.0,
            maximum=1.0,
            warnings=warnings,
        ),
        run_after_reasons=_as_reason_tuple(
            source.get("ai_run_after_reasons"), _DEFAULT_RUN_AFTER_REASONS
        ),
        skip_after_reasons=_as_reason_tuple(
            source.get("ai_skip_after_reasons"), _DEFAULT_SKIP_AFTER_REASONS
        ),
        save_diagnostics=_as_bool(source.get("ai_save_diagnostics"), True),
        acceptance_requires_strong_verifier=acceptance_requires,
        warnings=tuple(warnings),
        requested=requested or enabled or bool(matchers),
        fake_mode=fake_mode,
        lightglue_extractor=lightglue_extractor,
        lightglue_max_keypoints=lightglue_max_keypoints,
        lightglue_filter_threshold=lightglue_filter_threshold,
        lightglue_weights_path=_optional_str(source.get("lightglue_weights_path")),
        lightglue_allow_download=_as_bool(source.get("lightglue_allow_download"), False),
        efficientloftr_weights_path=_optional_str(source.get("efficientloftr_weights_path")),
        efficientloftr_max_image_side=efficientloftr_max_image_side,
        efficientloftr_max_matches=efficientloftr_max_matches,
        efficientloftr_confidence_threshold=efficientloftr_confidence_threshold,
        efficientloftr_spatial_nms_px=efficientloftr_spatial_nms_px,
        matchanything_weights_path=_optional_str(source.get("matchanything_weights_path")),
        matchanything_experimental=_as_bool(source.get("matchanything_experimental"), True),
        matchanything_allow_auto_accept=_as_bool(
            source.get("matchanything_allow_auto_accept"), False
        ),
    )


def _has_ai_request(source: Mapping[str, object]) -> bool:
    return any(
        key.startswith("ai_")
        or key.startswith("lightglue_")
        or key.startswith("efficientloftr_")
        or key.startswith("matchanything_")
        for key in source
    )


def _as_bool(value: object, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, int | float):
        return bool(value)
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"1", "true", "yes", "sim", "on"}:
            return True
        if normalized in {"0", "false", "no", "nao", "não", "off"}:
            return False
    return default


def _as_str_tuple(value: object) -> tuple[str, ...]:
    if isinstance(value, str):
        items = [part.strip() for part in value.split(",")]
    elif isinstance(value, Iterable):
        items = [str(item).strip() for item in value]
    else:
        items = []
    return tuple(item for item in items if item)


def _dedupe(values: tuple[str, ...]) -> tuple[str, ...]:
    result: list[str] = []
    for value in values:
        normalized = value.strip().lower()
        if normalized and normalized not in result:
            result.append(normalized)
    return tuple(result)


def _as_reason_tuple(value: object, default: tuple[str, ...]) -> tuple[str, ...]:
    reasons = _dedupe(_as_str_tuple(value))
    return reasons or default


def _device_or_default(
    value: object,
    default: str,
    warnings: list[str],
    field_name: str,
) -> str:
    normalized = str(value or default).lower()
    if normalized in _ALLOWED_DEVICES:
        return normalized
    warnings.append(f"invalid_{field_name}:{normalized}")
    return default


def _bounded_int(
    value: object,
    default: int,
    *,
    minimum: int,
    maximum: int,
    warnings: list[str],
) -> int:
    try:
        if value is None:
            parsed = default
        elif isinstance(value, (int, str, bytes, bytearray)):
            parsed = int(value)
        else:
            warnings.append(f"invalid_int:{value}")
            return default
    except (TypeError, ValueError):
        warnings.append(f"invalid_int:{value}")
        return default

    if parsed < minimum:
        warnings.append(f"int_below_min:{parsed}->{minimum}")
        return minimum
    if parsed > maximum:
        warnings.append(f"int_above_max:{parsed}->{maximum}")
        return maximum
    return parsed


def _bounded_float(
    value: object,
    default: float,
    *,
    minimum: float,
    maximum: float,
    warnings: list[str],
) -> float:
    try:
        if value is None:
            parsed = default
        elif isinstance(value, (int, float, str, bytes, bytearray)):
            parsed = float(value)
        else:
            warnings.append(f"invalid_float:{value}")
            return default
    except (TypeError, ValueError):
        warnings.append(f"invalid_float:{value}")
        return default

    if parsed < minimum:
        warnings.append(f"float_below_min:{parsed}->{minimum}")
        return minimum
    if parsed > maximum:
        warnings.append(f"float_above_max:{parsed}->{maximum}")
        return maximum
    return parsed


def _optional_str(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


__all__ = ["AIMatchingConfig", "parse_ai_matching_config"]
