from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.api.jobs import get_job_service
from app.application.jobs import JobService
from app.domain.jobs import JobStatus
from app.infra.artifact_storage import LocalArtifactStorage
from app.infra.job_repository import JsonJobRepository
from app.main import create_app
from fastapi.testclient import TestClient


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="georref_sprint18_2_") as raw_tmp:
        tmp = Path(raw_tmp)
        repository = JsonJobRepository(tmp / "jobs")
        storage = LocalArtifactStorage(tmp / "artifacts")
        service = JobService(repository, storage, None)
        app = create_app()
        app.dependency_overrides[get_job_service] = lambda: service
        client = TestClient(app)

        original = service.create_georeferencing_job(
            {
                "images": ["upload://single-failed"],
                "reference": {"source_id": "google_satellite_xyz", "type": "xyz"},
            }
        )
        failed_original = original.with_status(
            JobStatus.FAILED,
            result_payload={"artifact_origin": "no_synthetic_georeferencing_output"},
        )
        repository.save(failed_original)

        recovery = client.post(
            f"/api/v1/jobs/{original.job_id}/recover-failures",
            json={"config": {}},
        )
        recovery.raise_for_status()
        recovery_job_id = recovery.json()["job_id"]
        artifacts = client.get(f"/api/v1/jobs/{recovery_job_id}/artifacts")
        artifacts.raise_for_status()
        artifact_items = artifacts.json()["artifacts"]

        ui = client.get("/ui/")
        ui.raise_for_status()
        html = ui.text
        js = (Path("app/web/static/app.js")).read_text(encoding="utf-8")

        checks = {
            "status": "ok",
            "recovery_failed_without_seed": recovery.json()["status"] == "failed",
            "recovery_artifacts_non_empty": all(item["size_bytes"] > 0 for item in artifact_items),
            "progress_card_present": "tile-cache-progress-detail" in html,
            "async_mbtiles_enabled": "run_async: true" in js,
            "recovery_ui_guard": "recoveryAvailableForJob" in js,
            "aoi_report_present": "aoi_report" in Path("app/workers/tasks.py").read_text(
                encoding="utf-8"
            ),
        }
        if not all(value for key, value in checks.items() if key != "status"):
            checks["status"] = "error"
        print(json.dumps(checks, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
