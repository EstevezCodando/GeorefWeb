from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.domain.geometry import Bounds, bounds_to_epsg3857, bounds_to_epsg4326


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    app_js = (root / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")
    index_html = (root / "app" / "web" / "static" / "index.html").read_text(encoding="utf-8")
    service_py = (root / "app" / "core" / "search" / "service.py").read_text(encoding="utf-8")
    location_py = (root / "app" / "application" / "location_search.py").read_text(
        encoding="utf-8"
    )
    bounds = Bounds(minx=-48.0, miny=-16.0, maxx=-47.0, maxy=-15.0, crs="EPSG:4326")
    mercator = bounds_to_epsg3857(bounds)
    roundtrip = bounds_to_epsg4326(mercator)
    checks = {
        "status": "ok",
        "ui_sends_epsg3857_aoi": "crs: 'EPSG:3857'" in app_js,
        "ui_candidate_hover": "candidate-hover-tooltip" in app_js,
        "ui_prior_gpkg_import": "prior-gpkg-input" in index_html,
        "batch_gpkg_export": "location_search_results.gpkg" in location_py,
        "candidate_points_layer": "candidate_points" in location_py,
        "cluster_distance_meters": "cluster_distance_meters" in location_py,
        "search_geometry_prior_3857": "bounds_to_epsg3857" in service_py,
        "roundtrip_ok": abs(roundtrip.minx - bounds.minx) < 1e-6,
    }
    if not all(value for key, value in checks.items() if key != "status"):
        checks["status"] = "error"
    print(json.dumps(checks, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
