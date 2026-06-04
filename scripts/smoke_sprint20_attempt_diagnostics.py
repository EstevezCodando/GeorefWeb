from __future__ import annotations

import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.georeferencing.candidate_pipeline import (  # noqa: E402
    CandidateAttemptReport,
    _attach_attempt_diagnostics,
)
from app.core.search.index import PatchInput  # noqa: E402
from app.domain.geometry import Bounds  # noqa: E402
from app.domain.matching import MatchCandidate, MatchSet  # noqa: E402


def main() -> None:
    source = np.zeros((120, 160, 3), dtype=np.uint8)
    source[20:80, 30:120] = 210
    reference = np.zeros((100, 140, 3), dtype=np.uint8)
    reference[15:75, 25:115] = 180
    patch = PatchInput(
        patch_id="fixture-z15-x1-y2",
        image=reference,
        bounds=Bounds(0, 0, 140, 100, crs="EPSG:3857"),
        source_id="fixture",
        zoom=15,
    )
    match_set = MatchSet(
        matcher_name="rootsift_strong_verifier",
        candidates=tuple(
            MatchCandidate(
                image_x=float(10 + i * 8),
                image_y=float(8 + i * 4),
                reference_x=float(12 + i * 6),
                reference_y=float(10 + i * 3),
                distance=0.1 + i * 0.01,
                confidence=0.9,
                accepted=i % 2 == 0,
            )
            for i in range(12)
        ),
        raw_match_count=12,
        inlier_count=6,
        inlier_ratio=0.5,
        rmse_px=2.0,
        p95_error_px=4.0,
    )
    report = CandidateAttemptReport(
        patch_id=patch.patch_id,
        rank=1,
        score_visual=0.91,
        status="rejected",
        reason="too_few_inliers",
        raw_matches=12,
        inliers=6,
        inlier_ratio=0.5,
        rmse_px=2.0,
        p95_px=4.0,
    )

    with tempfile.TemporaryDirectory() as temp:
        output_dir = Path(temp) / "job" / "image_001"
        enriched = _attach_attempt_diagnostics(
            report,
            output_dir=output_dir,
            attempt_index=1,
            source_image=source,
            reference_image=reference,
            patch=patch,
            match_set=match_set,
            max_drawn_matches=8,
        )
        required = {
            "matches_json",
            "matches_geojson",
            "inliers_geojson",
            "rejected_inliers_geojson",
            "visual_jpg",
        }
        missing = required - set(enriched.diagnostic_artifacts)
        if missing:
            raise AssertionError(f"Artefatos diagnósticos ausentes: {sorted(missing)}")
        for relative in enriched.diagnostic_artifacts.values():
            if relative.endswith((".json", ".geojson", ".jpg", ".gpkg")):
                path = output_dir / relative
                if not path.exists():
                    raise AssertionError(f"Artefato não criado: {path}")

        zip_path = Path(temp) / "attempt_diagnostics.zip"
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for path in sorted((output_dir / "attempt_diagnostics").iterdir()):
                if path.is_file():
                    archive.write(path, arcname=f"attempt_diagnostics/{path.name}")
        with zipfile.ZipFile(zip_path) as archive:
            names = set(archive.namelist())
        if not any(name.endswith("_visual.jpg") for name in names):
            raise AssertionError("ZIP diagnóstico não contém JPG visual")

    worker_source = (ROOT / "app" / "workers" / "tasks.py").read_text(encoding="utf-8")
    if "limit: int = 3" not in worker_source:
        raise AssertionError("best_failed_attempts não está limitado a top 3")
    if "_write_attempt_diagnostics_archive" not in worker_source:
        raise AssertionError("worker não contém empacotamento de diagnósticos")

    print("Sprint 20 attempt diagnostics smoke OK")


if __name__ == "__main__":
    main()
