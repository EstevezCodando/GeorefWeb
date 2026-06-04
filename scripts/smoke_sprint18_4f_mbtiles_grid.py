from __future__ import annotations

import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.api.reference_grid import router as reference_grid_router  # noqa: E402
from app.api.tile_cache import router as tile_cache_router  # noqa: E402
from app.core.config import Settings, get_settings  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


def override_settings(tmpdir: Path) -> Settings:
    return Settings(
        workdir=tmpdir / "work",
        upload_dir=tmpdir / "uploads",
        artifact_dir=tmpdir / "artifacts",
        backup_dir=tmpdir / "backups",
        mbtiles_dir=tmpdir / "mbtiles",
        ai_model_dir=tmpdir / "models",
        production_hardening_enabled=False,
    )


def make_mbtiles(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as con:
        con.execute("CREATE TABLE metadata (name TEXT, value TEXT)")
        con.execute(
            """
            CREATE TABLE tiles (
                zoom_level INTEGER,
                tile_column INTEGER,
                tile_row INTEGER,
                tile_data BLOB
            )
            """
        )
        con.executemany(
            "INSERT INTO metadata VALUES (?, ?)",
            [
                ("name", "smoke"),
                ("format", "png"),
                ("bounds", "-48.0,-16.0,-47.9,-15.9"),
                ("georref:bounds_epsg3857", "-5343335,-1804722,-5332203,-1793339"),
                ("minzoom", "15"),
                ("maxzoom", "15"),
            ],
        )
        # URL below uses XYZ y=14767; backend converts to TMS row=18000 for z15.
        con.execute("INSERT INTO tiles VALUES (?, ?, ?, ?)", (15, 12000, 18000, b"not-a-real-png"))
        con.commit()


def build_app(settings: Settings) -> FastAPI:
    smoke_app = FastAPI()
    smoke_app.include_router(tile_cache_router)
    smoke_app.include_router(reference_grid_router)
    smoke_app.dependency_overrides[get_settings] = lambda: settings
    return smoke_app


def main() -> None:
    with tempfile.TemporaryDirectory() as raw_tmp:
        tmp = Path(raw_tmp)
        settings = override_settings(tmp)
        settings.ensure_directories()
        make_mbtiles(settings.mbtiles_dir / "smoke.mbtiles")
        client = TestClient(build_app(settings))

        metadata = client.get("/api/v1/tile-cache/mbtiles/smoke.mbtiles/metadata")
        assert metadata.status_code == 200, metadata.text
        payload = metadata.json()
        assert payload["zooms"] == [15]
        assert payload["bounds"] == [-48.0, -16.0, -47.9, -15.9]
        assert payload["bounds_epsg3857"] == [-5343335.0, -1804722.0, -5332203.0, -1793339.0]

        tile = client.get("/api/v1/tile-cache/mbtiles/smoke.mbtiles/tiles/15/12000/14767")
        assert tile.status_code == 200, tile.text
        assert tile.headers["content-type"].startswith("image/png")

        grid = client.get("/api/v1/reference-grid/mi-100k")
        assert grid.status_code == 200, grid.text
        grid_payload = grid.json()
        assert grid_payload["type"] == "FeatureCollection"
        assert len(grid_payload["features"]) > 0

    print("smoke_sprint18_4f_mbtiles_grid: ok")


if __name__ == "__main__":
    main()
