from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
HISTORICAL_README = ROOT / "docs" / "README_HISTORICO_SPRINTS.md"
SPRINT_DOC = ROOT / "docs" / "SPRINT_29.md"


REQUIRED_README_NEEDLES = (
    "# Georref Webservice — operação local",
    "## 1. O que o Georref faz",
    "## 2. Requisitos locais",
    "## 3. Instalação rápida Windows/PowerShell",
    "## 4. Instalação opcional de IA",
    "## 5. Baixar modelos oficiais",
    "## 6. Subir Redis/API/Celery local",
    "## 7. Abrir UI",
    "## 8. Fluxos recomendados",
    "## 9. Testes antes de commit",
    "## 10. Troubleshooting",
    "## 11. Referência resumida de config JSON",
    "## 12. Documentação histórica por sprint",
    "## 13. Checklist final de operação local",
    "python scripts/precache_lightglue.py --extractor superpoint --device cpu",
    "models/efficientloftr/eloftr_outdoor.ckpt",
    "hf download zju-community/matchanything_eloftr --local-dir models\\matchanything_eloftr",
    "python scripts/check_ai_matchers.py --config .\\ai_check_all_real.json",
    "python -m ruff check .",
    "python -m mypy app",
    "node --check app/web/static/app.js",
    "No module named src.loftr",
    "No module named kornia.utils.grid",
    "MatchAnything indisponível",
)

REQUIRED_HISTORICAL_NEEDLES = (
    "# Histórico técnico consolidado até o Sprint 28",
    "# Georref SaaS",
    "Sprint 28 — UI operacional com Tutorial em página inteira",
)


def _assert_contains(text: str, needle: str, context: str) -> None:
    if needle not in text:
        raise AssertionError(f"{context}: não encontrou {needle!r}")


def main() -> None:
    if not README.exists():
        raise AssertionError("README.md ausente")
    if not HISTORICAL_README.exists():
        raise AssertionError("docs/README_HISTORICO_SPRINTS.md ausente")
    if not SPRINT_DOC.exists():
        raise AssertionError("docs/SPRINT_29.md ausente")

    readme = README.read_text(encoding="utf-8")
    historical = HISTORICAL_README.read_text(encoding="utf-8")
    sprint_doc = SPRINT_DOC.read_text(encoding="utf-8")

    for needle in REQUIRED_README_NEEDLES:
        _assert_contains(readme, needle, "README.md")
    for needle in REQUIRED_HISTORICAL_NEEDLES:
        _assert_contains(historical, needle, "docs/README_HISTORICO_SPRINTS.md")

    _assert_contains(sprint_doc, "Sprint 29", "docs/SPRINT_29.md")
    _assert_contains(
        sprint_doc,
        "scripts/smoke_sprint29_readme_operational.py",
        "docs/SPRINT_29.md",
    )

    if readme.count("Sprint 0 — Fundação") > 0:
        raise AssertionError("README.md ainda contém lista histórica longa de sprints")

    result = {
        "status": "ok",
        "readme_lines": len(readme.splitlines()),
        "historical_readme_lines": len(historical.splitlines()),
    }
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False))
        sys.exit(1)
