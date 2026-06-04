from __future__ import annotations

import json
import os
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _install_optional_dependency_stubs() -> None:
    try:
        import celery  # noqa: F401
    except ModuleNotFoundError:
        celery_module = types.ModuleType("celery")

        class _CeleryStub:
            def __init__(self, *_args: object, **_kwargs: object) -> None:
                self.conf: dict[str, object] = {}

            def task(self, *_args: object, **_kwargs: object) -> object:
                def decorator(function: object) -> object:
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


def _set_hardened_environment(tmp: Path) -> None:
    os.environ["GEORREF_ENV"] = "production"
    os.environ["GEORREF_WORKDIR"] = str(tmp / "workdir")
    os.environ["GEORREF_UPLOAD_DIR"] = str(tmp / "uploads")
    os.environ["GEORREF_ARTIFACT_DIR"] = str(tmp / "artifacts")
    os.environ["GEORREF_MBTILES_DIR"] = str(tmp / "mbtiles")
    os.environ["GEORREF_PRODUCTION_HARDENING_ENABLED"] = "true"
    os.environ["GEORREF_ALLOW_SYNTHETIC_DEMO"] = "false"
    os.environ["GEORREF_ENABLE_DEMO_INDEXES"] = "false"
    os.environ["GEORREF_ALLOW_AOI_FALLBACK"] = "false"


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="georref_sprint26_") as raw_tmp:
        tmp = Path(raw_tmp)
        _set_hardened_environment(tmp)

        _install_optional_dependency_stubs()

        from app.core.config import get_settings

        get_settings.cache_clear()

        from app.core.tiling.math import tile_bounds
        from app.core.tiling.types import TileCoord
        from app.main import create_app
        from fastapi.testclient import TestClient

        client = TestClient(create_app())
        coord = TileCoord(z=3, x=2, y=3)
        bounds = tile_bounds(coord)
        bounds_payload = {
            "minx": bounds.minx,
            "miny": bounds.miny,
            "maxx": bounds.maxx,
            "maxy": bounds.maxy,
            "crs": bounds.crs,
        }

        sources_response = client.get("/api/v1/reference-sources")
        sources_response.raise_for_status()
        source_ids = [source["id"] for source in sources_response.json()["sources"]]
        if "reference_smoke" in source_ids:
            raise AssertionError("reference_smoke apareceu com hardening de produção ativo.")

        empty_index = client.post("/api/v1/location-search/indexes", json={})
        if empty_index.status_code != 422:
            raise AssertionError("Chamada vazia deveria falhar em vez de criar índice demo.")

        demo_index = client.post(
            "/api/v1/location-search/indexes",
            json={"index_id": "blocked-demo", "mode": "demo"},
        )
        if demo_index.status_code != 422:
            raise AssertionError("Índice demo sem allow_demo deveria ser bloqueado.")

        blocked_mock_index = client.post(
            "/api/v1/location-search/indexes",
            json={
                "index_id": "blocked-mock",
                "mode": "real",
                "source_id": "mock_xyz",
                "kind": "xyz",
                "url_template": "mock://tiles/{z}/{x}/{y}",
                "accepted_terms": True,
                "bounds": bounds_payload,
                "zoom": coord.z,
                "max_tiles": 4,
            },
        )
        if blocked_mock_index.status_code != 422:
            raise AssertionError("mock:// sem allow_demo deveria ser bloqueado.")
        if "mock_tile_source_disabled_in_production" not in blocked_mock_index.text:
            raise AssertionError("Erro de mock:// bloqueado não trouxe código explícito.")

        allowed_mock_index = client.post(
            "/api/v1/location-search/indexes",
            json={
                "index_id": "allowed-mock",
                "mode": "real",
                "source_id": "mock_xyz",
                "kind": "xyz",
                "url_template": "mock://tiles/{z}/{x}/{y}",
                "accepted_terms": True,
                "bounds": bounds_payload,
                "zoom": coord.z,
                "max_tiles": 4,
                "allow_demo": True,
            },
        )
        if allowed_mock_index.status_code != 200:
            raise AssertionError(
                f"mock:// com allow_demo deveria passar: {allowed_mock_index.text}"
            )

        blocked_cache = client.post(
            "/api/v1/tile-cache/jobs",
            json={
                "source_id": "mock_xyz",
                "kind": "xyz",
                "url_template": "mock://tiles/{z}/{x}/{y}.png",
                "accepted_terms": True,
                "bounds": bounds_payload,
                "min_zoom": coord.z,
                "max_zoom": coord.z,
                "max_tiles": 4,
                "mbtiles_name": "blocked-cache.mbtiles",
            },
        )
        if blocked_cache.status_code != 422:
            raise AssertionError("Cache mock:// sem allow_demo deveria ser bloqueado.")
        if "mock_tile_source_disabled_in_production" not in blocked_cache.text:
            raise AssertionError("Erro de cache mock:// bloqueado não trouxe código explícito.")

        print(
            json.dumps(
                {
                    "status": "ok",
                    "reference_smoke_visible": False,
                    "empty_index_status": empty_index.status_code,
                    "demo_index_status": demo_index.status_code,
                    "blocked_mock_index_status": blocked_mock_index.status_code,
                    "allowed_mock_index_status": allowed_mock_index.status_code,
                    "blocked_cache_status": blocked_cache.status_code,
                },
                ensure_ascii=False,
                sort_keys=True,
            )
        )


if __name__ == "__main__":
    main()
