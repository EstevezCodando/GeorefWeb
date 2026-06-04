from __future__ import annotations

import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def _assert_contains(text: str, token: str, where: str) -> None:
    if token not in text:
        raise AssertionError(f"Token ausente em {where}: {token}")


def main() -> None:
    app_js = _read("app/web/static/app.js")
    index_html = _read("app/web/static/index.html")
    styles = _read("app/web/static/styles.css")
    tile_cache = _read("app/api/tile_cache.py")
    readme = _read("README.md")

    for token in (
        "const FINAL_REFERENCE_ZOOM = 13",
        "function finalReferenceZoom()",
        "candidate_zoom: finalReferenceZoom()",
        "setMapInteractionsLocked(locked)",
        "operational_bounds",
        "bounds_epsg3857",
        "lightglue_allow_download: Boolean($('#lightglue-allow-download')?.checked)",
        "efficientloftr_weights_path",
        "matchanything_weights_path",
    ):
        _assert_contains(app_js, token, "app/web/static/app.js")

    if "candidate_zoom: Number($('#tile-cache-max-zoom')" in app_js:
        raise AssertionError("Job final ainda usa tile-cache-max-zoom como candidate_zoom.")

    for token in (
        "final-reference-zoom",
        "Zoom final fixo: z13",
        "lightglue-allow-download",
        "efficientloftr-weights-path",
        "matchanything-weights-path",
    ):
        _assert_contains(index_html, token, "app/web/static/index.html")

    for token in ("metadata-card", "final-scale-card", "body.map-locked"):
        _assert_contains(styles, token, "app/web/static/styles.css")

    for token in ("operational_bounds", "operational_bounds_crs", "EPSG:3857"):
        _assert_contains(tile_cache, token, "app/api/tile_cache.py")
    ast.parse(tile_cache)

    _assert_contains(readme, "Patch 29.2", "README.md")
    if "Metadata bounds lon/lat EPSG:4326" in app_js:
        raise AssertionError("UI ainda apresenta bounds lon/lat como metadata operacional.")

    print(json.dumps({"status": "ok", "patch": "29.2"}, sort_keys=True))


if __name__ == "__main__":
    main()
