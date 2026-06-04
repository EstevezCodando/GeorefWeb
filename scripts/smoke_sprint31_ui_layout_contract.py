from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "app/web/static/index.html"
STYLES = ROOT / "app/web/static/styles.css"
APP_JS = ROOT / "app/web/static/app.js"


def _assert_contains(text: str, token: str, where: str) -> None:
    if token not in text:
        raise AssertionError(f"Token ausente em {where}: {token}")


def _assert_not_contains(text: str, token: str, where: str) -> None:
    if token in text:
        raise AssertionError(
            "Token técnico não deve aparecer na UI operacional "
            f"em {where}: {token}"
        )


def main() -> None:
    index = INDEX.read_text(encoding="utf-8")
    styles = STYLES.read_text(encoding="utf-8")
    app_js = APP_JS.read_text(encoding="utf-8")

    required_ids = (
        "job-form",
        "reference-source",
        "final-reference-zoom",
        "map",
        "submit-job",
        "cancel-job",
        "search-workflow",
        "cache-mbtiles",
        "build-index",
        "run-location-search",
        "run-batch-location-search",
        "open-auto-aoi-panel",
        "check-ai-status",
        "tutorial-panel",
    )
    for element_id in required_ids:
        _assert_contains(index, f'id="{element_id}"', "app/web/static/index.html")

    required_classes = (
        "app-shell",
        "left-rail",
        "map-stage",
        "right-rail",
        "workflow-stepper",
        "step-card",
        "card",
        "btn-primary",
        "status-badge",
        "empty-state",
    )
    for class_name in required_classes:
        _assert_contains(styles, f".{class_name}", "app/web/static/styles.css")

    ui_tokens = (
        "CRS operacional",
        "EPSG:3857",
        "Zoom final fixo",
        "Busca provável por localização",
        "Preparar MBTiles",
        "Criar índice visual",
        "Testar imagem principal",
        "Buscar lote e consensos",
        "Gerar AOIs por imagem/cluster",
    )
    for token in ui_tokens:
        _assert_contains(index, token, "app/web/static/index.html")

    forbidden_ui_tokens = ("Sprint", "Patch", "smoke", "fixture", "payload", "endpoint")
    for token in forbidden_ui_tokens:
        _assert_not_contains(index, token, "app/web/static/index.html")

    # Mantém contrato JavaScript mínimo: os handlers principais continuam presentes.
    js_tokens = (
        "checkAiStatus",
        "renderAiStatus",
        "setMapInteractionsLocked",
        "runLocationSearch",
        "runBatchLocationSearch",
        "generateAutoAoiPreview",
        "addEventListener",
    )
    for token in js_tokens:
        _assert_contains(app_js, token, "app/web/static/app.js")

    print("Sprint 31 UI layout contract smoke OK")


if __name__ == "__main__":
    main()
