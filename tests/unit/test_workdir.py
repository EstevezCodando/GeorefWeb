from pathlib import Path
from uuid import uuid4

from app.core.config import Settings
from app.infra.workdir import create_job_workdir


def test_create_job_workdir(tmp_path: Path) -> None:
    settings = Settings(workdir=tmp_path / "workdir")
    job_id = uuid4()

    job_dir = create_job_workdir(settings, job_id)

    assert job_dir == tmp_path / "workdir" / str(job_id)
    assert job_dir.exists()
