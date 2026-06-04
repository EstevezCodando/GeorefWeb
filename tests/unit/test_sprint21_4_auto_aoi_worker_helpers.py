from __future__ import annotations

import importlib
import sys
import types
from collections.abc import Callable

from app.core.georeferencing import RealReferenceJobInput
from app.core.tiling.types import TileSourceKind
from app.domain.geometry import Bounds


def _install_worker_dependency_stubs() -> None:
    try:
        import celery  # noqa: F401
    except ModuleNotFoundError:
        celery_module = types.ModuleType("celery")

        class _CeleryStub:
            def __init__(self, *_args: object, **_kwargs: object) -> None:
                self.conf: dict[str, object] = {}

            def task(
                self, *_args: object, **_kwargs: object
            ) -> Callable[[Callable[..., object]], Callable[..., object]]:
                def decorator(function: Callable[..., object]) -> Callable[..., object]:
                    return function

                return decorator

        celery_module.Celery = _CeleryStub
        sys.modules["celery"] = celery_module

    try:
        import psycopg
        import psycopg.rows  # noqa: F401
    except ModuleNotFoundError:
        psycopg_module = types.ModuleType("psycopg")
        rows_module = types.ModuleType("psycopg.rows")
        rows_module.dict_row = object()
        psycopg_module.rows = rows_module
        sys.modules["psycopg"] = psycopg_module
        sys.modules["psycopg.rows"] = rows_module


def _tasks_module() -> types.ModuleType:
    _install_worker_dependency_stubs()
    return importlib.import_module("app.workers.tasks")


def _reference() -> RealReferenceJobInput:
    return RealReferenceJobInput(
        source_id="mock",
        kind=TileSourceKind.XYZ,
        url_template="mock://tiles/{z}/{x}/{y}",
        bounds=Bounds(minx=-44.0, miny=-23.0, maxx=-43.0, maxy=-22.0, crs="EPSG:4326"),
        accepted_terms=True,
        provider="mock",
        zoom=13,
        max_tiles=64,
        allow_demo=True,
    )


def _payload() -> dict[str, object]:
    return {
        "images": ["upload://img-001", "upload://img-002"],
        "config": {
            "auto_aoi": {
                "enabled": True,
                "mode": "balanced",
                "policy": {"buffer_percent": 0.15, "min_buffer_m": 300},
                "decisions": [
                    {
                        "image_id": "upload://img-001",
                        "asset_uri": "upload://img-001",
                        "selected": True,
                        "strategy": "rank1_strong",
                        "confidence": "high",
                        "bounds": {
                            "minx": -43.8,
                            "miny": -22.8,
                            "maxx": -43.7,
                            "maxy": -22.7,
                            "crs": "EPSG:4326",
                        },
                        "source_rank": 1,
                        "score_total": 0.91,
                        "score_visual": 0.89,
                    }
                ],
            }
        },
    }


def test_auto_aoi_state_uses_decision_bounds_for_image_reference() -> None:
    tasks = _tasks_module()
    reference = _reference()

    state = tasks._auto_aoi_runtime_state_for_image(
        _payload(),
        reference,
        asset_uri="upload://img-001",
        image_index=1,
    )

    assert state.enabled is True
    assert state.selected_bounds is not None
    assert state.reference.bounds.minx == -43.8
    assert state.reference.bounds.maxx == -43.7
    assert reference.bounds.minx == -44.0


def test_auto_aoi_state_falls_back_to_original_when_decision_is_missing() -> None:
    tasks = _tasks_module()
    reference = _reference()

    state = tasks._auto_aoi_runtime_state_for_image(
        _payload(),
        reference,
        asset_uri="upload://missing",
        image_index=99,
    )

    assert state.enabled is True
    assert state.selected_bounds is None
    assert state.reference.bounds == reference.bounds
    assert "auto_aoi_decision_not_found" in state.warnings


def test_auto_aoi_default_fallback_levels_include_original_safety_net() -> None:
    tasks = _tasks_module()

    levels = tasks._auto_aoi_fallback_levels(_payload())

    assert [level.name for level in levels] == ["auto_aoi_30", "original_aoi"]


def test_auto_aoi_can_limit_fallback_to_selected_buffer_when_configured() -> None:
    tasks = _tasks_module()
    payload = _payload()
    config = payload["config"]
    assert isinstance(config, dict)
    auto_aoi = config["auto_aoi"]
    assert isinstance(auto_aoi, dict)
    auto_aoi["fallback"] = {"max_levels": 1}

    levels = tasks._auto_aoi_fallback_levels(payload)

    assert [level.name for level in levels] == ["auto_aoi_30"]


def test_auto_aoi_can_include_original_aoi_when_explicitly_configured() -> None:
    tasks = _tasks_module()
    payload = _payload()
    config = payload["config"]
    assert isinstance(config, dict)
    auto_aoi = config["auto_aoi"]
    assert isinstance(auto_aoi, dict)
    auto_aoi["fallback"] = {"max_levels": 2}

    levels = tasks._auto_aoi_fallback_levels(payload)

    assert [level.name for level in levels] == ["auto_aoi_30", "original_aoi"]


def test_auto_aoi_level_bounds_support_original_and_skip_unavailable_topk() -> None:
    tasks = _tasks_module()
    reference = _reference()
    selected = Bounds(minx=-43.8, miny=-22.8, maxx=-43.7, maxy=-22.7, crs="EPSG:4326")

    original_bounds = tasks._auto_aoi_bounds_for_level(
        tasks._AutoAoiFallbackLevel(name="original", source="original"),
        decision=None,
        selected_bounds=selected,
        original_reference=reference,
    )
    topk_bounds = tasks._auto_aoi_bounds_for_level(
        tasks._AutoAoiFallbackLevel(name="top3", source="topk", top_k=3),
        decision=None,
        selected_bounds=selected,
        original_reference=reference,
    )

    assert original_bounds == reference.bounds
    assert topk_bounds is None
