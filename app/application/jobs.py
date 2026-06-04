from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from typing import Any, Protocol

from app.core.config import RecoveryDefaults
from app.domain.jobs import JobEvent, JobKind, JobRecord, JobStatus
from app.infra.artifact_storage import LocalArtifactStorage
from app.infra.job_repository import JobRepository


class JobEnqueuer(Protocol):
    """Contrato mínimo para enfileirar processamento fora do processo HTTP."""

    def enqueue_georeferencing_job(self, job_id: str) -> None: ...


@dataclass(frozen=True, slots=True)
class JobService:
    """Casos de uso de criação, consulta e cancelamento de jobs."""

    repository: JobRepository
    artifact_storage: LocalArtifactStorage
    enqueuer: JobEnqueuer | None = None
    recovery_defaults: RecoveryDefaults = field(default_factory=RecoveryDefaults)

    def create_georeferencing_job(
        self,
        request_payload: dict[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> JobRecord:
        self.repository.ensure_schema()
        if idempotency_key:
            existing = self.repository.find_by_idempotency_key(idempotency_key)
            if existing is not None:
                return existing

        job = JobRecord(
            job_id=str(uuid.uuid4()),
            kind=JobKind.GEOREFERENCE,
            status=JobStatus.QUEUED,
            request_payload=request_payload,
            idempotency_key=idempotency_key,
            logs=(
                JobEvent(
                    phase="create_job",
                    status="queued",
                    message="Job de georreferenciamento criado.",
                ),
            ),
        )
        created = self.repository.create(job)
        if self.enqueuer is not None:
            self.enqueuer.enqueue_georeferencing_job(created.job_id)
        return created


    def create_batch_recovery_job(
        self,
        original_job_id: str,
        *,
        config: dict[str, Any] | None = None,
    ) -> JobRecord:
        """Cria job real para recuperar falhas usando sucessos do lote.

        O job derivado reprocessa apenas as imagens falhadas, preserva a
        referência original, prioriza patches aprovados no lote inicial e
        remove AOI automática por padrão para evitar recortes estreitos que
        pioraram alguns lotes. Não cria COG/artefato sintético de 0 KB.
        """
        self.repository.ensure_schema()
        original = self.repository.get(original_job_id)
        recovery_job_id = str(uuid.uuid4())
        image_count = _request_image_count(original.request_payload)
        eligibility = _recovery_eligibility(original)
        unavailable = not eligibility["available"]
        reason = eligibility["reason"]
        eligible_seed_count = eligibility["eligible_seed_count"]
        failed_image_count = eligibility["failed_image_count"]

        if unavailable:
            return self._create_unavailable_recovery_job(
                original=original,
                recovery_job_id=recovery_job_id,
                config=config or {},
                reason=reason,
                image_count=image_count,
                eligible_seed_count=eligible_seed_count,
                failed_image_count=failed_image_count,
            )

        failed_images = _failed_image_asset_uris(original)
        seed_patch_ids = _seed_patch_ids(original)
        if not failed_images or not seed_patch_ids:
            fallback_reason = (
                "no_failed_images_to_recover" if not failed_images else "no_seed_patch_ids"
            )
            return self._create_unavailable_recovery_job(
                original=original,
                recovery_job_id=recovery_job_id,
                config=config or {},
                reason=fallback_reason,
                image_count=image_count,
                eligible_seed_count=eligible_seed_count,
                failed_image_count=failed_image_count,
            )

        user_config = dict(config or {})
        original_payload = json.loads(json.dumps(original.request_payload, default=str))
        original_config = dict(original_payload.get("config") or {})
        recovery_config = {**original_config, **user_config}
        rd = self.recovery_defaults
        recovery_config.setdefault("mode", rd.mode)
        recovery_config.setdefault("max_candidates", max(rd.min_candidates, len(seed_patch_ids)))
        recovery_config.setdefault("mosaic_retry_radii", list(rd.mosaic_retry_radii))
        recovery_config.setdefault("preprocess_modes", list(rd.preprocess_modes))
        recovery_config.setdefault("max_attempts_per_image", rd.max_attempts_per_image)
        recovery_config.setdefault(
            "max_classical_attempts_per_image", rd.max_classical_attempts_per_image
        )
        recovery_config.setdefault("diagnostic_artifacts", rd.diagnostic_artifacts)
        recovery_config.setdefault("recovery_parent_job_id", original_job_id)
        recovery_config.setdefault("preferred_patch_ids", seed_patch_ids)
        recovery_config.setdefault("recovery_seed_patch_ids", seed_patch_ids)
        recovery_config.setdefault(
            "recovery_failed_original_indices",
            _failed_image_indices(original),
        )
        recovery_config.setdefault("recovery_strategy", rd.recovery_strategy)
        if not bool(user_config.get("preserve_auto_aoi", False)):
            recovery_config.pop("auto_aoi", None)

        request_payload = dict(original_payload)
        request_payload["images"] = failed_images
        request_payload["config"] = recovery_config
        request_payload["recovery_parent_job_id"] = original_job_id
        request_payload["recovery_parent_checksum"] = _stable_checksum(
            original.result_payload or original.to_json()
        )

        plan = {
            "original_job_id": original_job_id,
            "recovery_job_id": recovery_job_id,
            "status": "queued",
            "recovery_is_real_georeferencing_job": True,
            "initial_report_immutable": True,
            "source_image_count": image_count,
            "failed_image_count": len(failed_images),
            "eligible_seed_count": eligible_seed_count,
            "seed_patch_ids": seed_patch_ids,
            "strategy": "reprocess_failed_images_with_success_patch_priors",
            "auto_aoi_preserved": bool(user_config.get("preserve_auto_aoi", False)),
        }
        graph = {
            "nodes": [original_job_id, recovery_job_id],
            "edges": [
                {
                    "source": original_job_id,
                    "target": recovery_job_id,
                    "kind": "real_batch_recovery_queued",
                    "seed_patch_ids": seed_patch_ids,
                }
            ],
        }
        job = JobRecord(
            job_id=recovery_job_id,
            kind=JobKind.BATCH_RECOVERY,
            status=JobStatus.QUEUED,
            request_payload=request_payload,
            result_payload={"recovery_report": plan, "recovery_graph": graph},
            logs=(
                JobEvent(
                    phase="create_batch_recovery_job",
                    status="queued",
                    message="Job real de recuperação criado e enfileirado.",
                    metadata={
                        "original_job_id": original_job_id,
                        "eligible_seed_count": eligible_seed_count,
                        "failed_image_count": len(failed_images),
                        "seed_patch_ids": seed_patch_ids,
                    },
                ),
            ),
        )
        created = self.repository.create(job)
        artifacts = (
            self.artifact_storage.write_json(created.job_id, "recovery_plan.json", plan),
            self.artifact_storage.write_json(created.job_id, "recovery_graph.json", graph),
        )
        updated = created
        for artifact in artifacts:
            updated = updated.with_artifact(artifact)
        updated = self.repository.save(updated)
        if self.enqueuer is not None:
            self.enqueuer.enqueue_georeferencing_job(updated.job_id)
        return updated

    def _create_unavailable_recovery_job(
        self,
        *,
        original: JobRecord,
        recovery_job_id: str,
        config: dict[str, Any],
        reason: str | None,
        image_count: int,
        eligible_seed_count: int,
        failed_image_count: int,
    ) -> JobRecord:
        original_job_id = original.job_id
        report = {
            "original_job_id": original_job_id,
            "recovery_job_id": recovery_job_id,
            "original_report_checksum": _stable_checksum(
                original.result_payload or original.to_json()
            ),
            "initial_report_immutable": True,
            "georeference_origin": "georeferenced_batch_propagation",
            "status": "failed",
            "reason": reason,
            "eligible_seed_count": eligible_seed_count,
            "failed_image_count": failed_image_count,
            "attempts": [],
            "summary": {
                "message": _recovery_unavailable_message(reason),
                "source_job_status": original.status.value,
                "source_image_count": image_count,
                "eligible_seed_count": eligible_seed_count,
                "failed_image_count": failed_image_count,
            },
        }
        graph = {"nodes": [original_job_id, recovery_job_id], "edges": []}
        job = JobRecord(
            job_id=recovery_job_id,
            kind=JobKind.BATCH_RECOVERY,
            status=JobStatus.FAILED,
            request_payload={"original_job_id": original_job_id, "config": config},
            result_payload={"recovery_report": report, "recovery_graph": graph},
            error_message=_recovery_unavailable_message(reason),
            logs=(
                JobEvent(
                    phase="create_batch_recovery_job",
                    status=JobStatus.FAILED.value,
                    message=_recovery_unavailable_message(reason),
                    metadata={
                        "original_job_id": original_job_id,
                        "reason": reason,
                        "eligible_seed_count": eligible_seed_count,
                        "failed_image_count": failed_image_count,
                    },
                ),
            ),
        )
        created = self.repository.create(job)
        artifacts = (
            self.artifact_storage.write_json(created.job_id, "recovery_report.json", report),
            self.artifact_storage.write_json(created.job_id, "recovery_graph.json", graph),
            self.artifact_storage.write_text(
                created.job_id,
                "recovery_report.md",
                _recovery_markdown_report(report),
                "text/markdown",
            ),
        )
        updated = created
        for artifact in artifacts:
            updated = updated.with_artifact(artifact)
        return self.repository.save(updated)

    def get_recovery_report(self, job_id: str) -> dict[str, Any]:
        job = self.repository.get(job_id)
        payload = job.result_payload or {}
        report = payload.get("recovery_report")
        return dict(report) if isinstance(report, dict) else {}

    def get_recovery_graph(self, job_id: str) -> dict[str, Any]:
        job = self.repository.get(job_id)
        payload = job.result_payload or {}
        graph = payload.get("recovery_graph")
        return dict(graph) if isinstance(graph, dict) else {}

    def get_job(self, job_id: str) -> JobRecord:
        return self.repository.get(job_id)

    def request_cancel(self, job_id: str) -> JobRecord:
        job = self.repository.get(job_id)
        terminal_statuses = {
            JobStatus.SUCCEEDED,
            JobStatus.FAILED,
            JobStatus.CANCELED,
            JobStatus.ERROR,
        }
        if job.status in terminal_statuses:
            return job
        updated = job.with_status(
            JobStatus.CANCEL_REQUESTED,
            event=JobEvent(
                phase="cancel_request",
                status="cancel_requested",
                message="Cancelamento solicitado pelo usuário.",
            ),
        )
        return self.repository.save(updated)

    def list_artifacts(self, job_id: str) -> tuple[dict[str, Any], ...]:
        job = self.repository.get(job_id)
        return tuple(artifact.to_json() for artifact in job.artifacts)

    def list_logs(self, job_id: str) -> tuple[dict[str, Any], ...]:
        job = self.repository.get(job_id)
        return tuple(event.to_json() for event in job.logs)


__all__ = ["JobEnqueuer", "JobService"]



def _per_image_results(job: JobRecord) -> list[dict[str, Any]]:
    payload = job.result_payload or {}
    per_image = payload.get("per_image_results")
    if not isinstance(per_image, list):
        return []
    return [item for item in per_image if isinstance(item, dict)]


def _failed_image_indices(job: JobRecord) -> list[int]:
    indices: list[int] = []
    for item in _per_image_results(job):
        if item.get("status") != "failed":
            continue
        value = item.get("image_index")
        if isinstance(value, int) and value > 0:
            indices.append(value)
    return indices


def _failed_image_asset_uris(job: JobRecord) -> list[str]:
    images = job.request_payload.get("images")
    source_images = [str(item) for item in images] if isinstance(images, list | tuple) else []
    result: list[str] = []
    for index in _failed_image_indices(job):
        if 1 <= index <= len(source_images):
            result.append(source_images[index - 1])
    return result


def _seed_patch_ids(job: JobRecord) -> list[str]:
    patch_ids: list[str] = []
    for item in _per_image_results(job):
        if item.get("status") != "succeeded":
            continue
        accepted = item.get("accepted_footprint")
        values = [item.get("candidate_patch_id")]
        if isinstance(accepted, dict):
            values.append(accepted.get("patch_id"))
        for value in values:
            patch_id = str(value or "").strip()
            if patch_id and patch_id not in patch_ids:
                patch_ids.append(patch_id)
    return patch_ids

def _stable_checksum(payload: dict[str, Any]) -> str:
    import hashlib

    data = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _request_image_count(payload: dict[str, Any]) -> int:
    images = payload.get("images")
    if isinstance(images, (list, tuple)):
        return len(images)
    return 0


def _recovery_eligibility(job: JobRecord) -> dict[str, Any]:
    image_count = _request_image_count(job.request_payload)
    result = job.result_payload or {}
    per_image = result.get("per_image_results")

    if isinstance(per_image, list):
        eligible_seed_count = sum(
            1
            for item in per_image
            if isinstance(item, dict) and item.get("status") == "succeeded"
        )
        failed_image_count = sum(
            1
            for item in per_image
            if isinstance(item, dict) and item.get("status") == "failed"
        )
    else:
        parsed_seed_count = _as_non_negative_int(result.get("success_count"))
        parsed_failed_count = _as_non_negative_int(result.get("failure_count"))

        eligible_seed_count = (
            parsed_seed_count
            if parsed_seed_count is not None
            else 1
            if job.status == JobStatus.SUCCEEDED
            else 0
        )
        failed_image_count = (
            parsed_failed_count
            if parsed_failed_count is not None
            else 1
            if job.status == JobStatus.FAILED and image_count <= 1
            else 0
        )

    if eligible_seed_count <= 0:
        return {
            "available": False,
            "reason": "no_eligible_seed_images",
            "eligible_seed_count": eligible_seed_count,
            "failed_image_count": failed_image_count,
        }
    if image_count <= 1:
        return {
            "available": False,
            "reason": "not_a_batch_job",
            "eligible_seed_count": eligible_seed_count,
            "failed_image_count": failed_image_count,
        }
    if failed_image_count <= 0:
        return {
            "available": False,
            "reason": "no_failed_images_to_recover",
            "eligible_seed_count": eligible_seed_count,
            "failed_image_count": failed_image_count,
        }
    return {
        "available": True,
        "reason": None,
        "eligible_seed_count": eligible_seed_count,
        "failed_image_count": failed_image_count,
    }


def _as_non_negative_int(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return max(0, value)
    if isinstance(value, float):
        return max(0, int(value))
    if isinstance(value, str):
        try:
            return max(0, int(value))
        except ValueError:
            return None
    return None


def _recovery_unavailable_message(reason: object) -> str:
    if reason == "not_a_batch_job":
        return (
            "Recuperação por propagação exige um lote com ao menos duas imagens "
            "e pelo menos uma imagem bem-sucedida como semente."
        )
    if reason == "no_failed_images_to_recover":
        return "Recuperação por propagação indisponível: não há imagens falhas no lote."
    if reason == "no_eligible_seed_images":
        return (
            "Recuperação por propagação indisponível: o lote não possui imagens "
            "bem-sucedidas para servirem como sementes."
        )
    return "Recuperação por propagação indisponível para este lote."


def _recovery_markdown_report(report: dict[str, Any]) -> str:
    status = report.get("status") or "unknown"
    reason = report.get("reason") or "not_applicable"
    summary = report.get("summary")
    message = ""
    if isinstance(summary, dict):
        message = str(summary.get("message") or "")
    return (
        "# Relatório de recuperação por propagação do lote\n\n"
        f"Status: `{status}`\n\n"
        f"Motivo: `{reason}`\n\n"
        f"Job original: `{report.get('original_job_id')}`\n\n"
        f"Job de recuperação: `{report.get('recovery_job_id')}`\n\n"
        f"Mensagem: {message}\n\n"
        "O relatório inicial foi preservado.\n"
    )
