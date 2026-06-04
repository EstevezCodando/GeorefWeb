from pathlib import Path
from uuid import UUID

from app.core.config import Settings


def create_job_workdir(settings: Settings, job_id: UUID) -> Path:
    """Cria o diretório isolado de trabalho de um job."""
    job_dir = settings.workdir / str(job_id)
    job_dir.mkdir(parents=True, exist_ok=True)
    return job_dir
