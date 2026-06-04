from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    html = (ROOT / "app" / "web" / "static" / "index.html").read_text(encoding="utf-8")
    js = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")
    tasks = (ROOT / "app" / "workers" / "tasks.py").read_text(encoding="utf-8")
    persistent_cache = (ROOT / "app" / "core" / "tiling" / "persistent_cache.py").read_text(
        encoding="utf-8"
    )
    checks = {
        "aoi_3857_ui": "AOI EPSG:3857 bbox" in js and "aoi_web_mercator" in js,
        "clear_jobs_button": "clear-jobs" in html and "clearJobsList" in js,
        "mbtiles_final_reference": (
            "final-reference-mbtiles" in html
            and "source.id === 'local_mbtiles'" in js
            and "mbtiles://" in js
        ),
        "mbtiles_search_final_separated": (
            "Selecionar MBTiles para busca nacional" in js
            and "Selecionar MBTiles para georreferenciamento final" in js
            and "final_reference_mode" in js
        ),
        "aoi_area_km2": "aoi_area_km2_epsg3857" in js and "aoi-area-output" in html,
        "output_names": "_georref.cog.tif" in tasks and "_georref_gcps_matches" in tasks,
        "mbtiles_backend": "mbtiles_path" in tasks and "mbtiles://" in tasks,
        "mbtiles_3857_metadata": "georref:bounds_epsg3857" in persistent_cache,
    }
    payload = {"status": "ok" if all(checks.values()) else "error", **checks}
    print(json.dumps(payload, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
