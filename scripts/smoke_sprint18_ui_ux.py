from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    html = (ROOT / "app" / "web" / "static" / "index.html").read_text(encoding="utf-8")
    js = (ROOT / "app" / "web" / "static" / "app.js").read_text(encoding="utf-8")
    css = (ROOT / "app" / "web" / "static" / "styles.css").read_text(encoding="utf-8")
    checks = {
        "mode_tooltips": "Rápido:" in html and "Equilibrado:" in html and "Rigoroso:" in html,
        "mbtiles_dropdown": "existing-mbtiles" in html and "Atualizar MBTiles" in html,
        "search_tooltips": "Máx. tiles" in html and "Baixar/retomar referência local" in html,
        "scale_lock": (
            "FINAL_SCALE_DENOMINATOR = 60000" in js
            and "lockMapToAoiForFinalProcessing" in js
        ),
        "drawn_polygon_payload": "aoi_source: 'drawn_polygon'" in js,
        "busy_map_lock": "setUiBusy(true" in js and "getInteractions" in js,
        "tooltip_css": ".tooltip-dot" in css,
    }
    status = "ok" if all(checks.values()) else "error"
    print(json.dumps({"status": status, **checks}, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
