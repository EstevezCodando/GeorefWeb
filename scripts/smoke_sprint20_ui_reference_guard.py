from __future__ import annotations

from pathlib import Path

APP_JS = Path(__file__).resolve().parents[1] / "app" / "web" / "static" / "app.js"
INDEX_HTML = Path(__file__).resolve().parents[1] / "app" / "web" / "static" / "index.html"


def assert_contains(text: str, needle: str) -> None:
    if needle not in text:
        raise AssertionError(f"Trecho obrigatório não encontrado: {needle}")


def main() -> None:
    app_js = APP_JS.read_text(encoding="utf-8")
    index_html = INDEX_HTML.read_text(encoding="utf-8")

    assert_contains(app_js, "function finalReferenceKindForReview()")
    assert_contains(app_js, "function confirmWmsReferenceBeforeJob()")
    assert_contains(app_js, "window.confirm(")
    assert_contains(app_js, "if (!confirmWmsReferenceBeforeJob()) return;")
    assert_contains(app_js, "final_reference_kind_reviewed_by_ui")
    assert_contains(app_js, "final_reference_wms_confirmed_by_user")
    assert_contains(index_html, "UI operacional")
    if "Sprint" in index_html or "Patch" in index_html:
        raise AssertionError("UI operacional não deve exibir marcadores internos de sprint/patch.")

    print("Sprint 20 UI reference guard smoke: ok")


if __name__ == "__main__":
    main()
