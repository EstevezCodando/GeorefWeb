from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    index_html = (ROOT / "app/web/static/index.html").read_text(encoding="utf-8")
    app_js = (ROOT / "app/web/static/app.js").read_text(encoding="utf-8")
    tasks_path = ROOT / "app/workers/tasks.py"
    tasks = tasks_path.read_text(encoding="utf-8")
    pipeline = (ROOT / "app/core/georeferencing/candidate_pipeline.py").read_text(
        encoding="utf-8"
    )
    docs = (ROOT / "docs/SPRINT_21.md").read_text(encoding="utf-8")

    for mode in ("fast", "balanced", "strict", "diagnostic", "bootstrap_intralote"):
        if f'value="{mode}"' not in index_html:
            raise AssertionError(f"Modo ausente na UI: {mode}")

    for token in (
        "applySprint21ModeDefaults",
        "max_bootstrap_iterations",
        "min_seed_confidence",
        "diagnostic_max_drawn_matches",
    ):
        if token not in app_js:
            raise AssertionError(f"Token ausente no app.js: {token}")

    for token in (
        'mode == "diagnostic"',
        'mode == "bootstrap_intralote"',
        "_run_batch_bootstrap_recovery",
        "_write_sprint21_diagnostic_reports",
        "batch_bootstrap_report.json",
        "visual_report.html",
    ):
        if token not in tasks:
            raise AssertionError(f"Token ausente no tasks.py: {token}")

    if "georeference_from_patch_inputs" not in pipeline:
        raise AssertionError("Função de bootstrap por PatchInput ausente")

    ast.parse(tasks)
    if "Sprint 21" not in docs or "Bootstrap intralote" not in docs:
        raise AssertionError("docs/SPRINT_21.md incompleto")
    print("Sprint 21 modes smoke OK")


if __name__ == "__main__":
    main()
