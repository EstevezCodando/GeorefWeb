from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
INDEX = ROOT / "app" / "web" / "static" / "index.html"
APP_JS = ROOT / "app" / "web" / "static" / "app.js"


def _assert_contains(text: str, needle: str, context: str) -> None:
    if needle not in text:
        raise AssertionError(f"{context}: não encontrou {needle!r}")


def _check_static_ui() -> None:
    index = INDEX.read_text(encoding="utf-8")
    app_js = APP_JS.read_text(encoding="utf-8")

    for needle in (
        'class="tutorial-overlay hidden"',
        'id="tutorial-conceitos"',
        'id="tutorial-sem-ia"',
        'id="tutorial-busca-consenso"',
        'id="tutorial-ia-diagnostica"',
        'id="tutorial-ia-produtiva"',
        'id="tutorial-artefatos"',
        'id="tutorial-configs"',
        'id="tutorial-problemas"',
        'id="check-ai-status"',
        'id="ai-status-panel"',
        'id="ai-matcher-matchanything"',
        'MatchAnything experimental',
    ):
        _assert_contains(index, needle, "index.html")

    for needle in (
        "async function checkAiStatus()",
        "fetch('/api/v1/ai-matching/status'",
        "function renderAiStatus(payload)",
        "document.body.classList.toggle('tutorial-open', show)",
    ):
        _assert_contains(app_js, needle, "app.js")


def _check_api_when_available() -> dict[str, Any]:
    try:
        from app.main import create_app
        from fastapi.testclient import TestClient
    except Exception as exc:  # pragma: no cover - depende do ambiente local/CI
        return {"api_checked": False, "reason": repr(exc)}

    client = TestClient(create_app())
    response = client.post(
        "/api/v1/ai-matching/status",
        json={
            "config": {
                "ai_enabled": True,
                "ai_policy": "diagnostic_only",
                "ai_matchers": ["lightglue", "efficientloftr", "matchanything"],
                "ai_device": "cpu",
                "lightglue_allow_download": False,
            }
        },
    )
    if response.status_code != 200:
        raise AssertionError(f"API status={response.status_code}: {response.text}")
    payload = response.json()
    names = {item.get("name") for item in payload.get("matchers", [])}
    required = {"lightglue", "efficientloftr", "matchanything"}
    if not required.issubset(names):
        raise AssertionError(f"matchers ausentes: esperados {required}, recebido {names}")
    return {"api_checked": True, "matchers": sorted(names)}


def main() -> None:
    _check_static_ui()
    api_result = _check_api_when_available()
    print(json.dumps({"status": "ok", **api_result}, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
