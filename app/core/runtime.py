from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from app.core.config import get_settings


@dataclass(frozen=True, slots=True)
class RuntimeCapabilities:
    environment: str
    synthetic_demo_enabled: bool
    demo_indexes_enabled: bool
    aoi_fallback_enabled: bool
    production_hardening_enabled: bool

    def to_json(self) -> dict[str, object]:
        return {
            "environment": self.environment,
            "synthetic_demo_enabled": self.synthetic_demo_enabled,
            "demo_indexes_enabled": self.demo_indexes_enabled,
            "aoi_fallback_enabled": self.aoi_fallback_enabled,
            "production_hardening_enabled": self.production_hardening_enabled,
        }


def _truthy(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "sim", "on"}
    return False


def payload_config(payload: Mapping[str, object]) -> Mapping[str, object]:
    value = payload.get("config")
    if isinstance(value, Mapping):
        return value
    return {}


def request_allows_synthetic_demo(payload: Mapping[str, object]) -> bool:
    settings = get_settings()
    if settings.allow_synthetic_demo:
        return True
    config = payload_config(payload)
    return _truthy(config.get("allow_synthetic_demo"))


def request_allows_aoi_fallback(payload: Mapping[str, object]) -> bool:
    settings = get_settings()
    if settings.allow_aoi_fallback:
        return True
    config = payload_config(payload)
    return _truthy(config.get("allow_aoi_fallback"))


def demo_indexes_allowed(*, allow_demo: bool = False) -> bool:
    settings = get_settings()
    return settings.enable_demo_indexes or allow_demo


def visible_demo_sources_allowed() -> bool:
    settings = get_settings()
    return settings.enable_demo_indexes or settings.allow_synthetic_demo


def reject_mock_tile_source_if_disabled(
    url_template: str,
    *,
    allow_demo: bool = False,
) -> None:
    if not url_template.startswith(("mock://", "fixture://")):
        return
    if demo_indexes_allowed(allow_demo=allow_demo):
        return
    raise ValueError(
        "mock_tile_source_disabled_in_production: mock:// e fixture:// exigem "
        "allow_demo=true ou GEORREF_ENABLE_DEMO_INDEXES=true."
    )


def runtime_capabilities() -> RuntimeCapabilities:
    settings = get_settings()
    return RuntimeCapabilities(
        environment=settings.env,
        synthetic_demo_enabled=settings.allow_synthetic_demo,
        demo_indexes_enabled=settings.enable_demo_indexes,
        aoi_fallback_enabled=settings.allow_aoi_fallback,
        production_hardening_enabled=settings.production_hardening_enabled,
    )


__all__ = [
    "RuntimeCapabilities",
    "demo_indexes_allowed",
    "reject_mock_tile_source_if_disabled",
    "request_allows_aoi_fallback",
    "request_allows_synthetic_demo",
    "runtime_capabilities",
    "visible_demo_sources_allowed",
]
