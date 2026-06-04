from __future__ import annotations

import json
import os
import time
import uuid
from contextlib import closing
from pathlib import Path
from typing import Protocol

import psycopg
from psycopg.rows import dict_row

from app.domain.jobs import JobRecord


class JobNotFoundError(KeyError):
    """Job não encontrado no repositório."""


class DuplicateJobError(ValueError):
    """Job com o mesmo idempotency_key já existe."""


class JobRepository(Protocol):
    """Contrato de persistência de jobs."""

    def ensure_schema(self) -> None: ...

    def create(self, job: JobRecord) -> JobRecord: ...

    def get(self, job_id: str) -> JobRecord: ...

    def save(self, job: JobRecord) -> JobRecord: ...

    def find_by_idempotency_key(self, key: str) -> JobRecord | None: ...

    def list_jobs(self) -> tuple[JobRecord, ...]: ...


class JsonJobRepository:
    """Persistência simples em JSON para dev, testes e smoke local."""

    def __init__(self, directory: str | Path) -> None:
        self.directory = Path(directory)

    def ensure_schema(self) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)

    def create(self, job: JobRecord) -> JobRecord:
        self.ensure_schema()
        self._write(job)
        return job

    def get(self, job_id: str) -> JobRecord:
        path = self._path(job_id)
        if not path.exists():
            raise JobNotFoundError(job_id)
        payload = json.loads(path.read_text(encoding="utf-8"))
        return JobRecord.from_json(dict(payload))

    def save(self, job: JobRecord) -> JobRecord:
        self.ensure_schema()
        self._write(job)
        return job

    def find_by_idempotency_key(self, key: str) -> JobRecord | None:
        self.ensure_schema()
        for path in self.directory.glob("*.json"):
            payload = json.loads(path.read_text(encoding="utf-8"))
            if payload.get("idempotency_key") == key:
                return JobRecord.from_json(dict(payload))
        return None

    def list_jobs(self) -> tuple[JobRecord, ...]:
        self.ensure_schema()
        return tuple(
            JobRecord.from_json(dict(json.loads(path.read_text(encoding="utf-8"))))
            for path in sorted(self.directory.glob("*.json"))
        )

    def _path(self, job_id: str) -> Path:
        return self.directory / f"{job_id}.json"

    def _write(self, job: JobRecord) -> None:
        path = self._path(job.job_id)
        payload = json.dumps(job.to_json(), ensure_ascii=False, indent=2, sort_keys=True)
        last_error: OSError | None = None
        for attempt in range(10):
            temp_path = path.with_name(
                f"{path.stem}.{os.getpid()}.{uuid.uuid4().hex}.tmp"
            )
            try:
                temp_path.write_text(payload, encoding="utf-8")
                temp_path.replace(path)
                return
            except OSError as exc:
                last_error = exc
                temp_path.unlink(missing_ok=True)
                time.sleep(min(0.75, 0.05 * (2 ** attempt)))
        if last_error is not None:
            raise last_error


class PostgresJobRepository:
    """Persistência de jobs em PostgreSQL/PostGIS via tabela JSONB."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url

    def _connect(self, **kwargs: object) -> psycopg.Connection:  # type: ignore[type-arg]
        try:
            return psycopg.connect(self.database_url, **kwargs)  # type: ignore[arg-type]
        except psycopg.OperationalError as exc:
            raise RuntimeError(
                f"Falha ao conectar ao banco de dados: {exc}"
            ) from exc

    def ensure_schema(self) -> None:
        with closing(self._connect()) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS jobs (
                        job_id TEXT PRIMARY KEY,
                        kind TEXT NOT NULL,
                        status TEXT NOT NULL,
                        idempotency_key TEXT UNIQUE,
                        payload JSONB NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL,
                        updated_at TIMESTAMPTZ NOT NULL
                    )
                    """
                )
                cursor.execute(
                    "CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)"
                )
                cursor.execute(
                    "CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at)"
                )
            connection.commit()

    def create(self, job: JobRecord) -> JobRecord:
        self.ensure_schema()
        try:
            with closing(self._connect()) as connection:
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO jobs (
                            job_id, kind, status, idempotency_key, payload, created_at, updated_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            job.job_id,
                            job.kind.value,
                            job.status.value,
                            job.idempotency_key,
                            json.dumps(job.to_json()),
                            job.created_at,
                            job.updated_at,
                        ),
                    )
                connection.commit()
        except psycopg.errors.UniqueViolation as exc:
            raise DuplicateJobError(
                f"Job com idempotency_key já existe: {job.idempotency_key!r}"
            ) from exc
        except psycopg.DatabaseError as exc:
            raise RuntimeError(f"Erro ao persistir job {job.job_id!r}: {exc}") from exc
        return job

    def get(self, job_id: str) -> JobRecord:
        try:
            with closing(self._connect(row_factory=dict_row)) as connection:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT payload FROM jobs WHERE job_id = %s", (job_id,))
                    row = cursor.fetchone()
        except psycopg.DatabaseError as exc:
            raise RuntimeError(f"Erro ao buscar job {job_id!r}: {exc}") from exc
        if row is None:
            raise JobNotFoundError(job_id)
        payload = row["payload"]
        if isinstance(payload, str):
            payload = json.loads(payload)
        return JobRecord.from_json(dict(payload))

    def save(self, job: JobRecord) -> JobRecord:
        try:
            with closing(self._connect()) as connection:
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        UPDATE jobs
                        SET status = %s, payload = %s, updated_at = %s
                        WHERE job_id = %s
                        """,
                        (job.status.value, json.dumps(job.to_json()), job.updated_at, job.job_id),
                    )
                connection.commit()
        except psycopg.DatabaseError as exc:
            raise RuntimeError(f"Erro ao salvar job {job.job_id!r}: {exc}") from exc
        return job

    def find_by_idempotency_key(self, key: str) -> JobRecord | None:
        try:
            with closing(self._connect(row_factory=dict_row)) as connection:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT payload FROM jobs WHERE idempotency_key = %s", (key,)
                    )
                    row = cursor.fetchone()
        except psycopg.DatabaseError as exc:
            raise RuntimeError(f"Erro ao buscar por idempotency_key {key!r}: {exc}") from exc
        if row is None:
            return None
        payload = row["payload"]
        if isinstance(payload, str):
            payload = json.loads(payload)
        return JobRecord.from_json(dict(payload))

    def list_jobs(self) -> tuple[JobRecord, ...]:
        try:
            with closing(self._connect(row_factory=dict_row)) as connection:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT payload FROM jobs ORDER BY created_at")
                    rows = cursor.fetchall()
        except psycopg.DatabaseError as exc:
            raise RuntimeError(f"Erro ao listar jobs: {exc}") from exc
        jobs: list[JobRecord] = []
        for row in rows:
            payload = row["payload"]
            if isinstance(payload, str):
                payload = json.loads(payload)
            jobs.append(JobRecord.from_json(dict(payload)))
        return tuple(jobs)


def create_job_repository(
    *,
    backend: str,
    directory: Path,
    database_url: str,
) -> JobRepository:
    normalized = backend.lower()
    if normalized == "json":
        return JsonJobRepository(directory)
    if normalized == "postgres":
        return PostgresJobRepository(database_url)
    msg = f"Backend de jobs não suportado: {backend!r}."
    raise ValueError(msg)


__all__ = [
    "DuplicateJobError",
    "JobNotFoundError",
    "JobRepository",
    "JsonJobRepository",
    "PostgresJobRepository",
    "create_job_repository",
]
