from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.georeferencing import (  # noqa: E402
    CandidateGeoreferenceConfig,
    CandidateGeoreferenceFailure,
    georeference_from_patch_inputs,
)
from app.core.search.index import PatchInput  # noqa: E402
from app.domain.geometry import Bounds  # noqa: E402


def _patch(index: int) -> PatchInput:
    image = np.zeros((96, 96, 3), dtype=np.uint8)
    image[index : index + 12, index : index + 12] = 255
    return PatchInput(
        patch_id=f"mock-z13-x{index}-y{index}",
        image=image,
        bounds=Bounds(index, index, index + 1, index + 1, "EPSG:3857"),
        source_id="budget-smoke",
        zoom=13,
    )


def _assert_cancel_contracts() -> None:
    tasks = (ROOT / "app/workers/tasks.py").read_text(encoding="utf-8")
    app_js = (ROOT / "app/web/static/app.js").read_text(encoding="utf-8")
    required = [
        "progress_callback=_job_progress_callback",
        "total_images=1",
        "_safe_repository_save(repository, updated)",
        "raise _JobCanceled",
    ]
    for token in required:
        if token not in tasks:
            raise AssertionError(f"Contrato de cancelamento ausente em tasks.py: {token}")
    for token in ["Cancelando...", "startJobPolling(job.job_id)"]:
        if token not in app_js:
            raise AssertionError(f"Contrato de cancelamento ausente em app.js: {token}")


def main() -> None:
    _assert_cancel_contracts()
    source = np.zeros((96, 96, 3), dtype=np.uint8)
    patches = tuple(_patch(index) for index in range(1, 5))
    config = CandidateGeoreferenceConfig(
        max_candidates=4,
        mosaic_retry_radii=(0, 1, 2),
        preprocess_modes=("gray", "gray_clahe_edges"),
        max_attempts_per_image=1,
        max_classical_attempts_per_image=1,
        adaptive_attempt_budget=True,
        diagnostic_artifacts=False,
    )
    with tempfile.TemporaryDirectory(prefix="georref_patch29_1_budget_") as tmp:
        result = georeference_from_patch_inputs(
            source_image=source,
            patches=patches,
            output_dir=Path(tmp),
            config=config,
        )
    if not isinstance(result, CandidateGeoreferenceFailure):
        raise AssertionError("Budget smoke esperava falha controlada por orçamento")
    if result.reason != "attempt_budget_exhausted":
        raise AssertionError(f"reason inesperado: {result.reason}")
    if len(result.attempts) != 1:
        raise AssertionError(f"esperada 1 tentativa real, obtido {len(result.attempts)}")
    print(json.dumps({"status": "ok", "reason": result.reason, "attempts": 1}))


if __name__ == "__main__":
    main()
