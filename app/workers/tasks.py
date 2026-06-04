from __future__ import annotations

import re
import shutil
import zipfile
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter, sleep
from typing import Any, cast

import cv2
import numpy as np
from numpy.typing import NDArray

from app.core._payload_utils import as_float as _as_float
from app.core._payload_utils import as_int as _as_int
from app.core._payload_utils import tile_kind as _tile_kind
from app.core.ai_matching.config import AIMatchingConfig, parse_ai_matching_config
from app.core.ai_matching.registry import build_default_ai_registry
from app.core.artifacts.geojson import write_matches_geojson
from app.core.artifacts.gpkg import write_matches_gpkg
from app.core.artifacts.manifest import ManifestArtifact, write_artifact_manifest
from app.core.artifacts.stac import write_stac_item
from app.core.auto_aoi.exports import (
    auto_aoi_attempt_feature_count,
    auto_aoi_final_geojson_feature_count,
    build_auto_aoi_final_geojson,
    build_auto_aoi_final_report,
    write_auto_aoi_attempts_gpkg,
    write_auto_aoi_final_gpkg,
)
from app.core.auto_aoi.geometry import buffer_bounds, reproject_bounds
from app.core.config import get_settings
from app.core.cv.preprocessing import PreprocessMode, normalize_preprocess_modes
from app.core.georeferencing import (
    CandidateGeoreferenceConfig,
    CandidateGeoreferenceFailure,
    CandidateGeoreferenceResult,
    CandidateGeoreferenceSuccess,
    RealReferenceJobInput,
    georeference_from_patch_inputs,
    georeference_from_reference_tiles,
)
from app.core.raster.cog import export_cog, validate_cog
from app.core.runtime import request_allows_synthetic_demo
from app.core.search.index import PatchInput
from app.domain.geometry import Bounds, bounds_to_epsg3857
from app.domain.jobs import ArtifactRecord, JobEvent, JobRecord, JobStatus
from app.domain.matching import MatchCandidate, MatchSet
from app.infra.artifact_storage import LocalArtifactStorage
from app.infra.job_repository import JobNotFoundError, JobRepository, create_job_repository
from app.workers.celery_app import celery_app


def process_georeferencing_job_with_repositories(
    job_id: str,
    repository: JobRepository,
    storage: LocalArtifactStorage,
) -> dict[str, Any]:
    try:
        job = repository.get(job_id)
    except JobNotFoundError:
        return {"job_id": job_id, "status": JobStatus.ERROR.value, "error": "job_not_found"}

    if job.status == JobStatus.CANCEL_REQUESTED:
        canceled = job.with_status(
            JobStatus.CANCELED,
            event=JobEvent(
                phase="worker_start",
                status="canceled",
                message="Job cancelado antes do início do processamento.",
            ),
        )
        repository.save(canceled)
        return {"job_id": job_id, "status": canceled.status.value}

    running = job.with_status(
        JobStatus.RUNNING,
        event=JobEvent(
            phase="worker_start",
            status="running",
            message="Worker iniciou processamento fora do processo HTTP.",
        ),
    )
    repository.save(running)

    current = repository.get(job_id)
    if current.status == JobStatus.CANCEL_REQUESTED:
        canceled = current.with_status(
            JobStatus.CANCELED,
            event=JobEvent(
                phase="before_processing",
                status="canceled",
                message="Job cancelado antes da etapa de processamento.",
            ),
        )
        repository.save(canceled)
        return {"job_id": job_id, "status": canceled.status.value}

    if _requires_real_georeferencing(current.request_payload):
        attempted = _process_real_reference_job(current, storage, repository)
        repository.save(attempted)
        return {
            "job_id": job_id,
            "status": attempted.status.value,
            "reason": attempted.error_message,
        }

    if not request_allows_synthetic_demo(current.request_payload):
        blocked = _fail_without_production_pipeline(
            current,
            storage,
            reason=(
                "Fluxo sintético/demo bloqueado. Configure uma fonte real/MBTiles ou habilite "
                "allow_synthetic_demo somente para testes."
            ),
        )
        repository.save(blocked)
        return {
            "job_id": job_id,
            "status": blocked.status.value,
            "reason": blocked.error_message,
        }

    generated = _generate_sprint6_artifacts(job_id, storage)
    result_payload: dict[str, Any] = {
        "message": "Job processado em modo demo sintético com exportações GIS do Sprint 6.",
        "artifact_origin": "synthetic_demo_sprint6",
        "demo_mode": True,
        "images_received": len(tuple(current.request_payload.get("images", ()))),
        "reference_configured": bool(current.request_payload.get("reference")),
        "cog_validation": generated.cog_validation,
        "artifact_count": len(generated.artifact_records),
    }

    job_report = storage.write_json(
        job_id,
        "job_report.json",
        {
            "job_id": job_id,
            "status": JobStatus.SUCCEEDED.value,
            "result": result_payload,
        },
    )
    all_records = (*generated.artifact_records, job_report)
    with_artifacts = current
    for artifact in all_records:
        with_artifacts = with_artifacts.with_artifact(
            artifact,
            event=JobEvent(
                phase="artifact",
                status="succeeded",
                message="Artefato gravado.",
                metadata={"artifact": artifact.name},
            ),
        )
    succeeded = with_artifacts.with_status(
        JobStatus.SUCCEEDED,
        result_payload=result_payload,
        event=JobEvent(
            phase="worker_finish",
            status="succeeded",
            message="Worker concluiu o job e exportou COG, GeoJSON, GPKG, manifesto e STAC-like.",
        ),
    )
    repository.save(succeeded)
    return {"job_id": job_id, "status": succeeded.status.value}


class _GeneratedArtifacts:
    def __init__(
        self,
        *,
        artifact_records: tuple[ArtifactRecord, ...],
        cog_validation: dict[str, Any],
    ) -> None:
        self.artifact_records = artifact_records
        self.cog_validation = cog_validation


def _process_real_reference_job(
    job: JobRecord,
    storage: LocalArtifactStorage,
    repository: JobRepository | None = None,
) -> JobRecord:
    try:
        images = _image_asset_uris(job.request_payload)
    except ValueError as exc:
        return _fail_real_reference_without_synthetic_output(job, storage, reason=str(exc))

    if len(images) <= 1:
        process_started_at = _utcnow_iso()
        process_started_clock = perf_counter()
        current_job = job

        def _get_current_job() -> JobRecord:
            return current_job

        def _set_current_job(value: JobRecord) -> None:
            nonlocal current_job
            current_job = value

        try:
            if _job_cancel_requested(job.job_id, repository):
                return _cancel_real_reference_job(job, storage, current_job)
            if _is_synthetic_sprint16b_job(job.request_payload):
                return _succeed_synthetic_sprint16b_candidate_job(job, storage)

            source_image = _load_source_image_for_asset(images[0], job.request_payload)
            reference = _real_reference_input_from_payload(job.request_payload)
            auto_aoi_state = _auto_aoi_runtime_state_for_image(
                job.request_payload,
                reference,
                asset_uri=images[0],
                image_index=1,
            )
            effective_reference = auto_aoi_state.reference
            config = _candidate_config_from_payload(job.request_payload, effective_reference)

            result = georeference_from_reference_tiles(
                source_image=source_image,
                reference=effective_reference,
                output_dir=storage.job_dir(job.job_id),
                config=config,
                progress_callback=_job_progress_callback(
                    job.job_id,
                    repository,
                    current_job_getter=_get_current_job,
                    current_job_setter=_set_current_job,
                    total_images=1,
                    current_image_index=1,
                    current_asset_uri=images[0],
                    phase="matching_candidates",
                ),
            )
        except _JobCanceled:
            return _cancel_real_reference_job(job, storage, current_job)
        except Exception as exc:
            exc_type = type(exc).__name__
            failed = _fail_real_reference_without_synthetic_output(
                job,
                storage,
                reason=f"({exc_type}) {exc}",
                processing_started_at=process_started_at,
                processing_duration_seconds=_duration_seconds(process_started_clock),
            )
            return failed

        if isinstance(result, CandidateGeoreferenceFailure):
            return _fail_real_reference_without_synthetic_output(
                job,
                storage,
                reason=result.reason,
                attempts=[attempt.to_json() for attempt in result.attempts],
                processing_started_at=process_started_at,
                processing_duration_seconds=_duration_seconds(process_started_clock),
            )
        return _succeed_real_reference_job(
            job,
            storage,
            result,
            processing_started_at=process_started_at,
            processing_duration_seconds=_duration_seconds(process_started_clock),
        )

    try:
        return _process_real_reference_batch_job(job, storage, repository, images)
    except Exception as exc:
        exc_type = type(exc).__name__
        return _fail_real_reference_without_synthetic_output(
            job, storage, reason=f"({exc_type}) {exc}"
        )



class _JobCanceled(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class _BootstrapSeed:
    image_index: int
    patch: PatchInput
    confidence: float


@dataclass(frozen=True, slots=True)
class _AutoAoiRuntimeState:
    enabled: bool
    decision: dict[str, object] | None
    reference: RealReferenceJobInput
    selected_bounds: Bounds | None
    reason: str
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class _AutoAoiFallbackLevel:
    name: str
    source: str
    buffer_percent: float | None = None
    top_k: int | None = None


def _utcnow_iso() -> str:
    return datetime.now(UTC).isoformat()


def _duration_seconds(started_at: float) -> float:
    return round(max(0.0, perf_counter() - started_at), 3)


def _job_timing_payload(
    job: JobRecord,
    *,
    started_at: str,
    finished_at: str,
    duration_seconds: float,
) -> dict[str, object]:
    return {
        "job_created_at": job.created_at.isoformat(),
        "processing_started_at": started_at,
        "processing_finished_at": finished_at,
        "processing_duration_seconds": duration_seconds,
    }


def _process_real_reference_batch_job(
    job: JobRecord,
    storage: LocalArtifactStorage,
    repository: JobRepository | None,
    images: tuple[str, ...],
) -> JobRecord:
    process_started_at = _utcnow_iso()
    process_started_clock = perf_counter()
    reference = _real_reference_input_from_payload(job.request_payload)
    config = _candidate_config_from_payload(job.request_payload, reference)
    auto_aoi_enabled = _auto_aoi_enabled(job.request_payload)
    auto_aoi_policy_payload = _auto_aoi_policy_payload(job.request_payload)
    total = len(images)
    per_image_results: list[dict[str, Any]] = []
    records: list[ArtifactRecord] = []
    current_job = job

    def _get_current_job() -> JobRecord:
        return current_job

    def _set_current_job(value: JobRecord) -> None:
        nonlocal current_job
        current_job = value

    success_count = 0
    failure_count = 0
    retry_count = 0
    retry_success_count = 0
    approved_patch_ids: list[str] = []
    bootstrap_seeds: list[_BootstrapSeed] = []

    for index, asset_uri in enumerate(images, start=1):
        if _job_cancel_requested(job.job_id, repository):
            return _cancel_real_reference_job(job, storage, current_job)
        image_started_at = _utcnow_iso()
        image_started_clock = perf_counter()
        current_job = _with_progress(
            current_job,
            total_images=total,
            current_image_index=index,
            current_asset_uri=asset_uri,
            phase="matching_candidates",
            message=f"Processando imagem {index}/{total}.",
        )
        _safe_repository_save(repository, current_job)

        try:
            source_image = _load_source_image_for_asset(asset_uri, job.request_payload)
        except Exception as exc:
            failure_count += 1
            failed = _failed_image_result(index, asset_uri, reason=str(exc), attempts=[])
            _add_image_timing(failed, image_started_at, image_started_clock)
            records.append(_write_image_result_artifact(job, storage, failed))
            per_image_results.append(failed)
            continue

        auto_aoi_state = _auto_aoi_runtime_state_for_image(
            job.request_payload,
            reference,
            asset_uri=asset_uri,
            image_index=index,
        )
        effective_reference = auto_aoi_state.reference
        output_dir = storage.job_dir(job.job_id) / f"image_{index:03d}"
        auto_aoi_attempts: list[dict[str, object]] = []
        try:
            result = georeference_from_reference_tiles(
                source_image=source_image,
                reference=effective_reference,
                output_dir=output_dir,
                config=config,
                progress_callback=_job_progress_callback(
                    job.job_id,
                    repository,
                    current_job_getter=_get_current_job,
                    current_job_setter=_set_current_job,
                    total_images=total,
                    current_image_index=index,
                    current_asset_uri=asset_uri,
                    phase="matching_candidates",
                ),
            )
        except _JobCanceled:
            return _cancel_real_reference_job(job, storage, current_job)
        except Exception as exc:
            result = CandidateGeoreferenceFailure(attempts=(), reason=str(exc))

        if auto_aoi_state.enabled:
            auto_aoi_attempts.append(
                _auto_aoi_attempt_report(
                    attempt_no=1,
                    attempt_name="initial",
                    source="selected" if auto_aoi_state.selected_bounds is not None else "original",
                    bounds=effective_reference.bounds,
                    result=result,
                    note=auto_aoi_state.reason,
                )
            )

        original_attempts: list[dict[str, object]] = []
        if isinstance(result, CandidateGeoreferenceFailure):
            original_attempts = [attempt.to_json() for attempt in result.attempts]
            if auto_aoi_state.enabled:
                (
                    auto_retry_result,
                    auto_retry_candidate_attempts,
                    auto_retry_aoi_attempts,
                    successful_auto_level,
                ) = _run_auto_aoi_fallbacks(
                    job=job,
                    storage=storage,
                    repository=repository,
                    current_job_getter=_get_current_job,
                    current_job_setter=_set_current_job,
                    total_images=total,
                    current_image_index=index,
                    current_asset_uri=asset_uri,
                    source_image=source_image,
                    original_reference=reference,
                    initial_state=auto_aoi_state,
                    config=config,
                    output_dir=output_dir,
                    seen_bounds=(effective_reference.bounds,),
                    initial_result=result,
                )
                auto_aoi_attempts.extend(auto_retry_aoi_attempts)
                if isinstance(auto_retry_result, CandidateGeoreferenceSuccess):
                    success_count += 1
                    image_records, image_result = _write_prefixed_success_artifacts(
                        job,
                        storage,
                        auto_retry_result,
                        prefix=f"image_{index:03d}",
                        asset_uri=asset_uri,
                        image_index=index,
                    )
                    image_result["attempts"] = [
                        *original_attempts,
                        *auto_retry_candidate_attempts,
                    ]
                    image_result["candidate_attempt_count"] = len(image_result["attempts"])
                    image_result["sprint19_2_retry"] = {
                        "used": False,
                        "reason": "auto_aoi_succeeded",
                    }
                    image_result["auto_aoi"] = _auto_aoi_result_payload(
                        auto_aoi_state,
                        auto_aoi_attempts,
                        successful_fallback_level=successful_auto_level,
                        policy=auto_aoi_policy_payload,
                    )
                    _add_accepted_footprint(image_result, auto_retry_result)
                    _add_image_timing(image_result, image_started_at, image_started_clock)
                    approved_patch_ids.append(auto_retry_result.patch.patch_id)
                    bootstrap_seeds.append(_bootstrap_seed_from_result(index, auto_retry_result))
                    records.extend(image_records)
                    records.append(_write_image_result_artifact(job, storage, image_result))
                    per_image_results.append(image_result)
                    continue
                original_attempts = [*original_attempts, *auto_retry_candidate_attempts]
            retry_config = _retry_config_for_failed_image(
                config,
                reference,
                job.request_payload,
                approved_patch_ids=tuple(approved_patch_ids),
            )
            if _should_retry_failed_image(
                config,
                retry_config,
                attempts=original_attempts,
                config_payload=_payload_dict(job.request_payload.get("config")),
            ):
                retry_count += 1
                current_job = _with_progress(
                    current_job,
                    total_images=total,
                    current_image_index=index,
                    current_asset_uri=asset_uri,
                    phase="retry_failed_image",
                    message=f"Reexecutando imagem {index}/{total} com busca ampliada.",
                )
                if not _safe_repository_save(repository, current_job):
                    if _job_cancel_requested(job.job_id, repository):
                        return _cancel_real_reference_job(job, storage, current_job)
                try:
                    retry_result = georeference_from_reference_tiles(
                        source_image=source_image,
                        reference=reference,
                        output_dir=output_dir,
                        config=retry_config,
                        progress_callback=_job_progress_callback(
                            job.job_id,
                            repository,
                            current_job_getter=_get_current_job,
                            current_job_setter=_set_current_job,
                            total_images=total,
                            current_image_index=index,
                            current_asset_uri=asset_uri,
                            phase="retry_failed_image",
                        ),
                    )
                except _JobCanceled:
                    return _cancel_real_reference_job(job, storage, current_job)
                except Exception as exc:
                    retry_result = CandidateGeoreferenceFailure(attempts=(), reason=str(exc))
                retry_attempts = [attempt.to_json() for attempt in retry_result.attempts]
                if isinstance(retry_result, CandidateGeoreferenceSuccess):
                    success_count += 1
                    retry_success_count += 1
                    image_records, image_result = _write_prefixed_success_artifacts(
                        job,
                        storage,
                        retry_result,
                        prefix=f"image_{index:03d}",
                        asset_uri=asset_uri,
                        image_index=index,
                    )
                    image_result["attempts"] = [*original_attempts, *retry_attempts]
                    image_result["candidate_attempt_count"] = len(image_result["attempts"])
                    image_result["sprint19_2_retry"] = {
                        "used": True,
                        "status": "succeeded",
                        "initial_attempt_count": len(original_attempts),
                        "retry_attempt_count": len(retry_attempts),
                        "retry_config": _candidate_config_report(
                            retry_config, reference, job.request_payload
                        ),
                        "prioritized_approved_patch_ids": list(approved_patch_ids),
                    }
                    if auto_aoi_state.enabled:
                        image_result["auto_aoi"] = _auto_aoi_result_payload(
                            auto_aoi_state,
                            auto_aoi_attempts,
                            successful_fallback_level=None,
                            policy=auto_aoi_policy_payload,
                        )
                    _add_accepted_footprint(image_result, retry_result)
                    _add_image_timing(image_result, image_started_at, image_started_clock)
                    approved_patch_ids.append(retry_result.patch.patch_id)
                    bootstrap_seeds.append(_bootstrap_seed_from_result(index, retry_result))
                    records.extend(image_records)
                    records.append(_write_image_result_artifact(job, storage, image_result))
                    per_image_results.append(image_result)
                    continue
                combined_attempts = [*original_attempts, *retry_attempts]
                failure_count += 1
                failed = _failed_image_result(
                    index,
                    asset_uri,
                    reason=retry_result.reason,
                    attempts=combined_attempts,
                )
                failed["sprint19_2_retry"] = {
                    "used": True,
                    "status": "failed",
                    "initial_attempt_count": len(original_attempts),
                    "retry_attempt_count": len(retry_attempts),
                    "retry_config": _candidate_config_report(
                        retry_config, reference, job.request_payload
                    ),
                    "prioritized_approved_patch_ids": list(approved_patch_ids),
                }
                if auto_aoi_state.enabled:
                    failed["auto_aoi"] = _auto_aoi_result_payload(
                        auto_aoi_state,
                        auto_aoi_attempts,
                        successful_fallback_level=None,
                        policy=auto_aoi_policy_payload,
                    )
                _add_image_timing(failed, image_started_at, image_started_clock)
                records.append(_write_image_result_artifact(job, storage, failed))
                per_image_results.append(failed)
                continue

            failure_count += 1
            failed = _failed_image_result(
                index,
                asset_uri,
                reason=result.reason,
                attempts=original_attempts,
            )
            failed["sprint19_2_retry"] = {"used": False, "reason": "retry_config_equals_initial"}
            if auto_aoi_state.enabled:
                failed["auto_aoi"] = _auto_aoi_result_payload(
                    auto_aoi_state,
                    auto_aoi_attempts,
                    successful_fallback_level=None,
                    policy=auto_aoi_policy_payload,
                )
            _add_image_timing(failed, image_started_at, image_started_clock)
            records.append(_write_image_result_artifact(job, storage, failed))
            per_image_results.append(failed)
            continue

        success_count += 1
        image_records, image_result = _write_prefixed_success_artifacts(
            job,
            storage,
            result,
            prefix=f"image_{index:03d}",
            asset_uri=asset_uri,
            image_index=index,
        )
        image_result["candidate_attempt_count"] = len(image_result.get("attempts", []))
        image_result["sprint19_2_retry"] = {"used": False}
        if auto_aoi_state.enabled:
            image_result["auto_aoi"] = _auto_aoi_result_payload(
                auto_aoi_state,
                auto_aoi_attempts,
                successful_fallback_level="initial",
                policy=auto_aoi_policy_payload,
            )
        _add_accepted_footprint(image_result, result)
        _add_image_timing(image_result, image_started_at, image_started_clock)
        approved_patch_ids.append(result.patch.patch_id)
        bootstrap_seeds.append(_bootstrap_seed_from_result(index, result))
        records.extend(image_records)
        records.append(_write_image_result_artifact(job, storage, image_result))
        per_image_results.append(image_result)

    bootstrap_report: dict[str, object] | None = None
    if _bootstrap_enabled(job.request_payload):
        bootstrap_report = _run_batch_bootstrap_recovery(
            job,
            storage,
            repository,
            current_job_getter=_get_current_job,
            current_job_setter=_set_current_job,
            total_images=total,
            per_image_results=per_image_results,
            records=records,
            seeds=bootstrap_seeds,
            config=config,
            images=images,
        )
        success_count = sum(1 for item in per_image_results if item.get("status") == "succeeded")
        failure_count = total - success_count

    status = JobStatus.SUCCEEDED if success_count > 0 else JobStatus.FAILED
    artifact_origin = (
        "georeferenced_candidate_reference_batch"
        if success_count > 0
        else "no_synthetic_georeferencing_output"
    )
    overall_status = (
        "succeeded" if failure_count == 0 else "partial" if success_count > 0 else "failed"
    )
    process_finished_at = _utcnow_iso()
    process_duration_seconds = _duration_seconds(process_started_clock)
    for image_index in range(1, total + 1):
        diagnostics_record = _write_attempt_diagnostics_archive(
            job,
            storage,
            storage.job_dir(job.job_id) / f"image_{image_index:03d}",
            f"image_{image_index:03d}_attempt_diagnostics.zip",
        )
        if diagnostics_record is not None:
            records.append(diagnostics_record)
    records.extend(_write_sprint21_diagnostic_reports(job, storage, per_image_results))
    footprint_record = _write_accepted_footprints_gpkg(job, storage, per_image_results)
    if footprint_record is not None:
        records.append(footprint_record)
    auto_aoi_summary = _auto_aoi_batch_summary(
        enabled=auto_aoi_enabled,
        policy=auto_aoi_policy_payload,
        per_image_results=per_image_results,
    )
    auto_aoi_records = _write_auto_aoi_final_artifacts(
        job,
        storage,
        enabled=auto_aoi_enabled,
        policy=auto_aoi_policy_payload,
        summary=auto_aoi_summary,
        per_image_results=per_image_results,
    )
    if auto_aoi_records:
        auto_aoi_summary["artifact_names"] = [record.name for record in auto_aoi_records]
        records.extend(auto_aoi_records)
    result_payload: dict[str, Any] = {
        "message": (
            "Georreferenciamento em lote concluído com resultados por imagem."
            if success_count > 0
            else "Nenhuma imagem do lote passou no verificador geométrico forte."
        ),
        "artifact_origin": artifact_origin,
        "overall_status": overall_status,
        "image_count": total,
        "timing": _job_timing_payload(
            job,
            started_at=process_started_at,
            finished_at=process_finished_at,
            duration_seconds=process_duration_seconds,
        ),
        "success_count": success_count,
        "failure_count": failure_count,
        "per_image_results": per_image_results,
        "candidate_attempt_count": sum(
            len(item.get("attempts", [])) for item in per_image_results
        ),
        "best_failed_attempts_by_image": {
            str(item.get("image_index")): item.get("best_failed_attempts", [])
            for item in per_image_results
            if item.get("status") == "failed"
        },
        "best_failed_attempts": _best_failed_attempts(
            [
                attempt
                for item in per_image_results
                for attempt in item.get("attempts", [])
                if isinstance(attempt, dict)
            ]
        ),
        "aoi_report": _aoi_report(job.request_payload),
        "effective_reference": _effective_reference_report(reference),
        "config_effective": _candidate_config_report(config, reference, job.request_payload),
        "sprint19_2": {
            "adaptive_candidate_search": True,
            "failed_image_retry": True,
            "retry_count": retry_count,
            "retry_success_count": retry_success_count,
            "retry_prioritizes_approved_footprint_neighborhood": True,
            "approved_patch_ids": list(approved_patch_ids),
        },
        "sprint21": {
            "processing_mode": _processing_mode(job.request_payload),
            "diagnostic_mode": _processing_mode(job.request_payload) == "diagnostic",
            "auto_aoi": auto_aoi_summary,
            "bootstrap_intralote": bootstrap_report,
        },
        "progress": {
            "phase": "finished",
            "current_image_index": total,
            "total_images": total,
            "percent_complete": 100.0,
        },
    }
    _maybe_add_sprint22_ai_summary(
        result_payload,
        config.ai_matching,
        [
            attempt
            for item in per_image_results
            for attempt in item.get("attempts", [])
            if isinstance(attempt, dict)
        ],
    )
    job_report = storage.write_json(
        job.job_id,
        "job_report.json",
        {
            "job_id": job.job_id,
            "status": status.value,
            "timing": result_payload["timing"],
            "result": result_payload,
        },
    )
    updated = current_job
    for artifact in (*records, job_report):
        updated = updated.with_artifact(
            artifact,
            event=JobEvent(
                phase="artifact",
                status="succeeded",
                message="Artefato de lote gravado.",
                metadata={"artifact": artifact.name},
            ),
        )
    return updated.with_status(
        status,
        result_payload=result_payload,
        error_message=(
            None if success_count > 0 else "Nenhuma imagem passou no verificador geométrico."
        ),
        event=JobEvent(
            phase="worker_finish",
            status=status.value,
            message=(
                "Worker concluiu georreferenciamento real em lote."
                if success_count > 0
                else "Worker finalizou lote sem COG sintético."
            ),
            metadata={
                "success_count": success_count,
                "failure_count": failure_count,
                "retry_count": retry_count,
                "retry_success_count": retry_success_count,
            },
        ),
    )



def _auto_aoi_config_payload(request_payload: dict[str, Any]) -> dict[str, object]:
    config = _payload_dict(request_payload.get("config"))
    auto_aoi = _payload_dict(config.get("auto_aoi"))
    return auto_aoi


def _auto_aoi_enabled(request_payload: dict[str, Any]) -> bool:
    return bool(_auto_aoi_config_payload(request_payload).get("enabled"))


def _auto_aoi_policy_payload(request_payload: dict[str, Any]) -> dict[str, object]:
    auto_aoi = _auto_aoi_config_payload(request_payload)
    policy = _payload_dict(auto_aoi.get("policy"))
    if not policy and auto_aoi.get("mode") is not None:
        policy = {"mode": str(auto_aoi.get("mode"))}
    return policy


def _auto_aoi_runtime_state_for_image(
    request_payload: dict[str, Any],
    original_reference: RealReferenceJobInput,
    *,
    asset_uri: str,
    image_index: int,
) -> _AutoAoiRuntimeState:
    if not _auto_aoi_enabled(request_payload):
        return _AutoAoiRuntimeState(
            enabled=False,
            decision=None,
            reference=original_reference,
            selected_bounds=None,
            reason="auto_aoi_disabled",
        )

    decision = _resolve_auto_aoi_decision_for_image(
        request_payload,
        asset_uri=asset_uri,
        image_index=image_index,
    )
    if decision is None:
        return _AutoAoiRuntimeState(
            enabled=True,
            decision=None,
            reference=original_reference,
            selected_bounds=None,
            reason="auto_aoi_decision_not_found; using_original_aoi",
            warnings=("auto_aoi_decision_not_found",),
        )

    if not bool(decision.get("selected", True)):
        return _AutoAoiRuntimeState(
            enabled=True,
            decision=decision,
            reference=original_reference,
            selected_bounds=None,
            reason="auto_aoi_decision_not_selected; using_original_aoi",
            warnings=("auto_aoi_decision_not_selected",),
        )

    bounds = _bounds_from_auto_aoi_payload(decision.get("bounds"))
    if bounds is None:
        return _AutoAoiRuntimeState(
            enabled=True,
            decision=decision,
            reference=original_reference,
            selected_bounds=None,
            reason="auto_aoi_invalid_bounds; using_original_aoi",
            warnings=("auto_aoi_invalid_bounds",),
        )

    return _AutoAoiRuntimeState(
        enabled=True,
        decision=decision,
        reference=_build_reference_for_operational_bounds(original_reference, bounds),
        selected_bounds=bounds,
        reason="auto_aoi_selected_bounds_applied",
    )


def _resolve_auto_aoi_decision_for_image(
    request_payload: dict[str, Any],
    *,
    asset_uri: str,
    image_index: int,
) -> dict[str, object] | None:
    auto_aoi = _auto_aoi_config_payload(request_payload)
    decisions = auto_aoi.get("decisions")
    if not isinstance(decisions, list | tuple):
        return None

    image_index_key = str(image_index)
    image_id_candidates = {asset_uri, image_index_key, f"image_{image_index:03d}"}
    for item in decisions:
        if not isinstance(item, Mapping):
            continue
        decision = dict(item)
        decision_asset_uri = str(decision.get("asset_uri") or "")
        decision_image_id = str(decision.get("image_id") or "")
        decision_image_index = str(decision.get("image_index") or "")
        if (
            decision_asset_uri == asset_uri
            or decision_image_id in image_id_candidates
            or decision_image_index == image_index_key
        ):
            return decision
    return None


def _bounds_from_auto_aoi_payload(value: object) -> Bounds | None:
    if not isinstance(value, Mapping):
        return None
    try:
        return Bounds(
            minx=float(value["minx"]),
            miny=float(value["miny"]),
            maxx=float(value["maxx"]),
            maxy=float(value["maxy"]),
            crs=str(value.get("crs") or "EPSG:4326"),
        )
    except (KeyError, TypeError, ValueError):
        return None


def _build_reference_for_operational_bounds(
    reference: RealReferenceJobInput,
    bounds: Bounds,
) -> RealReferenceJobInput:
    return replace(reference, bounds=bounds)


def _run_auto_aoi_fallbacks(
    *,
    job: JobRecord,
    storage: LocalArtifactStorage,
    repository: JobRepository | None,
    current_job_getter: Callable[[], JobRecord],
    current_job_setter: Callable[[JobRecord], None],
    total_images: int,
    current_image_index: int,
    current_asset_uri: str,
    source_image: NDArray[np.uint8],
    original_reference: RealReferenceJobInput,
    initial_state: _AutoAoiRuntimeState,
    config: CandidateGeoreferenceConfig,
    output_dir: Path,
    seen_bounds: tuple[Bounds, ...],
    initial_result: CandidateGeoreferenceResult,
) -> tuple[
    CandidateGeoreferenceResult | None,
    list[dict[str, object]],
    list[dict[str, object]],
    str | None,
]:
    candidate_attempts: list[dict[str, object]] = []
    auto_aoi_attempts: list[dict[str, object]] = []
    auto_aoi = _auto_aoi_config_payload(job.request_payload)
    fallback = _payload_dict(auto_aoi.get("fallback"))
    if fallback and not bool(fallback.get("enabled", True)):
        return None, candidate_attempts, auto_aoi_attempts, None
    # Patch 29.3: AOI automática não pode piorar o lote sem uma rota de volta.
    # O fallback para AOI original roda por padrão quando a AOI por imagem/cluster
    # falha, porque a AOI inicial ampla já se mostrou mais robusta em alguns lotes.
    only_if_near_miss = bool(fallback.get("only_if_near_miss", False))
    if only_if_near_miss and not _result_has_near_miss(initial_result):
        auto_aoi_attempts.append(
            _auto_aoi_skipped_attempt_report(
                attempt_no=2,
                attempt_name="fallback_skipped",
                source="adaptive_budget",
                reason="auto_aoi_fallback_requires_near_miss",
            )
        )
        return None, candidate_attempts, auto_aoi_attempts, None

    checked_bounds = list(seen_bounds)
    attempt_no = 2
    for level in _auto_aoi_fallback_levels(job.request_payload):
        level_bounds = _auto_aoi_bounds_for_level(
            level,
            decision=initial_state.decision,
            selected_bounds=initial_state.selected_bounds,
            original_reference=original_reference,
        )
        if level_bounds is None:
            auto_aoi_attempts.append(
                _auto_aoi_skipped_attempt_report(
                    attempt_no=attempt_no,
                    attempt_name=level.name,
                    source=level.source,
                    reason="fallback_level_without_available_geometry",
                )
            )
            attempt_no += 1
            continue
        if _bounds_seen(level_bounds, checked_bounds):
            auto_aoi_attempts.append(
                _auto_aoi_skipped_attempt_report(
                    attempt_no=attempt_no,
                    attempt_name=level.name,
                    source=level.source,
                    reason="fallback_bounds_already_tried",
                    bounds=level_bounds,
                )
            )
            attempt_no += 1
            continue
        checked_bounds.append(level_bounds)
        fallback_reference = _build_reference_for_operational_bounds(
            original_reference,
            level_bounds,
        )
        _set_auto_aoi_progress(
            job=job,
            repository=repository,
            current_job_getter=current_job_getter,
            current_job_setter=current_job_setter,
            total_images=total_images,
            current_image_index=current_image_index,
            current_asset_uri=current_asset_uri,
            level_name=level.name,
        )
        try:
            result = georeference_from_reference_tiles(
                source_image=source_image,
                reference=fallback_reference,
                output_dir=output_dir,
                config=config,
                progress_callback=_job_progress_callback(
                    job.job_id,
                    repository,
                    current_job_getter=current_job_getter,
                    current_job_setter=current_job_setter,
                    total_images=total_images,
                    current_image_index=current_image_index,
                    current_asset_uri=current_asset_uri,
                    phase="auto_aoi_fallback",
                ),
            )
        except _JobCanceled:
            raise
        except Exception as exc:
            result = CandidateGeoreferenceFailure(attempts=(), reason=str(exc))

        candidate_attempts.extend(attempt.to_json() for attempt in result.attempts)
        auto_aoi_attempts.append(
            _auto_aoi_attempt_report(
                attempt_no=attempt_no,
                attempt_name=level.name,
                source=level.source,
                bounds=level_bounds,
                result=result,
                note="auto_aoi_fallback",
            )
        )
        if isinstance(result, CandidateGeoreferenceSuccess):
            return result, candidate_attempts, auto_aoi_attempts, level.name
        attempt_no += 1

    return None, candidate_attempts, auto_aoi_attempts, None


def _set_auto_aoi_progress(
    *,
    job: JobRecord,
    repository: JobRepository | None,
    current_job_getter: Callable[[], JobRecord],
    current_job_setter: Callable[[JobRecord], None],
    total_images: int,
    current_image_index: int,
    current_asset_uri: str,
    level_name: str,
) -> None:
    updated = _with_progress(
        current_job_getter(),
        total_images=total_images,
        current_image_index=current_image_index,
        current_asset_uri=current_asset_uri,
        phase="auto_aoi_fallback",
        message=(
            f"Reexecutando imagem {current_image_index}/{total_images} "
            f"com fallback AOI automatizada: {level_name}."
        ),
    )
    current_job_setter(updated)
    _safe_repository_save(repository, updated)
    if _job_cancel_requested(job.job_id, repository):
        raise _JobCanceled


def _auto_aoi_fallback_levels(request_payload: dict[str, Any]) -> tuple[_AutoAoiFallbackLevel, ...]:
    auto_aoi = _auto_aoi_config_payload(request_payload)
    fallback = _payload_dict(auto_aoi.get("fallback"))
    raw_levels = fallback.get("levels")
    if isinstance(raw_levels, list | tuple):
        parsed_levels: list[_AutoAoiFallbackLevel] = []
        for raw_level in raw_levels:
            if not isinstance(raw_level, Mapping):
                continue
            name = str(raw_level.get("name") or "fallback")
            source = str(raw_level.get("source") or "selected")
            parsed_levels.append(
                _AutoAoiFallbackLevel(
                    name=name,
                    source=source,
                    buffer_percent=_optional_positive_float(raw_level.get("buffer_percent"), None),
                    top_k=_optional_positive_int(raw_level.get("top_k")),
                )
            )
        if parsed_levels:
            return _limit_auto_aoi_fallback_levels(parsed_levels, fallback)
    return _limit_auto_aoi_fallback_levels(
        [
            _AutoAoiFallbackLevel(name="auto_aoi_30", source="selected", buffer_percent=0.30),
            _AutoAoiFallbackLevel(name="original_aoi", source="original"),
        ],
        fallback,
    )


def _limit_auto_aoi_fallback_levels(
    levels: list[_AutoAoiFallbackLevel],
    fallback: dict[str, object],
) -> tuple[_AutoAoiFallbackLevel, ...]:
    max_levels = _optional_positive_int(fallback.get("max_levels"), 2) or 2
    return tuple(levels[: max(1, max_levels)])


def _auto_aoi_bounds_for_level(
    level: _AutoAoiFallbackLevel,
    *,
    decision: dict[str, object] | None,
    selected_bounds: Bounds | None,
    original_reference: RealReferenceJobInput,
) -> Bounds | None:
    if level.source == "original":
        return original_reference.bounds
    if level.source == "selected":
        if selected_bounds is None:
            return None
        if level.buffer_percent is None or level.buffer_percent <= 0.0:
            return selected_bounds
        max_buffer_m = _auto_aoi_level_max_buffer_m(decision)
        expanded = buffer_bounds(
            selected_bounds,
            buffer_percent=level.buffer_percent,
            min_buffer_m=0.0,
            max_buffer_m=max_buffer_m,
        )
        return reproject_bounds(expanded, selected_bounds.crs)
    if level.source == "topk":
        return _auto_aoi_topk_bounds_from_decision(decision, level.top_k)
    return None


def _auto_aoi_topk_bounds_from_decision(
    decision: dict[str, object] | None,
    top_k: int | None,
) -> Bounds | None:
    if decision is None:
        return None
    metadata = _payload_dict(decision.get("metadata"))
    key = f"top{top_k}_bounds" if top_k is not None else "topk_bounds"
    bounds = _bounds_from_auto_aoi_payload(metadata.get(key))
    if bounds is not None:
        return bounds
    return _bounds_from_auto_aoi_payload(metadata.get("topk_bounds"))


def _auto_aoi_level_max_buffer_m(decision: dict[str, object] | None) -> float | None:
    if decision is None:
        return None
    metadata = _payload_dict(decision.get("metadata"))
    value = metadata.get("max_buffer_m")
    if value is None:
        return None
    parsed = _as_float(value, -1.0)
    return parsed if parsed >= 0.0 else None


def _bounds_seen(bounds: Bounds, seen_bounds: Iterable[Bounds]) -> bool:
    candidate = bounds_to_epsg3857(bounds)
    tolerance = 1e-6
    for item in seen_bounds:
        other = bounds_to_epsg3857(item)
        if (
            abs(candidate.minx - other.minx) <= tolerance
            and abs(candidate.miny - other.miny) <= tolerance
            and abs(candidate.maxx - other.maxx) <= tolerance
            and abs(candidate.maxy - other.maxy) <= tolerance
        ):
            return True
    return False


def _auto_aoi_attempt_report(
    *,
    attempt_no: int,
    attempt_name: str,
    source: str,
    bounds: Bounds,
    result: CandidateGeoreferenceResult,
    note: str,
) -> dict[str, object]:
    if isinstance(result, CandidateGeoreferenceSuccess):
        return {
            "attempt_no": attempt_no,
            "attempt_name": attempt_name,
            "source": source,
            "bounds": _bounds_payload(bounds),
            "status": "succeeded",
            "quality_passed": True,
            "candidate_attempt_count": len(result.attempts),
            "note": note,
            "patch_id": result.patch.patch_id,
            "inliers": result.match_set.inlier_count,
            "inlier_ratio": result.match_set.inlier_ratio,
            "rmse_px": result.match_set.rmse_px,
            "p95_px": result.match_set.p95_error_px,
        }
    return {
        "attempt_no": attempt_no,
        "attempt_name": attempt_name,
        "source": source,
        "bounds": _bounds_payload(bounds),
        "status": "failed",
        "quality_passed": False,
        "candidate_attempt_count": len(result.attempts),
        "note": note,
        "reason": result.reason,
    }


def _auto_aoi_skipped_attempt_report(
    *,
    attempt_no: int,
    attempt_name: str,
    source: str,
    reason: str,
    bounds: Bounds | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "attempt_no": attempt_no,
        "attempt_name": attempt_name,
        "source": source,
        "status": "skipped",
        "quality_passed": False,
        "reason": reason,
    }
    if bounds is not None:
        payload["bounds"] = _bounds_payload(bounds)
    return payload


def _auto_aoi_result_payload(
    state: _AutoAoiRuntimeState,
    attempts: list[dict[str, object]],
    *,
    successful_fallback_level: str | None,
    policy: dict[str, object],
) -> dict[str, object]:
    decision = state.decision or {}
    return {
        "enabled": state.enabled,
        "decision_found": state.decision is not None,
        "strategy": decision.get("strategy"),
        "confidence": decision.get("confidence"),
        "selected": decision.get("selected"),
        "selected_bounds": (
            _bounds_payload(state.selected_bounds) if state.selected_bounds else None
        ),
        "effective_initial_bounds": _bounds_payload(state.reference.bounds),
        "source_candidate_id": decision.get("source_candidate_id"),
        "source_patch_id": decision.get("source_patch_id"),
        "source_rank": decision.get("source_rank"),
        "score_total": decision.get("score_total"),
        "score_visual": decision.get("score_visual"),
        "score_geom": decision.get("score_geom"),
        "rank_gap": decision.get("rank_gap"),
        "cluster_id": decision.get("cluster_id"),
        "cluster_supported": decision.get("cluster_supported"),
        "was_outlier": decision.get("was_outlier"),
        "reason": state.reason,
        "decision_reason": decision.get("reason"),
        "warnings": list(state.warnings),
        "successful_fallback_level": successful_fallback_level,
        "attempt_count": len(attempts),
        "attempts": attempts,
        "policy": dict(policy),
    }


def _auto_aoi_batch_summary(
    *,
    enabled: bool,
    policy: dict[str, object],
    per_image_results: Iterable[dict[str, Any]],
) -> dict[str, object]:
    results = list(per_image_results)
    auto_payloads: list[dict[str, object]] = []
    for item in results:
        auto_payload = item.get("auto_aoi")
        if isinstance(auto_payload, dict):
            auto_payloads.append(cast(dict[str, object], auto_payload))
    return {
        "enabled": enabled,
        "policy": dict(policy),
        "image_count": len(results),
        "images_with_auto_aoi_payload": len(auto_payloads),
        "succeeded_with_initial_auto_aoi": sum(
            1
            for item in auto_payloads
            if item.get("successful_fallback_level") == "initial"
        ),
        "succeeded_after_auto_aoi_fallback": sum(
            1
            for item in auto_payloads
            if item.get("successful_fallback_level") not in {None, "initial"}
        ),
        "fallback_original_attempt_count": _auto_aoi_original_attempt_count(auto_payloads),
        "warning_count": _auto_aoi_warning_count(auto_payloads),
    }



def _auto_aoi_original_attempt_count(auto_payloads: Iterable[dict[str, object]]) -> int:
    count = 0
    for item in auto_payloads:
        attempts = item.get("attempts")
        if not isinstance(attempts, list):
            continue
        for attempt in attempts:
            if (
                isinstance(attempt, dict)
                and attempt.get("source") == "original"
                and attempt.get("status") != "skipped"
            ):
                count += 1
    return count


def _auto_aoi_warning_count(auto_payloads: Iterable[dict[str, object]]) -> int:
    count = 0
    for item in auto_payloads:
        warnings = item.get("warnings")
        if isinstance(warnings, list):
            count += len(warnings)
    return count

def _bounds_payload(bounds: Bounds | None) -> dict[str, object] | None:
    if bounds is None:
        return None
    return {
        "minx": bounds.minx,
        "miny": bounds.miny,
        "maxx": bounds.maxx,
        "maxy": bounds.maxy,
        "crs": bounds.crs,
    }


def _succeed_synthetic_sprint16b_candidate_job(
    job: JobRecord,
    storage: LocalArtifactStorage,
) -> JobRecord:
    from app.core.search.index import PatchInput
    from app.core.search.mock_tiles import mock_tile_image
    from app.core.tiling.math import tile_bounds
    from app.core.tiling.types import TileCoord

    coord = TileCoord(z=3, x=2, y=3)
    bounds = tile_bounds(coord)
    image = mock_tile_image(coord)
    job_dir = storage.job_dir(job.job_id)
    job_dir.mkdir(parents=True, exist_ok=True)

    cog_path = export_cog(image, job_dir / "georeferenced_output.cog.tif", bounds)
    cog_validation = dict(validate_cog(cog_path))
    match_set = _synthetic_sprint16b_match_set()

    result = CandidateGeoreferenceSuccess(
        patch=PatchInput(
            patch_id="mock_xyz-z3-x2-y3",
            image=image,
            bounds=bounds,
            source_id="mock_xyz",
            zoom=3,
            quality_score=1.0,
        ),
        rank=1,
        score_visual=1.0,
        homography=np.eye(3, dtype=np.float32),
        warped_image=image,
        match_set=match_set,
        cog_validation=cog_validation,
        attempts=(),
    )
    return _succeed_real_reference_job(job, storage, result)


def _succeed_real_reference_job(
    job: JobRecord,
    storage: LocalArtifactStorage,
    result: CandidateGeoreferenceSuccess,
    *,
    processing_started_at: str | None = None,
    processing_duration_seconds: float | None = None,
) -> JobRecord:
    job_dir = storage.job_dir(job.job_id)
    first_asset = _image_asset_uris(job.request_payload)[0]
    output_prefix = _output_prefix_for_asset(first_asset, fallback="georeferenced_output")
    named_outputs = output_prefix != "georeferenced_output"
    cog_path = job_dir / "georeferenced_output.cog.tif"
    if named_outputs and cog_path.exists():
        named_cog_path = job_dir / f"{output_prefix}_georref.cog.tif"
        shutil.copyfile(cog_path, named_cog_path)
        cog_path = named_cog_path
    geojson_name = (
        f"{output_prefix}_georref_gcps_matches.geojson"
        if named_outputs
        else "gcps_matches.geojson"
    )
    gpkg_name = (
        f"{output_prefix}_georref_gcps_matches.gpkg"
        if named_outputs
        else "gcps_matches.gpkg"
    )
    validation_name = (
        f"{output_prefix}_georref_cog_validation.json"
        if named_outputs
        else "cog_validation.json"
    )
    reference_width = int(result.patch.image.shape[1])
    reference_height = int(result.patch.image.shape[0])
    geojson_path = write_matches_geojson(
        job_dir / geojson_name,
        result.match_set,
        bounds=result.patch.bounds,
        reference_width=reference_width,
        reference_height=reference_height,
        georeference_origin="georeferenced_candidate_reference",
    )
    gpkg_path = write_matches_gpkg(
        job_dir / gpkg_name,
        result.match_set,
        bounds=result.patch.bounds,
        reference_width=reference_width,
        reference_height=reference_height,
        georeference_origin="georeferenced_candidate_reference",
    )
    validation_record = storage.write_json(job.job_id, validation_name, result.cog_validation)
    stac_path = write_stac_item(
        job_dir / "stac_item.json",
        item_id=f"georref-{job.job_id}",
        bounds=result.patch.bounds,
        cog_path=cog_path,
        assets={"gcps_geojson": geojson_path, "gcps_gpkg": gpkg_path},
        properties={
            "georref:origin": "georeferenced_candidate_reference",
            "georref:matcher": result.match_set.matcher_name,
            "georref:inliers": result.match_set.inlier_count,
            "georref:rmse_px": result.match_set.rmse_px,
            "georref:candidate_patch_id": result.patch.patch_id,
        },
    )
    write_artifact_manifest(
        job_dir / "artifact_manifest.json",
        job_id=job.job_id,
        artifacts=(
            ManifestArtifact(
                cog_path.name,
                cog_path,
                "image/tiff; application=geotiff; profile=cloud-optimized",
                "data",
            ),
            ManifestArtifact(geojson_path.name, geojson_path, "application/geo+json", "gcps"),
            ManifestArtifact(
                gpkg_path.name,
                gpkg_path,
                "application/geopackage+sqlite3",
                "gcps",
            ),
            ManifestArtifact(
                validation_record.name,
                Path(validation_record.uri),
                "application/json",
                "validation",
            ),
            ManifestArtifact("stac_item.json", stac_path, "application/json", "metadata"),
        ),
    )
    process_finished_at = _utcnow_iso()
    timing = _job_timing_payload(
        job,
        started_at=processing_started_at or job.updated_at.isoformat(),
        finished_at=process_finished_at,
        duration_seconds=(
            processing_duration_seconds
            if processing_duration_seconds is not None
            else max(0.0, (datetime.now(UTC) - job.updated_at).total_seconds())
        ),
    )
    result_payload: dict[str, Any] = {
        "message": "Georreferenciamento real concluído a partir de candidato visual aprovado.",
        "artifact_origin": "georeferenced_candidate_reference",
        "geometric_status": "succeeded",
        "matcher_used": result.match_set.matcher_name,
        "real_matches_count": result.match_set.inlier_count,
        "candidate_patch_id": result.patch.patch_id,
        "candidate_rank": result.rank,
        "candidate_score_visual": result.score_visual,
        "timing": timing,
        "candidate_bounds": [
            result.patch.bounds.minx,
            result.patch.bounds.miny,
            result.patch.bounds.maxx,
            result.patch.bounds.maxy,
        ],
        "aoi_report": _aoi_report(job.request_payload),
        "effective_reference": _effective_reference_from_payload(job.request_payload),
        "attempts": [attempt.to_json() for attempt in result.attempts],
        "cog_validation": result.cog_validation,
    }
    _maybe_add_sprint22_ai_summary(
        result_payload,
        _ai_config_for_payload(job.request_payload),
        result_payload.get("attempts", []),
    )
    job_report = storage.write_json(
        job.job_id,
        "job_report.json",
        {
            "job_id": job.job_id,
            "status": JobStatus.SUCCEEDED.value,
            "timing": timing,
            "result": result_payload,
        },
    )
    diagnostic_record = _write_attempt_diagnostics_archive(
        job,
        storage,
        job_dir,
        "attempt_diagnostics.zip",
    )
    diagnostic_records = () if diagnostic_record is None else (diagnostic_record,)

    records = (
        storage.record_existing(
            job.job_id,
            cog_path.name,
            "image/tiff; application=geotiff; profile=cloud-optimized",
        ),
        storage.record_existing(job.job_id, geojson_path.name, "application/geo+json"),
        storage.record_existing(job.job_id, gpkg_path.name, "application/geopackage+sqlite3"),
        validation_record,
        storage.record_existing(job.job_id, "stac_item.json", "application/json"),
        storage.record_existing(job.job_id, "artifact_manifest.json", "application/json"),
        *diagnostic_records,
        job_report,
    )
    updated = job
    for artifact in records:
        updated = updated.with_artifact(
            artifact,
            event=JobEvent(
                phase="artifact",
                status="succeeded",
                message="Artefato real gravado.",
                metadata={"artifact": artifact.name},
            ),
        )
    return updated.with_status(
        JobStatus.SUCCEEDED,
        result_payload=result_payload,
        event=JobEvent(
            phase="worker_finish",
            status="succeeded",
            message="Worker concluiu georreferenciamento real e exportou COG final.",
            metadata={"artifact_origin": "georeferenced_candidate_reference"},
        ),
    )


def _output_prefix_for_asset(asset_uri: str, *, fallback: str) -> str:
    if not asset_uri.startswith("upload://"):
        return fallback
    try:
        settings = get_settings()
        upload_id = asset_uri.removeprefix("upload://")
        upload_dir = settings.upload_dir / "images" / upload_id
        candidates = tuple(path for path in upload_dir.iterdir() if path.is_file())
    except OSError:
        return fallback
    if not candidates:
        return fallback
    return _safe_output_stem(candidates[0].stem, fallback=fallback)


def _safe_output_stem(value: str, *, fallback: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("._-")
    return normalized or fallback


def _write_prefixed_success_artifacts(
    job: JobRecord,
    storage: LocalArtifactStorage,
    result: CandidateGeoreferenceSuccess,
    *,
    prefix: str,
    asset_uri: str,
    image_index: int,
) -> tuple[tuple[ArtifactRecord, ...], dict[str, Any]]:
    job_dir = storage.job_dir(job.job_id)
    work_dir = job_dir / prefix
    output_prefix = _output_prefix_for_asset(asset_uri, fallback=prefix)
    cog_source = work_dir / "georeferenced_output.cog.tif"
    cog_target = job_dir / f"{output_prefix}_georref.cog.tif"
    shutil.copyfile(cog_source, cog_target)
    reference_width = int(result.patch.image.shape[1])
    reference_height = int(result.patch.image.shape[0])
    geojson_path = write_matches_geojson(
        job_dir / f"{output_prefix}_georref_gcps_matches.geojson",
        result.match_set,
        bounds=result.patch.bounds,
        reference_width=reference_width,
        reference_height=reference_height,
        georeference_origin="georeferenced_candidate_reference_batch",
    )
    gpkg_path = write_matches_gpkg(
        job_dir / f"{output_prefix}_georref_gcps_matches.gpkg",
        result.match_set,
        bounds=result.patch.bounds,
        reference_width=reference_width,
        reference_height=reference_height,
        georeference_origin="georeferenced_candidate_reference_batch",
    )
    validation_record = storage.write_json(
        job.job_id,
        f"{output_prefix}_georref_cog_validation.json",
        result.cog_validation,
    )
    image_result: dict[str, Any] = {
        "image_index": image_index,
        "asset_uri": asset_uri,
        "status": "succeeded",
        "artifact_origin": "georeferenced_candidate_reference_batch",
        "candidate_patch_id": result.patch.patch_id,
        "candidate_rank": result.rank,
        "candidate_score_visual": result.score_visual,
        "matcher_used": result.match_set.matcher_name,
        "real_matches_count": result.match_set.inlier_count,
        "attempts": [attempt.to_json() for attempt in result.attempts],
        "artifacts": [
            cog_target.name,
            geojson_path.name,
            gpkg_path.name,
            validation_record.name,
        ],
    }
    return (
        (
            storage.record_existing(
                job.job_id,
                cog_target.name,
                "image/tiff; application=geotiff; profile=cloud-optimized",
            ),
            storage.record_existing(job.job_id, geojson_path.name, "application/geo+json"),
            storage.record_existing(job.job_id, gpkg_path.name, "application/geopackage+sqlite3"),
            validation_record,
        ),
        image_result,
    )


def _failed_image_result(
    image_index: int,
    asset_uri: str,
    *,
    reason: str,
    attempts: list[dict[str, object]],
) -> dict[str, Any]:
    return {
        "image_index": image_index,
        "asset_uri": asset_uri,
        "status": "failed",
        "artifact_origin": "no_synthetic_georeferencing_output",
        "reason": reason,
        "attempts": attempts,
        "candidate_attempt_count": len(attempts),
        "best_failed_attempts": _best_failed_attempts(attempts),
        "diagnostic_hint": _diagnostic_hint(reason, attempts),
    }


def _add_image_timing(
    image_result: dict[str, Any],
    started_at: str,
    started_clock: float,
) -> None:
    finished_at = _utcnow_iso()
    image_result["timing"] = {
        "processing_started_at": started_at,
        "processing_finished_at": finished_at,
        "processing_duration_seconds": _duration_seconds(started_clock),
    }


def _add_accepted_footprint(
    image_result: dict[str, Any],
    result: CandidateGeoreferenceSuccess,
) -> None:
    bounds = result.patch.bounds
    bounds_3857 = bounds_to_epsg3857(bounds)
    image_result["accepted_footprint"] = {
        "patch_id": result.patch.patch_id,
        "bounds": [bounds.minx, bounds.miny, bounds.maxx, bounds.maxy],
        "bounds_crs": bounds.crs,
        "bbox_epsg3857": [
            bounds_3857.minx,
            bounds_3857.miny,
            bounds_3857.maxx,
            bounds_3857.maxy,
        ],
        "source_id": result.patch.source_id,
        "zoom": result.patch.zoom,
    }


def _write_attempt_diagnostics_archive(
    job: JobRecord,
    storage: LocalArtifactStorage,
    diagnostics_root: Path,
    archive_name: str,
) -> ArtifactRecord | None:
    diagnostics_dir = diagnostics_root / "attempt_diagnostics"
    if not diagnostics_dir.exists() or not diagnostics_dir.is_dir():
        return None
    files = [path for path in diagnostics_dir.rglob("*") if path.is_file()]
    if not files:
        return None
    archive_path = storage.job_dir(job.job_id) / archive_name
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    if archive_path.exists():
        archive_path.unlink()
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(files):
            archive.write(path, arcname=str(path.relative_to(diagnostics_root)))
    return storage.record_existing(job.job_id, archive_name, "application/zip")



def _processing_mode(request_payload: dict[str, Any]) -> str:
    config = _payload_dict(request_payload.get("config"))
    return str(config.get("mode") or "balanced").lower()


def _bootstrap_enabled(request_payload: dict[str, Any]) -> bool:
    config = _payload_dict(request_payload.get("config"))
    mode = _processing_mode(request_payload)
    return bool(config.get("enable_batch_bootstrap") or mode == "bootstrap_intralote")


def _bootstrap_seed_from_result(
    image_index: int,
    result: CandidateGeoreferenceSuccess,
) -> _BootstrapSeed:
    image = result.warped_image[:, :, :3] if result.warped_image.ndim == 3 else result.warped_image
    patch = PatchInput(
        patch_id=f"bootstrap-image-{image_index:03d}-{result.patch.patch_id}",
        image=np.asarray(image, dtype=np.uint8),
        bounds=result.patch.bounds,
        source_id=f"bootstrap_image_{image_index:03d}",
        zoom=result.patch.zoom,
        quality_score=float(result.score_visual),
    )
    confidence = min(1.0, max(0.0, float(result.match_set.inlier_ratio)))
    return _BootstrapSeed(image_index=image_index, patch=patch, confidence=confidence)


def _bootstrap_config(
    base: CandidateGeoreferenceConfig,
    request_payload: dict[str, Any],
) -> CandidateGeoreferenceConfig:
    config = _payload_dict(request_payload.get("config"))
    max_refs = _as_int(config.get("max_reference_images_per_failed_image"), 8)
    runtime = _optional_positive_float(config.get("max_seconds_per_bootstrap_image"), 240.0)
    return replace(
        base,
        max_candidates=max(1, min(max_refs, base.max_candidates)),
        min_visual_score=0.0,
        mosaic_radius=0,
        mosaic_retry_radii=(0,),
        zoom_window=0,
        preprocess_modes=normalize_preprocess_modes(
            config.get("bootstrap_preprocess_modes"),
            ("gray", "gray_clahe", "gray_edges", "gray_clahe_edges"),
        ),
        max_match_dimension=max(base.max_match_dimension, 1800),
        flann_checks=max(base.flann_checks, 96),
        strict_validation=True,
        diagnostic_artifacts=True,
        max_runtime_seconds=runtime,
    )


def _run_batch_bootstrap_recovery(
    job: JobRecord,
    storage: LocalArtifactStorage,
    repository: JobRepository | None,
    *,
    current_job_getter: Callable[[], JobRecord],
    current_job_setter: Callable[[JobRecord], None],
    total_images: int,
    per_image_results: list[dict[str, Any]],
    records: list[ArtifactRecord],
    seeds: list[_BootstrapSeed],
    config: CandidateGeoreferenceConfig,
    images: tuple[str, ...],
) -> dict[str, object]:
    config_payload = _payload_dict(job.request_payload.get("config"))
    max_iterations = _as_int(config_payload.get("max_bootstrap_iterations"), 5)
    min_seed_images = _as_int(config_payload.get("min_seed_images"), 2)
    min_seed_confidence = _as_float(config_payload.get("min_seed_confidence"), 0.75)
    max_refs = _as_int(config_payload.get("max_reference_images_per_failed_image"), 8)
    export_graph = bool(config_payload.get("export_bootstrap_graph", True))
    require_spatial_overlap = bool(config_payload.get("require_spatial_overlap", True))
    qualified_seeds = [seed for seed in seeds if seed.confidence >= min_seed_confidence]
    events: list[dict[str, object]] = []
    if len(qualified_seeds) < min_seed_images:
        report = {
            "enabled": True,
            "status": "skipped_not_enough_seed_images",
            "seed_count": len(qualified_seeds),
            "min_seed_images": min_seed_images,
            "min_seed_confidence": min_seed_confidence,
            "events": events,
        }
        records.append(storage.write_json(job.job_id, "batch_bootstrap_report.json", report))
        return report

    bootstrap_cfg = _bootstrap_config(config, job.request_payload)
    recovered_total = 0
    for iteration in range(1, max_iterations + 1):
        failed_items = [item for item in per_image_results if item.get("status") == "failed"]
        if not failed_items:
            break
        iteration_recovered = 0
        for item in failed_items:
            image_index = int(item.get("image_index") or 0)
            if image_index <= 0 or image_index > len(images):
                continue
            seed_patches = tuple(seed.patch for seed in qualified_seeds[:max_refs])
            current_job = _with_progress(
                current_job_getter(),
                total_images=total_images,
                current_image_index=image_index,
                current_asset_uri=str(item.get("asset_uri") or images[image_index - 1]),
                phase="bootstrap_intralote",
                message=(
                    f"Bootstrap intralote iteração {iteration}: "
                    f"imagem {image_index}/{total_images}."
                ),
            )
            current_job_setter(current_job)
            _safe_repository_save(repository, current_job)
            try:
                source_image = _load_source_image_for_asset(
                    images[image_index - 1],
                    job.request_payload,
                )
                result = georeference_from_patch_inputs(
                    source_image=source_image,
                    patches=seed_patches,
                    output_dir=storage.job_dir(job.job_id) / f"image_{image_index:03d}",
                    config=bootstrap_cfg,
                    progress_callback=_job_progress_callback(
                        job.job_id,
                        repository,
                        current_job_getter=current_job_getter,
                        current_job_setter=current_job_setter,
                        total_images=total_images,
                        current_image_index=image_index,
                        current_asset_uri=images[image_index - 1],
                        phase="bootstrap_intralote",
                    ),
                )
            except _JobCanceled:
                raise
            except Exception as exc:
                result = CandidateGeoreferenceFailure(attempts=(), reason=str(exc))

            event: dict[str, object] = {
                "iteration": iteration,
                "image_index": image_index,
                "reference_seed_images": [seed.image_index for seed in qualified_seeds[:max_refs]],
                "require_spatial_overlap": require_spatial_overlap,
            }
            if isinstance(result, CandidateGeoreferenceSuccess):
                image_records, image_result = _write_prefixed_success_artifacts(
                    job,
                    storage,
                    result,
                    prefix=f"image_{image_index:03d}",
                    asset_uri=images[image_index - 1],
                    image_index=image_index,
                )
                image_result["sprint21_bootstrap"] = {
                    "used": True,
                    "status": "succeeded",
                    "iteration": iteration,
                    "reference_seed_images": event["reference_seed_images"],
                }
                _add_accepted_footprint(image_result, result)
                records.extend(image_records)
                records.append(_write_image_result_artifact(job, storage, image_result))
                _replace_image_result(per_image_results, image_index, image_result)
                new_seed = _bootstrap_seed_from_result(image_index, result)
                qualified_seeds.append(new_seed)
                iteration_recovered += 1
                recovered_total += 1
                event.update({"status": "succeeded", "patch_id": result.patch.patch_id})
            else:
                attempts = [attempt.to_json() for attempt in result.attempts]
                item["sprint21_bootstrap"] = {
                    "used": True,
                    "status": "failed",
                    "iteration": iteration,
                    "reason": result.reason,
                    "attempt_count": len(attempts),
                    "reference_seed_images": event["reference_seed_images"],
                }
                item["bootstrap_attempts"] = attempts
                records.append(_write_image_result_artifact(job, storage, item))
                event.update({"status": "failed", "reason": result.reason})
            events.append(event)
        if iteration_recovered == 0:
            break

    status = "completed" if recovered_total > 0 else "no_new_successes"
    report = {
        "enabled": True,
        "status": status,
        "recovered_total": recovered_total,
        "final_seed_count": len(qualified_seeds),
        "max_bootstrap_iterations": max_iterations,
        "min_seed_images": min_seed_images,
        "min_seed_confidence": min_seed_confidence,
        "max_reference_images_per_failed_image": max_refs,
        "accept_only_if_improves_confidence": bool(
            config_payload.get("accept_only_if_improves_confidence", True)
        ),
        "require_spatial_overlap": require_spatial_overlap,
        "events": events,
    }
    records.append(storage.write_json(job.job_id, "batch_bootstrap_report.json", report))
    if export_graph:
        records.append(_write_bootstrap_graph(job, storage, events, qualified_seeds))
    return report


def _replace_image_result(
    per_image_results: list[dict[str, Any]],
    image_index: int,
    replacement: dict[str, Any],
) -> None:
    for index, item in enumerate(per_image_results):
        if int(item.get("image_index") or 0) == image_index:
            per_image_results[index] = replacement
            return
    per_image_results.append(replacement)


def _write_bootstrap_graph(
    job: JobRecord,
    storage: LocalArtifactStorage,
    events: list[dict[str, object]],
    seeds: list[_BootstrapSeed],
) -> ArtifactRecord:
    seed_lookup = {seed.image_index: seed for seed in seeds}
    features: list[dict[str, object]] = []

    for event in events:
        target_index = _as_int(event.get("image_index"), 0)
        reference_seed_images = event.get("reference_seed_images")
        if not isinstance(reference_seed_images, list | tuple):
            continue

        for seed_index_value in reference_seed_images:
            seed_index = _as_int(seed_index_value, 0)
            if seed_index not in seed_lookup:
                continue

            seed = seed_lookup[seed_index]
            bounds = seed.patch.bounds
            cx = bounds.minx + bounds.width / 2.0
            cy = bounds.miny + bounds.height / 2.0

            features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [cx, cy]},
                    "properties": {
                        "seed_image_index": seed_index,
                        "target_image_index": target_index,
                        "iteration": event.get("iteration"),
                        "status": event.get("status"),
                        "patch_id": seed.patch.patch_id,
                    },
                }
            )

    return storage.write_json(
        job.job_id,
        "batch_bootstrap_graph.geojson",
        {"type": "FeatureCollection", "features": features},
    )


def _write_sprint21_diagnostic_reports(
    job: JobRecord,
    storage: LocalArtifactStorage,
    per_image_results: Iterable[dict[str, Any]],
) -> list[ArtifactRecord]:
    records: list[ArtifactRecord] = []
    for item in per_image_results:
        image_index = int(item.get("image_index") or 0)
        if image_index <= 0:
            continue
        image_dir = storage.job_dir(job.job_id) / f"image_{image_index:03d}"
        image_dir.mkdir(parents=True, exist_ok=True)
        attempts = [a for a in item.get("attempts", []) if isinstance(a, dict)]
        summary = {
            "image_index": image_index,
            "status": item.get("status"),
            "reason": item.get("reason"),
            "candidate_attempt_count": len(attempts),
            "best_success_attempts": _best_success_attempts(attempts),
            "best_failed_attempts": _best_failed_attempts(attempts),
            "rejected_by_reason": _rejected_by_reason(attempts),
            "diagnostic_questions": _sprint21_diagnostic_questions(),
        }
        summary_path = image_dir / "summary.json"
        summary_path.write_text(json_dumps(summary), encoding="utf-8")
        rankings_path = image_dir / "candidate_rankings.csv"
        rankings_path.write_text(_candidate_rankings_csv(attempts), encoding="utf-8")
        report_path = image_dir / "visual_report.html"
        report_path.write_text(_visual_report_html(summary, attempts), encoding="utf-8")
        rejected_dir = image_dir / "rejected_by_reason"
        rejected_dir.mkdir(exist_ok=True)
        for reason, rows in _group_attempts_by_reason(attempts).items():
            reason_path = rejected_dir / f"{_safe_output_stem(reason, fallback='unknown')}.json"
            reason_path.write_text(json_dumps(rows), encoding="utf-8")
        records.extend(
            (
                storage.record_existing(
                    job.job_id,
                    f"image_{image_index:03d}/summary.json",
                    "application/json",
                ),
                storage.record_existing(
                    job.job_id,
                    f"image_{image_index:03d}/candidate_rankings.csv",
                    "text/csv",
                ),
                storage.record_existing(
                    job.job_id,
                    f"image_{image_index:03d}/visual_report.html",
                    "text/html",
                ),
            )
        )
    return records


def json_dumps(payload: object) -> str:
    import json

    return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)


def _best_success_attempts(
    attempts: list[dict[str, object]],
    *,
    limit: int = 3,
) -> list[dict[str, object]]:
    accepted = [item for item in attempts if item.get("status") == "accepted"]
    return sorted(
        accepted,
        key=lambda item: (
            _as_float(item.get("inliers"), 0.0),
            _as_float(item.get("inlier_ratio"), 0.0),
            _as_float(item.get("score_visual"), 0.0),
        ),
        reverse=True,
    )[:limit]


def _rejected_by_reason(attempts: list[dict[str, object]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in attempts:
        if item.get("status") == "accepted":
            continue
        reason = str(item.get("reason") or "unknown")
        counts[reason] = counts.get(reason, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))


def _group_attempts_by_reason(
    attempts: list[dict[str, object]],
) -> dict[str, list[dict[str, object]]]:
    grouped: dict[str, list[dict[str, object]]] = {}
    for item in attempts:
        if item.get("status") == "accepted":
            continue
        reason = str(item.get("reason") or "unknown")[:80]
        grouped.setdefault(reason, []).append(item)
    return grouped


def _candidate_rankings_csv(attempts: list[dict[str, object]]) -> str:
    header = [
        "rank",
        "patch_id",
        "status",
        "reason",
        "raw_matches",
        "inliers",
        "inlier_ratio",
        "rmse_px",
        "p95_px",
        "score_visual",
        "preprocess_mode",
        "reference_context",
    ]
    lines = [",".join(header)]
    for item in attempts:
        row = [str(item.get(name, "") or "").replace(",", ";") for name in header]
        lines.append(",".join(row))
    return "\n".join(lines) + "\n"


def _visual_report_html(summary: dict[str, object], attempts: list[dict[str, object]]) -> str:
    rows = []
    for item in attempts[:200]:
        artifacts = item.get("diagnostic_artifacts")
        visual = ""
        if isinstance(artifacts, dict) and artifacts.get("visual_jpg"):
            visual = f"<code>{artifacts.get('visual_jpg')}</code>"
        rows.append(
            "<tr>"
            f"<td>{item.get('rank')}</td>"
            f"<td>{item.get('status')}</td>"
            f"<td>{item.get('patch_id')}</td>"
            f"<td>{item.get('raw_matches')}</td>"
            f"<td>{item.get('inliers')}</td>"
            f"<td>{item.get('inlier_ratio')}</td>"
            f"<td>{item.get('reason') or ''}</td>"
            f"<td>{visual}</td>"
            "</tr>"
        )
    return (
        "<!doctype html><meta charset='utf-8'><title>Sprint 21 diagnóstico</title>"
        "<style>body{font-family:system-ui,sans-serif;margin:24px}"
        "table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccc;"
        "padding:4px;font-size:12px}code{font-size:11px}</style>"
        f"<h1>Diagnóstico image_{summary.get('image_index'):03}</h1>"
        f"<pre>{json_dumps(summary)}</pre>"
        "<table><thead><tr><th>rank</th><th>status</th><th>patch</th>"
        "<th>raw</th><th>inliers</th><th>ratio</th><th>reason</th>"
        "<th>visual</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
    )


def _sprint21_diagnostic_questions() -> list[str]:
    return [
        "A AOI está errada ou só pouco precisa?",
        "O zoom está alto demais?",
        "O zoom está baixo demais?",
        "Há matches, mas poucos inliers?",
        "Os inliers estão concentrados em um canto?",
        "O candidato correto apareceu entre os melhores, mas foi rejeitado por threshold?",
        "O algoritmo está caindo em uma área visualmente parecida?",
        "A imagem antiga mudou demais para RootSIFT/SIFT tradicional?",
        "Preciso usar mosaico maior?",
        "Preciso tentar IA/local feature matching mais robusto?",
    ]

def _write_image_result_artifact(
    job: JobRecord,
    storage: LocalArtifactStorage,
    image_result: dict[str, Any],
) -> ArtifactRecord:
    image_index = int(image_result.get("image_index") or 0)
    return storage.write_json(
        job.job_id,
        f"image_{image_index:03d}_result.json",
        {
            "job_id": job.job_id,
            "image_index": image_index,
            "result": image_result,
        },
    )


def _write_accepted_footprints_gpkg(
    job: JobRecord,
    storage: LocalArtifactStorage,
    per_image_results: Iterable[dict[str, Any]],
) -> ArtifactRecord | None:
    features = [
        item
        for item in per_image_results
        if item.get("status") == "succeeded"
        and isinstance(item.get("accepted_footprint"), dict)
    ]
    if not features:
        return None

    try:
        import fiona  # type: ignore[import-untyped]
        from fiona.crs import CRS  # type: ignore[import-untyped]
    except ImportError:
        return storage.write_json(
            job.job_id,
            "accepted_footprints_report.json",
            {
                "job_id": job.job_id,
                "status": "gpkg_unavailable",
                "reason": "fiona_not_installed",
                "features": features,
            },
        )

    path = storage.job_dir(job.job_id) / "accepted_footprints.gpkg"
    path.parent.mkdir(parents=True, exist_ok=True)
    schema = {
        "geometry": "Polygon",
        "properties": {
            "image_index": "int",
            "status": "str",
            "patch_id": "str",
            "source_id": "str",
            "zoom": "int",
            "matches": "int",
            "score": "float",
        },
    }
    with fiona.open(
        path,
        "w",
        driver="GPKG",
        layer="accepted_footprints",
        schema=schema,
        crs=CRS.from_epsg(3857),
    ) as layer:
        for item in features:
            footprint = cast(dict[str, Any], item["accepted_footprint"])
            bbox = cast(list[float], footprint["bbox_epsg3857"])
            minx, miny, maxx, maxy = [float(value) for value in bbox]
            layer.write(
                {
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[
                            (minx, miny),
                            (maxx, miny),
                            (maxx, maxy),
                            (minx, maxy),
                            (minx, miny),
                        ]],
                    },
                    "properties": {
                        "image_index": int(item.get("image_index") or 0),
                        "status": str(item.get("status") or ""),
                        "patch_id": str(footprint.get("patch_id") or ""),
                        "source_id": str(footprint.get("source_id") or ""),
                        "zoom": int(footprint.get("zoom") or 0),
                        "matches": int(item.get("real_matches_count") or 0),
                        "score": float(item.get("candidate_score_visual") or 0.0),
                    },
                }
            )
    return storage.record_existing(
        job.job_id,
        "accepted_footprints.gpkg",
        "application/geopackage+sqlite3",
    )



def _write_auto_aoi_final_artifacts(
    job: JobRecord,
    storage: LocalArtifactStorage,
    *,
    enabled: bool,
    policy: dict[str, object],
    summary: dict[str, object],
    per_image_results: list[dict[str, Any]],
) -> list[ArtifactRecord]:
    if not enabled:
        return []

    mode_value = policy.get("mode")
    mode = str(mode_value) if mode_value is not None else None
    report = build_auto_aoi_final_report(
        job_id=job.job_id,
        enabled=enabled,
        mode=mode,
        policy=policy,
        summary=summary,
        per_image_results=per_image_results,
    )
    records: list[ArtifactRecord] = [
        storage.write_json(job.job_id, "auto_aoi_report.json", report)
    ]

    if auto_aoi_final_geojson_feature_count(per_image_results) > 0:
        geojson_payload = build_auto_aoi_final_geojson(per_image_results)
        records.append(
            storage.write_text(
                job.job_id,
                "auto_image_aois.geojson",
                json_dumps(geojson_payload),
                "application/geo+json",
            )
        )
        gpkg_path = storage.job_dir(job.job_id) / "auto_image_aois.gpkg"
        write_auto_aoi_final_gpkg(gpkg_path, per_image_results)
        records.append(
            storage.record_existing(
                job.job_id,
                "auto_image_aois.gpkg",
                "application/geopackage+sqlite3",
            )
        )

    if auto_aoi_attempt_feature_count(per_image_results) > 0:
        attempts_gpkg_path = storage.job_dir(job.job_id) / "auto_image_aoi_attempts.gpkg"
        write_auto_aoi_attempts_gpkg(attempts_gpkg_path, per_image_results)
        records.append(
            storage.record_existing(
                job.job_id,
                "auto_image_aoi_attempts.gpkg",
                "application/geopackage+sqlite3",
            )
        )

    return records


def _neighbor_patch_ids_from_approved(approved_patch_ids: Iterable[str]) -> tuple[str, ...]:
    pattern = re.compile(r"^(?P<prefix>.*-z(?P<z>\d+)-x)(?P<x>\d+)(-y)(?P<y>\d+)$")
    values: list[str] = []
    for patch_id in approved_patch_ids:
        match = pattern.match(patch_id)
        if match is None:
            values.append(patch_id)
            continue
        x = int(match.group("x"))
        y = int(match.group("y"))
        prefix = match.group("prefix")
        separator = match.group(4)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                nx = x + dx
                ny = y + dy
                if nx < 0 or ny < 0:
                    continue
                values.append(f"{prefix}{nx}{separator}{ny}")
    return tuple(dict.fromkeys(values))


def _best_failed_attempts(
    attempts: list[dict[str, object]],
    *,
    limit: int = 3,
) -> list[dict[str, object]]:
    """Resume as melhores tentativas rejeitadas para diagnóstico operacional.

    A ordenação privilegia tentativas que chegaram mais perto de uma homografia
    aceitável: mais inliers, maior razão de inliers, mais matches brutos, menor
    RMSE e melhor score visual. O relatório completo de tentativas continua
    preservado em ``attempts``.
    """

    def numeric(value: object, default: float = 0.0) -> float:
        if isinstance(value, bool):
            return default
        if isinstance(value, (int, float)):
            return float(value)
        return default

    def sort_key(item: dict[str, object]) -> tuple[float, float, float, float, float]:
        rmse = numeric(item.get("rmse_px"), 1_000_000.0)
        return (
            numeric(item.get("inliers")),
            numeric(item.get("inlier_ratio")),
            numeric(item.get("raw_matches")),
            -rmse,
            numeric(item.get("score_visual")),
        )

    failed_attempts = [
        item for item in attempts if item.get("status") != "accepted"
    ]
    ranked = sorted(
        failed_attempts,
        key=sort_key,
        reverse=True,
    )[:limit]
    summary: list[dict[str, object]] = []
    for item in ranked:
        summary.append(
            {
                "patch_id": item.get("patch_id"),
                "rank": item.get("rank"),
                "score_visual": item.get("score_visual"),
                "status": item.get("status"),
                "reason": item.get("reason"),
                "raw_matches": item.get("raw_matches", 0),
                "inliers": item.get("inliers", 0),
                "inlier_ratio": item.get("inlier_ratio", 0.0),
                "rmse_px": item.get("rmse_px"),
                "p95_px": item.get("p95_px"),
                "verifier_reasons": item.get("verifier_reasons", []),
                "preprocess_mode": item.get("preprocess_mode"),
                "reference_context": item.get("reference_context"),
                "source_feature_count": item.get("source_feature_count", 0),
                "reference_feature_count": item.get("reference_feature_count", 0),
                "diagnostic_interpretation": _attempt_diagnostic_interpretation(item),
            }
        )
    return summary


def _attempt_diagnostic_interpretation(item: dict[str, object]) -> str:
    verifier_reasons_value = item.get("verifier_reasons")
    if isinstance(verifier_reasons_value, list | tuple):
        verifier_reasons = " ".join(str(value) for value in verifier_reasons_value)
    else:
        verifier_reasons = str(verifier_reasons_value or "")

    reason = f"{item.get('reason') or ''} {verifier_reasons}"
    raw_matches = _as_int(item.get("raw_matches"), 0)
    inliers = _as_int(item.get("inliers"), 0)

    if "high_leave_one_out_rmse" in reason:
        return (
            "Houve inliers, mas a transformação ficou instável; "
            "refine AOI ou teste mais candidatos."
        )
    if "too_few_inliers" in reason:
        return (
            "O candidato teve matches, mas poucos inliers; "
            "tente AOI menor, strict ou preprocessamentos adicionais."
        )
    if "too_few_matches" in reason or raw_matches < 8:
        return (
            "Poucos matches brutos; a referência pode estar fora da região "
            "ou visualmente muito diferente."
        )
    if "implausible" in reason or "excessive" in reason:
        return (
            "A homografia estimada foi geometricamente implausível; "
            "provável falso candidato."
        )
    if inliers > 0:
        return "Candidato parcialmente promissor, mas rejeitado pelo verificador forte."
    return "Tentativa rejeitada antes de produzir geometria confiável."


def _diagnostic_hint(reason: str, attempts: list[dict[str, object]]) -> str:
    reasons = ";".join(str(item.get("reason") or "") for item in attempts)
    if "too_few_matches" in reasons:
        return (
            "Poucos matches ou candidatos instáveis. Para imagens históricas, tente AOI menor, "
            "max_candidates maior, retry automático, zoom menor ou mosaico maior; zoom mais alto "
            "nem sempre melhora."
        )
    if "too_few_inliers" in reasons:
        return (
            "Matches insuficientes após RANSAC. Tente AOI mais precisa, busca ampliada "
            "por candidatos, mosaico 5x5/7x7 ou revisão manual de candidatos needs_review."
        )
    if "no_candidate_patches" in reason:
        return (
            "Nenhum patch candidato foi obtido. Verifique AOI, zoom, "
            "max_tiles e fonte de referência."
        )
    return "Nenhum candidato passou no verificador forte; não foi gerado COG sintético."


def _with_progress(
    job: JobRecord,
    *,
    total_images: int,
    current_image_index: int,
    current_asset_uri: str,
    phase: str,
    message: str,
    subprogress: dict[str, object] | None = None,
) -> JobRecord:
    total = max(total_images, 1)
    within_image = _as_float((subprogress or {}).get("image_fraction"), 0.05)
    within_image = max(0.0, min(0.95, within_image))
    percent = round(((current_image_index - 1 + within_image) / total) * 100.0, 2)
    result_payload = dict(job.result_payload or {})
    progress: dict[str, object] = {
        "phase": phase,
        "current_image_index": current_image_index,
        "total_images": total_images,
        "current_asset_uri": current_asset_uri,
        "percent_complete": percent,
    }
    if subprogress:
        progress.update(subprogress)
    result_payload["progress"] = progress
    return job.with_status(
        JobStatus.RUNNING,
        result_payload=result_payload,
        event=JobEvent(
            phase="georeference_progress",
            status="running",
            message=message,
            metadata=result_payload["progress"],
        ),
    )



def _job_cancel_requested(job_id: str, repository: JobRepository | None) -> bool:
    if repository is None:
        return False
    try:
        return repository.get(job_id).status == JobStatus.CANCEL_REQUESTED
    except JobNotFoundError:
        return False


def _cancel_real_reference_job(
    original_job: JobRecord,
    storage: LocalArtifactStorage,
    current_job: JobRecord,
) -> JobRecord:
    report = storage.write_json(
        original_job.job_id,
        "job_report.json",
        {
            "job_id": original_job.job_id,
            "status": JobStatus.CANCELED.value,
            "result": {
                "message": "Job cancelado durante o georreferenciamento.",
                "artifact_origin": "canceled_before_completion",
                "progress": (current_job.result_payload or {}).get("progress"),
            },
        },
    )
    return current_job.with_artifact(
        report,
        event=JobEvent(
            phase="artifact",
            status="succeeded",
            message="Relatório de cancelamento gravado.",
            metadata={"artifact": report.name},
        ),
    ).with_status(
        JobStatus.CANCELED,
        error_message="Job cancelado pelo usuário.",
        event=JobEvent(
            phase="worker_finish",
            status="canceled",
            message="Worker interrompeu o job após solicitação de cancelamento.",
        ),
    )


def _progress_fraction(payload: dict[str, object]) -> float:
    attempt_index = _as_int(payload.get("attempt_index"), 0)
    total = _as_int(payload.get("estimated_attempts_total"), 1)
    if total <= 0:
        return 0.05
    return max(0.05, min(0.95, attempt_index / total))



def _safe_repository_save(
    repository: JobRepository | None,
    job: JobRecord,
    *,
    attempts: int = 4,
) -> bool:
    """Salva progresso sem transformar lock transitório do JSON em falha de imagem.

    O backend JSON usa replace atômico com arquivo temporário único, mas no Windows
    leituras simultâneas da API/UI podem provocar PermissionError transitório. Para
    progresso, perder uma atualização intermediária é melhor do que abortar o matching.
    """
    if repository is None:
        return True
    try:
        if repository.get(job.job_id).status == JobStatus.CANCEL_REQUESTED:
            return False
    except JobNotFoundError:
        return False
    for attempt in range(attempts):
        try:
            repository.save(job)
            return True
        except OSError:
            sleep(0.05 * (attempt + 1))
    return False


def _job_progress_callback(
    job_id: str,
    repository: JobRepository | None,
    *,
    current_job_getter: Callable[[], JobRecord],
    current_job_setter: Callable[[JobRecord], None],
    total_images: int,
    current_image_index: int,
    current_asset_uri: str,
    phase: str,
) -> Callable[[dict[str, object]], None]:
    def callback(payload: dict[str, object]) -> None:
        if repository is None:
            return
        if _job_cancel_requested(job_id, repository):
            raise _JobCanceled
        subprogress = dict(payload)
        subprogress["image_fraction"] = _progress_fraction(payload)
        updated = _with_progress(
            current_job_getter(),
            total_images=total_images,
            current_image_index=current_image_index,
            current_asset_uri=current_asset_uri,
            phase=phase,
            message=(
                f"{phase}: imagem {current_image_index}/{total_images}, "
                f"tentativa {payload.get('attempt_index', '?')}/"
                f"{payload.get('estimated_attempts_total', '?')}."
            ),
            subprogress=subprogress,
        )
        current_job_setter(updated)
        saved = _safe_repository_save(repository, updated)
        if not saved and _job_cancel_requested(job_id, repository):
            raise _JobCanceled

    return callback


def _effective_reference_report(reference: RealReferenceJobInput) -> dict[str, object]:
    report: dict[str, object] = {
        "source_id": reference.source_id,
        "kind": reference.kind.value,
        "provider": reference.provider,
        "zoom": reference.zoom,
        "max_tiles": reference.max_tiles,
        "bounds": [
            reference.bounds.minx,
            reference.bounds.miny,
            reference.bounds.maxx,
            reference.bounds.maxy,
        ],
        "bounds_crs": reference.bounds.crs,
        "uses_mbtiles": reference.mbtiles_path is not None,
    }
    if reference.mbtiles_path is not None:
        report["mbtiles_path"] = str(reference.mbtiles_path)
    else:
        report["url_template"] = reference.url_template
    return report


def _effective_reference_from_payload(request_payload: dict[str, Any]) -> dict[str, object]:
    try:
        return _effective_reference_report(_real_reference_input_from_payload(request_payload))
    except Exception as exc:
        return {"error": str(exc)}


def _candidate_config_from_payload(
    request_payload: dict[str, Any],
    reference: RealReferenceJobInput,
) -> CandidateGeoreferenceConfig:
    config_payload = _payload_dict(request_payload.get("config"))
    mode = str(config_payload.get("mode") or "balanced").lower()
    synthetic_sprint16b = _is_synthetic_sprint16b_job(request_payload)

    synthetic_preprocess_modes: tuple[PreprocessMode, ...] = ("gray",)
    default_mosaic_retry_radii: tuple[int, ...]
    default_preprocess_modes: tuple[PreprocessMode, ...]

    if mode == "fast":
        default_max_candidates = 3
        default_max_match_dimension = 1000
        default_mosaic_radius = 0
        default_zoom_window = 0
        default_flann_checks = 32
        default_strict_validation = False
        default_mosaic_retry_radii = (0,)
        default_preprocess_modes = ("gray",)
        default_max_runtime_seconds = 60.0
        default_max_attempts = 16
        default_max_classical_attempts = 16
        default_adaptive_attempt_budget = True
    elif mode == "strict":
        default_max_candidates = 8
        default_max_match_dimension = 1600
        default_mosaic_radius = 1
        default_zoom_window = 1
        default_flann_checks = 80
        default_strict_validation = True
        default_mosaic_retry_radii = (0, 1, 2)
        default_preprocess_modes = ("gray", "gray_clahe_edges")
        default_max_runtime_seconds = 240.0
        default_max_attempts = 72
        default_max_classical_attempts = 64
        default_adaptive_attempt_budget = True
    elif mode == "diagnostic":
        default_max_candidates = 12
        default_max_match_dimension = 1800
        default_mosaic_radius = 1
        default_zoom_window = 1
        default_flann_checks = 96
        default_strict_validation = True
        default_mosaic_retry_radii = (0, 1, 2, 3)
        default_preprocess_modes = ("gray", "gray_clahe", "gray_edges", "gray_clahe_edges")
        default_max_runtime_seconds = 600.0
        default_max_attempts = 192
        default_max_classical_attempts = 160
        default_adaptive_attempt_budget = False
    elif mode == "bootstrap_intralote":
        default_max_candidates = 6
        default_max_match_dimension = 1600
        default_mosaic_radius = 1
        default_zoom_window = 1
        default_flann_checks = 80
        default_strict_validation = True
        default_mosaic_retry_radii = (0, 1, 2)
        default_preprocess_modes = ("gray", "gray_clahe_edges")
        default_max_runtime_seconds = 240.0
        default_max_attempts = 80
        default_max_classical_attempts = 64
        default_adaptive_attempt_budget = True
    else:
        default_max_candidates = 4
        default_max_match_dimension = 1400
        default_mosaic_radius = 1
        default_zoom_window = 0
        default_flann_checks = 48
        default_strict_validation = True
        default_mosaic_retry_radii = (0, 1)
        default_preprocess_modes = ("gray",)
        default_max_runtime_seconds = 120.0
        default_max_attempts = 40
        default_max_classical_attempts = 32
        default_adaptive_attempt_budget = True

    default_max_candidates = _adaptive_default_max_candidates(
        default_max_candidates,
        mode=mode,
        config_payload=config_payload,
        reference=reference,
        image_count=len(_image_asset_uris(request_payload)) if not synthetic_sprint16b else 1,
    )

    return CandidateGeoreferenceConfig(
        max_candidates=_as_int(
            config_payload.get("max_candidates"),
            default_max_candidates,
        ),
        min_visual_score=_as_float(config_payload.get("min_visual_score"), 0.0),
        max_tiles=reference.max_tiles,
        zoom=reference.zoom,
        strict_validation=(
            False
            if synthetic_sprint16b
            else bool(config_payload.get("strict_validation", default_strict_validation))
        ),
        mosaic_radius=(
            0
            if synthetic_sprint16b
            else _as_int(config_payload.get("mosaic_radius"), default_mosaic_radius)
        ),
        mosaic_retry_radii=(
            (0,)
            if synthetic_sprint16b
            else _mosaic_retry_radii_from_payload(
                config_payload.get("mosaic_retry_radii"),
                default_mosaic_retry_radii,
            )
        ),
        preprocess_modes=(
            synthetic_preprocess_modes
            if synthetic_sprint16b
            else normalize_preprocess_modes(
                config_payload.get("preprocess_modes"),
                default_preprocess_modes,
            )
        ),
        zoom_window=(
            0
            if synthetic_sprint16b
            else _as_int(config_payload.get("zoom_window"), default_zoom_window)
        ),
        max_match_dimension=_as_int(
            config_payload.get("max_match_dimension"),
            default_max_match_dimension,
        ),
        flann_checks=_as_int(
            config_payload.get("flann_checks"),
            default_flann_checks,
        ),
        preserve_source_resolution=bool(
            config_payload.get("preserve_source_resolution", True)
        ),
        max_output_dimension=_as_int(
            config_payload.get("max_output_dimension"),
            8192,
        ),
        output_padding_px=_as_int(
            config_payload.get("output_padding_px"),
            4,
        ),
        crop_output_to_valid_data=bool(
            config_payload.get("crop_output_to_valid_data", True)
        ),
        debug_reference_contexts=bool(
            config_payload.get("debug_reference_contexts", True)
        ),
        diagnostic_artifacts=bool(
            config_payload.get(
                "diagnostic_artifacts",
                mode in {"diagnostic", "bootstrap_intralote"},
            )
        ),
        diagnostic_max_drawn_matches=_as_int(
            config_payload.get("diagnostic_max_drawn_matches"),
            120 if mode == "diagnostic" else 80,
        ),
        processing_mode=mode,
        ai_matching=parse_ai_matching_config(config_payload, processing_mode=mode),
        max_runtime_seconds=_optional_positive_float(
            config_payload.get("max_seconds_per_image"),
            default_max_runtime_seconds,
        ),
        max_attempts_per_image=_optional_positive_int(
            config_payload.get("max_attempts_per_image"),
            default_max_attempts,
        ),
        max_classical_attempts_per_image=_optional_positive_int(
            config_payload.get("max_classical_attempts_per_image"),
            default_max_classical_attempts,
        ),
        adaptive_attempt_budget=bool(
            config_payload.get("adaptive_attempt_budget", default_adaptive_attempt_budget)
        ),
        adaptive_min_raw_matches=_as_int(
            config_payload.get("near_miss_min_raw_matches"), 15
        ),
        adaptive_min_inliers=_as_int(config_payload.get("near_miss_min_inliers"), 5),
        adaptive_min_inlier_ratio=_as_float(
            config_payload.get("near_miss_min_inlier_ratio"), 0.35
        ),
        adaptive_max_rmse_px=_as_float(config_payload.get("near_miss_max_rmse_px"), 4.0),
        preferred_patch_ids=_preferred_patch_ids_from_payload(
            config_payload.get("preferred_patch_ids")
        ),
    )


def _aoi_area_km2(reference: RealReferenceJobInput) -> float:
    bounds = bounds_to_epsg3857(reference.bounds)
    return max(0.0, bounds.width * bounds.height / 1_000_000.0)


def _adaptive_default_max_candidates(
    default: int,
    *,
    mode: str,
    config_payload: dict[str, object],
    reference: RealReferenceJobInput,
    image_count: int,
) -> int:
    if "max_candidates" in config_payload:
        return default
    if mode in {"fast", "balanced"}:
        return default

    area_km2 = _aoi_area_km2(reference)
    adapted = default

    # Área maior desloca candidatos corretos para fora do top-N. A escala abaixo
    # mantém AOIs pequenas rápidas e aumenta gradualmente a busca em AOIs amplas.
    if area_km2 >= 10_000:
        adapted = max(adapted, 20 if mode != "strict" else 30)
    elif area_km2 >= 5_000:
        adapted = max(adapted, 16 if mode != "strict" else 24)
    elif area_km2 >= 2_000:
        adapted = max(adapted, 12 if mode != "strict" else 18)
    elif area_km2 >= 750:
        adapted = max(adapted, 8 if mode != "strict" else 12)

    if image_count >= 10:
        adapted += 5
    elif image_count >= 4:
        adapted += 3

    return min(max(1, reference.max_tiles), adapted)


def _adaptive_max_candidates_reason(
    config: CandidateGeoreferenceConfig,
    reference: RealReferenceJobInput,
    request_payload: dict[str, Any],
) -> str | None:
    explicit_config = _payload_dict(request_payload.get("config"))
    if "max_candidates" in explicit_config:
        return "explicit_config_max_candidates"
    area_km2 = _aoi_area_km2(reference)
    image_count = len(_image_asset_uris(request_payload))
    if config.processing_mode in {"fast", "balanced"}:
        return None
    if area_km2 < 750 and image_count < 4:
        return None
    area_bucket = (
        ">=10000_km2"
        if area_km2 >= 10_000
        else ">=5000_km2"
        if area_km2 >= 5_000
        else ">=2000_km2"
        if area_km2 >= 2_000
        else ">=750_km2"
        if area_km2 >= 750
        else "<750_km2"
    )
    return (
        f"area_bucket={area_bucket};image_count={image_count};"
        f"effective_max_candidates={config.max_candidates}"
    )


def _retry_config_for_failed_image(
    config: CandidateGeoreferenceConfig,
    reference: RealReferenceJobInput,
    request_payload: dict[str, Any],
    *,
    approved_patch_ids: tuple[str, ...] = (),
) -> CandidateGeoreferenceConfig:
    config_payload = _payload_dict(request_payload.get("config"))
    mode = str(config_payload.get("mode") or "balanced").lower()
    retry_floor = 8
    if mode in {"strict", "diagnostic"}:
        retry_floor = 12
    retry_max = _as_int(
        config_payload.get("retry_max_candidates"),
        max(config.max_candidates, retry_floor),
    )
    retry_max = min(max(1, reference.max_tiles), retry_max)
    retry_mode_default: tuple[PreprocessMode, ...] = (
        ("gray", "gray_clahe_edges")
        if mode in {"strict", "diagnostic"}
        else ("gray",)
    )
    retry_radii_default = (0, 1, 2) if mode in {"strict", "diagnostic"} else (0, 1)
    retry_modes = normalize_preprocess_modes(
        config_payload.get("retry_preprocess_modes"),
        retry_mode_default,
    )
    retry_radii = _mosaic_retry_radii_from_payload(
        config_payload.get("retry_mosaic_retry_radii"),
        retry_radii_default,
    )
    retry_runtime_default = 120.0 if mode in {"strict", "diagnostic"} else 60.0
    retry_attempt_budget = _optional_positive_int(
        config_payload.get("max_retry_attempts_per_image"),
        16 if mode in {"strict", "diagnostic"} else 8,
    )
    approved_neighbors = _neighbor_patch_ids_from_approved(approved_patch_ids)
    preferred_patch_ids = tuple(dict.fromkeys((*approved_neighbors, *config.preferred_patch_ids)))
    return replace(
        config,
        max_candidates=max(config.max_candidates, retry_max),
        max_match_dimension=max(config.max_match_dimension, 1800),
        flann_checks=max(config.flann_checks, 80),
        mosaic_retry_radii=retry_radii,
        preprocess_modes=retry_modes,
        preferred_patch_ids=preferred_patch_ids,
        max_runtime_seconds=_optional_positive_float(
            config_payload.get("max_seconds_per_retry"),
            retry_runtime_default,
        ),
        max_attempts_per_image=retry_attempt_budget,
        max_classical_attempts_per_image=retry_attempt_budget,
        adaptive_attempt_budget=True,
    )


def _should_retry_failed_image(
    config: CandidateGeoreferenceConfig,
    retry_config: CandidateGeoreferenceConfig,
    *,
    attempts: Iterable[object] | None = None,
    config_payload: dict[str, object] | None = None,
) -> bool:
    changed = (
        retry_config.max_candidates > config.max_candidates
        or retry_config.mosaic_retry_radii != config.mosaic_retry_radii
        or retry_config.preprocess_modes != config.preprocess_modes
        or retry_config.max_match_dimension > config.max_match_dimension
        or retry_config.flann_checks > config.flann_checks
    )
    if not changed:
        return False

    payload = config_payload or {}
    if bool(payload.get("enable_failed_image_retry", False)):
        return True if payload.get("retry_only_if_near_miss") is False else _has_near_miss(attempts)

    # Default operacional: retry amplo só roda para near-miss. Falhas duras
    # como no_descriptors, low_visual_score e too_few_matches não devem acionar
    # variações caras que raramente aumentam a assertividade.
    return _has_near_miss(attempts)


def _has_near_miss(attempts: Iterable[object] | None) -> bool:
    if attempts is None:
        return False
    for attempt in attempts:
        item = attempt.to_json() if hasattr(attempt, "to_json") else attempt
        if not isinstance(item, Mapping):
            continue
        status = str(item.get("status") or "")
        verifier_status = str(item.get("verifier_status") or "")
        if status == "needs_review" or verifier_status == "needs_review":
            return True
        if _as_int(item.get("raw_matches"), 0) >= 15:
            return True
        if _as_int(item.get("inliers"), 0) >= 5:
            return True
        if _as_float(item.get("inlier_ratio"), 0.0) >= 0.35:
            return True
        rmse = item.get("rmse_px")
        if rmse is not None and _as_float(rmse, 9999.0) <= 4.0:
            return _as_int(item.get("raw_matches"), 0) >= 8 or _as_int(item.get("inliers"), 0) >= 3
    return False


def _result_has_near_miss(result: CandidateGeoreferenceResult) -> bool:
    return _has_near_miss(result.attempts)


def _ai_config_for_payload(request_payload: dict[str, Any]) -> AIMatchingConfig:
    config_payload = _payload_dict(request_payload.get("config"))
    mode = str(config_payload.get("mode") or "balanced").lower()
    return parse_ai_matching_config(config_payload, processing_mode=mode)


def _maybe_add_sprint22_ai_summary(
    result_payload: dict[str, Any],
    ai_config: AIMatchingConfig,
    attempts: Iterable[object],
) -> None:
    ai_attempts = [
        attempt
        for attempt in attempts
        if isinstance(attempt, dict) and attempt.get("matcher_family") == "ai"
    ]
    if not ai_config.requested and not ai_attempts:
        return
    matchers_requested = list(ai_config.matchers)
    registry = build_default_ai_registry(ai_config)
    registered_matchers = list(registry.names())
    available_names = set(registry.available_names())
    matchers_available = [matcher for matcher in matchers_requested if matcher in available_names]
    result_payload["sprint22_ai"] = {
        "enabled": ai_config.enabled,
        "policy": ai_config.policy,
        "matchers_requested": matchers_requested,
        "matchers_registered": registered_matchers,
        "matchers_available": matchers_available,
        "attempt_count": len(ai_attempts),
        "accepted_count": sum(1 for attempt in ai_attempts if attempt.get("status") == "accepted"),
        "unavailable_count": sum(
            1
            for attempt in ai_attempts
            if attempt.get("ai_status") == "ai_unavailable"
            or attempt.get("reason") == "ai_unavailable"
        ),
        "diagnostic_only_count": sum(
            1 for attempt in ai_attempts if attempt.get("reason") == "ai_diagnostic_only"
        ),
        "warnings": list(ai_config.warnings),
        "requested_but_not_executed": ai_config.requested and len(ai_attempts) == 0,
        "not_executed_reason": _ai_not_executed_reason(ai_config, ai_attempts),
        "min_classical_score_visual": ai_config.min_classical_score_visual,
        "acceptance_requires_strong_verifier": ai_config.acceptance_requires_strong_verifier,
    }

    lightglue_attempts = [
        attempt for attempt in ai_attempts if attempt.get("matcher_name") == "lightglue"
    ]
    if "lightglue" in matchers_requested or lightglue_attempts:
        result_payload["sprint23_lightglue"] = {
            "requested": "lightglue" in matchers_requested,
            "registered": "lightglue" in registered_matchers,
            "available": "lightglue" in available_names,
            "extractor": ai_config.lightglue_extractor,
            "max_keypoints": ai_config.lightglue_max_keypoints,
            "filter_threshold": ai_config.lightglue_filter_threshold,
            "attempt_count": len(lightglue_attempts),
            "unavailable_count": sum(
                1
                for attempt in lightglue_attempts
                if attempt.get("ai_status") == "ai_unavailable"
                or attempt.get("reason") == "ai_unavailable"
            ),
        }

    efficientloftr_attempts = [
        attempt for attempt in ai_attempts if attempt.get("matcher_name") == "efficientloftr"
    ]
    if "efficientloftr" in matchers_requested or efficientloftr_attempts:
        result_payload["sprint24_efficientloftr"] = {
            "requested": "efficientloftr" in matchers_requested,
            "registered": "efficientloftr" in registered_matchers,
            "available": "efficientloftr" in available_names,
            "weights_path": ai_config.efficientloftr_weights_path,
            "max_image_side": ai_config.efficientloftr_max_image_side,
            "max_matches": ai_config.efficientloftr_max_matches,
            "confidence_threshold": ai_config.efficientloftr_confidence_threshold,
            "spatial_nms_px": ai_config.efficientloftr_spatial_nms_px,
            "attempt_count": len(efficientloftr_attempts),
            "runtime_failed_count": sum(
                1
                for attempt in efficientloftr_attempts
                if attempt.get("ai_status") == "failed" or attempt.get("reason") == "ai_failed"
            ),
            "runtime_errors": [
                str(attempt.get("ai_error_message"))
                for attempt in efficientloftr_attempts
                if attempt.get("ai_error_message")
            ][:5],
            "unavailable_count": sum(
                1
                for attempt in efficientloftr_attempts
                if attempt.get("ai_status") == "ai_unavailable"
                or attempt.get("reason") == "ai_unavailable"
            ),
        }

    matchanything_attempts = [
        attempt for attempt in ai_attempts if attempt.get("matcher_name") == "matchanything"
    ]
    if "matchanything" in matchers_requested or matchanything_attempts:
        result_payload["sprint25_matchanything"] = {
            "requested": "matchanything" in matchers_requested,
            "registered": "matchanything" in registered_matchers,
            "available": "matchanything" in available_names,
            "weights_path": ai_config.matchanything_weights_path,
            "experimental": ai_config.matchanything_experimental,
            "auto_accept_allowed": ai_config.matchanything_allow_auto_accept,
            "attempt_count": len(matchanything_attempts),
            "needs_review_count": sum(
                1 for attempt in matchanything_attempts if attempt.get("status") == "needs_review"
            ),
            "unavailable_count": sum(
                1
                for attempt in matchanything_attempts
                if attempt.get("ai_status") == "ai_unavailable"
                or attempt.get("reason") == "ai_unavailable"
            ),
            "comparison_report_generated": any(
                isinstance(attempt.get("diagnostic_artifacts"), dict)
                and "ai_comparison_report_json" in attempt.get("diagnostic_artifacts", {})
                for attempt in matchanything_attempts
            ),
        }




def _ai_not_executed_reason(
    ai_config: AIMatchingConfig,
    ai_attempts: list[dict[str, Any]],
) -> str | None:
    if ai_attempts or not ai_config.requested:
        return None
    if not ai_config.enabled or ai_config.policy == "off":
        return "ai_requested_but_effective_policy_off"
    if ai_config.min_classical_score_visual > 0.0:
        return (
            "ai_requested_but_no_candidate_met_min_classical_score_visual_"
            f"{ai_config.min_classical_score_visual}"
        )
    return "ai_requested_but_no_classical_attempt_matched_run_after_reasons"

def _candidate_config_report(
    config: CandidateGeoreferenceConfig,
    reference: RealReferenceJobInput,
    request_payload: dict[str, Any],
) -> dict[str, object]:
    explicit_config = _payload_dict(request_payload.get("config"))
    return {
        "max_candidates": config.max_candidates,
        "max_tiles": config.max_tiles,
        "zoom": config.zoom,
        "zoom_window": config.zoom_window,
        "mosaic_retry_radii": list(config.mosaic_retry_radii),
        "preprocess_modes": list(config.preprocess_modes),
        "max_match_dimension": config.max_match_dimension,
        "flann_checks": config.flann_checks,
        "strict_validation": config.strict_validation,
        "aoi_area_km2_epsg3857": round(_aoi_area_km2(reference), 6),
        "adaptive_max_candidates_applied": "max_candidates" not in explicit_config,
        "adaptive_max_candidates_reason": _adaptive_max_candidates_reason(
            config, reference, request_payload
        ),
        "preferred_patch_ids": list(config.preferred_patch_ids),
        "max_runtime_seconds": config.max_runtime_seconds,
        "max_attempts_per_image": config.max_attempts_per_image,
        "max_classical_attempts_per_image": config.max_classical_attempts_per_image,
        "adaptive_attempt_budget": config.adaptive_attempt_budget,
        "near_miss_escalation": {
            "enabled": config.adaptive_attempt_budget,
            "min_raw_matches": config.adaptive_min_raw_matches,
            "min_inliers": config.adaptive_min_inliers,
            "min_inlier_ratio": config.adaptive_min_inlier_ratio,
            "max_rmse_px": config.adaptive_max_rmse_px,
            "extra_mosaic_retry_radii": [2]
            if config.processing_mode == "balanced"
            and config.adaptive_attempt_budget
            else [],
        },
        "sprint22_ai": config.ai_matching.to_json(),
    }


def _preferred_patch_ids_from_payload(value: object) -> tuple[str, ...]:
    if isinstance(value, str):
        raw_values = [part.strip() for part in value.split(",")]
    elif isinstance(value, list | tuple):
        raw_values = [str(item).strip() for item in value]
    else:
        raw_values = []
    preferred: list[str] = []
    for patch_id in raw_values:
        if patch_id and patch_id not in preferred:
            preferred.append(patch_id)
    return tuple(preferred)


def _mosaic_retry_radii_from_payload(value: object, default: tuple[int, ...]) -> tuple[int, ...]:
    if isinstance(value, str):
        raw_values = [part.strip() for part in value.split(",")]
    elif isinstance(value, list | tuple):
        raw_values = [str(item).strip() for item in value]
    else:
        raw_values = []
    radii: list[int] = []
    for raw in raw_values:
        try:
            radius = max(0, min(3, int(raw)))
        except ValueError:
            continue
        if radius not in radii:
            radii.append(radius)
    return tuple(radii) or default


def _is_synthetic_sprint16b_job(request_payload: dict[str, Any]) -> bool:
    images = request_payload.get("images")
    reference = request_payload.get("reference")
    first_image = ""
    if isinstance(images, list | tuple) and images:
        first_image = str(images[0])

    reference_payload = dict(reference) if isinstance(reference, dict) else {}
    uri = str(reference_payload.get("uri") or "")
    url_template = str(reference_payload.get("url_template") or "")

    return bool(
        first_image.startswith("asset://synthetic-sprint16b")
        and (uri.startswith("mock://") or url_template.startswith("mock://"))
        and request_allows_synthetic_demo(request_payload)
    )


def _load_first_source_image(request_payload: dict[str, Any]) -> NDArray[np.uint8]:
    images = _image_asset_uris(request_payload)
    return _load_source_image_for_asset(images[0], request_payload)


def _image_asset_uris(request_payload: dict[str, Any]) -> tuple[str, ...]:
    images = request_payload.get("images")
    if not isinstance(images, list | tuple) or not images:
        raise ValueError("Job sem imagem de entrada.")
    return tuple(str(item) for item in images)


def _load_source_image_for_asset(
    asset_uri: str,
    request_payload: dict[str, Any],
) -> NDArray[np.uint8]:
    if asset_uri.startswith("asset://synthetic-sprint16b"):
        if not request_allows_synthetic_demo(request_payload):
            raise ValueError(
                "Imagem sintética Sprint 16B bloqueada fora do modo demo explícito."
            )
        from app.core.search.mock_tiles import mock_tile_image
        from app.core.tiling.types import TileCoord

        return mock_tile_image(TileCoord(z=3, x=2, y=3))
    if not asset_uri.startswith("upload://"):
        raise ValueError(f"Imagem de entrada não suportada: {asset_uri}")
    settings = get_settings()
    upload_id = asset_uri.removeprefix("upload://")
    upload_dir = settings.upload_dir / "images" / upload_id
    if not upload_dir.exists():
        raise FileNotFoundError(f"Upload não encontrado: {asset_uri}")
    candidates = tuple(path for path in upload_dir.iterdir() if path.is_file())
    if not candidates:
        raise FileNotFoundError(f"Upload sem arquivo de imagem: {asset_uri}")
    image = cv2.imread(str(candidates[0]), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"Upload não pôde ser lido como imagem: {asset_uri}")
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    return cast(NDArray[np.uint8], rgb)


def _real_reference_input_from_payload(request_payload: dict[str, Any]) -> RealReferenceJobInput:
    reference = _payload_dict(request_payload.get("reference"))
    config = _payload_dict(request_payload.get("config"))
    bounds = _aoi_bounds_from_payload(request_payload)
    source_id = str(reference.get("source_id") or "custom_real_source")
    kind_value = str(reference.get("kind") or reference.get("type") or "xyz")
    uri = str(reference.get("uri") or "")
    url_template = str(reference.get("url_template") or uri or "")
    mbtiles_path = _mbtiles_path_from_reference(reference, config)
    if mbtiles_path is None and not url_template:
        raise ValueError("Fonte real sem url_template.")
    accepted_terms = bool(config.get("accepted_reference_terms") or reference.get("accepted_terms"))
    return RealReferenceJobInput(
        source_id=source_id,
        kind=_tile_kind(kind_value),
        url_template=url_template or "mbtiles://local",
        bounds=bounds,
        accepted_terms=accepted_terms or mbtiles_path is not None,
        provider=str(reference.get("provider") or source_id),
        zoom=_as_int(config.get("candidate_zoom", config.get("zoom")), 13),
        max_tiles=_as_int(config.get("max_tiles"), 64),
        mbtiles_path=mbtiles_path,
        allow_demo=bool(
            config.get("allow_demo")
            or reference.get("allow_demo")
            or request_allows_synthetic_demo(request_payload)
        ),
    )


def _mbtiles_path_from_reference(
    reference: dict[str, object],
    config: dict[str, object],
) -> Path | None:
    """Resolve MBTiles somente quando a referência final for explicitamente local.

    A UI possui um MBTiles para a busca nacional/cache e outro conceito para a
    referência final do georreferenciamento. Valores como config["mbtiles_name"]
    não devem substituir Google/Bing/XYZ/WMS selecionados como referência final.
    """

    source_id = str(reference.get("source_id") or "")
    kind = str(reference.get("kind") or reference.get("type") or "").lower()
    uri = str(reference.get("uri") or "")
    reference_is_mbtiles = (
        source_id == "local_mbtiles"
        or kind == "mbtiles"
        or uri.startswith("mbtiles://")
    )
    if not reference_is_mbtiles:
        return None

    explicit_candidate = (
        reference.get("mbtiles_path")
        or reference.get("path")
        or reference.get("mbtiles_name")
        or config.get("mbtiles_path")
        or config.get("reference_mbtiles")
    )
    if explicit_candidate:
        return _resolve_mbtiles_path(str(explicit_candidate))

    if uri.startswith("mbtiles://"):
        return _resolve_mbtiles_path(uri.removeprefix("mbtiles://"))

    return None


def _resolve_mbtiles_path(value: str) -> Path:
    raw = value.removeprefix("mbtiles://")
    path = Path(raw)
    if path.is_absolute():
        return path

    settings = get_settings()
    return settings.mbtiles_dir / path.name


def _aoi_bounds_from_payload(request_payload: dict[str, Any]) -> Bounds:
    aoi = _payload_dict(request_payload.get("aoi"))
    crs = str(aoi.get("crs") or "EPSG:4326")
    geometry = aoi.get("geometry")
    if not isinstance(geometry, dict):
        raise ValueError("AOI sem geometria GeoJSON.")
    coordinates = geometry.get("coordinates")
    if not isinstance(coordinates, list) or not coordinates:
        raise ValueError("AOI sem coordenadas.")
    ring = coordinates[0]
    if not isinstance(ring, list) or not ring:
        raise ValueError("AOI sem anel externo.")
    xs: list[float] = []
    ys: list[float] = []
    for point in ring:
        if isinstance(point, list | tuple) and len(point) >= 2:
            xs.append(float(point[0]))
            ys.append(float(point[1]))
    if not xs or not ys:
        raise ValueError("AOI sem coordenadas válidas.")
    return Bounds(minx=min(xs), miny=min(ys), maxx=max(xs), maxy=max(ys), crs=crs)


def _aoi_report(request_payload: dict[str, Any]) -> dict[str, object]:
    aoi = _payload_dict(request_payload.get("aoi"))
    geometry = aoi.get("geometry")
    config = _payload_dict(request_payload.get("config"))
    report: dict[str, object] = {
        "aoi_source": config.get("aoi_source") or "unknown",
        "geometry_type": "unknown",
        "original_geometry": geometry if isinstance(geometry, dict) else None,
        "operational_bbox": None,
        "operational_bbox_crs": None,
        "operational_bbox_epsg3857": None,
        "operational_area_km2_epsg3857": None,
        "mask_applied_to_matching": False,
        "note": (
            "A UI envia o polígono desenhado. Nesta versão, tiles/cache/indexação e "
            "georreferenciamento usam o bbox operacional derivado do polígono; máscara "
            "poligonal interna ainda não é aplicada ao matching."
        ),
    }
    if isinstance(geometry, dict):
        report["geometry_type"] = str(geometry.get("type") or "unknown")
    try:
        bounds = _aoi_bounds_from_payload(request_payload)
        bounds_3857 = bounds_to_epsg3857(bounds)
        report["operational_bbox"] = [bounds.minx, bounds.miny, bounds.maxx, bounds.maxy]
        report["operational_bbox_crs"] = bounds.crs
        report["operational_bbox_epsg3857"] = [
            bounds_3857.minx,
            bounds_3857.miny,
            bounds_3857.maxx,
            bounds_3857.maxy,
        ]
        report["operational_area_km2_epsg3857"] = round(
            (bounds_3857.maxx - bounds_3857.minx)
            * (bounds_3857.maxy - bounds_3857.miny)
            / 1_000_000.0,
            6,
        )
    except Exception:
        report["operational_bbox"] = None
    return report


def _payload_dict(value: object) -> dict[str, object]:
    if not isinstance(value, Mapping):
        return {}
    return dict(value)


def _optional_positive_float(value: object, default: float | None) -> float | None:
    if value is None or value == "":
        return default
    parsed = _as_float(value, -1.0)
    if parsed <= 0:
        return default
    return parsed


def _optional_positive_int(value: object, default: int | None = None) -> int | None:
    if value is None or value == "":
        return default
    parsed = _as_int(value, -1)
    if parsed <= 0:
        return default
    return parsed




def _requires_real_georeferencing(request_payload: dict[str, Any]) -> bool:
    reference = request_payload.get("reference")
    if not isinstance(reference, dict):
        return False
    source_id = str(reference.get("source_id") or "")
    uri = str(reference.get("uri") or "")
    kind = str(reference.get("kind") or reference.get("type") or "")
    if source_id in {"google_satellite_xyz", "bing_satellite_quadkey"}:
        return True
    if source_id == "local_mbtiles" or kind == "mbtiles" or uri.startswith("mbtiles://"):
        return True
    if source_id.startswith("custom_"):
        return True
    if uri.startswith(("http://", "https://", "xyz://", "quadkey://")):
        return source_id != "reference_smoke"
    return kind in {"xyz", "quadkey", "wms", "wmts", "mbtiles"} and uri != "asset://reference-smoke"


def _fail_without_production_pipeline(
    job: JobRecord,
    storage: LocalArtifactStorage,
    *,
    reason: str,
) -> JobRecord:
    reference = job.request_payload.get("reference")
    reference_payload = dict(reference) if isinstance(reference, dict) else {}
    result_payload: dict[str, Any] = {
        "message": (
            "O job não possui um fluxo real de georreferenciamento aplicável e o modo demo "
            "sintético está desabilitado. Nenhum COG placeholder foi gerado."
        ),
        "artifact_origin": "blocked_synthetic_demo",
        "geometric_status": "not_estimated",
        "matcher_used": None,
        "real_matches_count": 0,
        "reference_configured": bool(reference_payload),
        "reference_source_id": reference_payload.get("source_id"),
        "reference_kind": reference_payload.get("kind") or reference_payload.get("type"),
        "demo_mode": False,
        "status_explanation": (
            "Produção exige fonte real tileada/MBTiles e validação geométrica aprovada; "
            "artefatos sintéticos só são permitidos com allow_synthetic_demo=true."
        ),
        "failure_reason": reason,
        "aoi_report": _aoi_report(job.request_payload),
        "effective_reference": _effective_reference_from_payload(job.request_payload),
    }
    job_report = storage.write_json(
        job.job_id,
        "job_report.json",
        {"job_id": job.job_id, "status": JobStatus.FAILED.value, "result": result_payload},
    )
    return job.with_artifact(
        job_report,
        event=JobEvent(
            phase="artifact",
            status="succeeded",
            message="Relatório de bloqueio produção/demo gravado.",
            metadata={"artifact": job_report.name},
        ),
    ).with_status(
        JobStatus.FAILED,
        result_payload=result_payload,
        error_message=reason,
        event=JobEvent(
            phase="worker_finish",
            status="failed",
            message="Job bloqueado: modo demo sintético desabilitado.",
            metadata={"artifact_origin": "blocked_synthetic_demo"},
        ),
    )


def _fail_real_reference_without_synthetic_output(
    job: JobRecord,
    storage: LocalArtifactStorage,
    *,
    reason: str = "Pipeline real de matching/warp ainda não produziu matches aprovados.",
    attempts: list[dict[str, object]] | None = None,
    processing_started_at: str | None = None,
    processing_duration_seconds: float | None = None,
) -> JobRecord:
    reference = job.request_payload.get("reference")
    config = job.request_payload.get("config")
    reference_payload = dict(reference) if isinstance(reference, dict) else {}
    config_payload = dict(config) if isinstance(config, dict) else {}
    process_finished_at = _utcnow_iso()
    timing = _job_timing_payload(
        job,
        started_at=processing_started_at or job.updated_at.isoformat(),
        finished_at=process_finished_at,
        duration_seconds=(
            processing_duration_seconds
            if processing_duration_seconds is not None
            else max(0.0, (datetime.now(UTC) - job.updated_at).total_seconds())
        ),
    )
    result_payload: dict[str, Any] = {
        "message": (
            "A UI recebeu uma fonte externa real, mas o pipeline de matching/warp real ainda "
            "não produziu matches aprovados. Nenhum COG sintético foi gerado."
        ),
        "artifact_origin": "no_synthetic_georeferencing_output",
        "geometric_status": "not_estimated",
        "matcher_used": None,
        "real_matches_count": 0,
        "reference_configured": bool(reference_payload),
        "reference_source_id": reference_payload.get("source_id"),
        "reference_provider": reference_payload.get("provider"),
        "reference_kind": reference_payload.get("kind") or reference_payload.get("type"),
        "accepted_reference_terms": bool(
            config_payload.get("accepted_reference_terms")
            or reference_payload.get("accepted_terms")
        ),
        "status_explanation": (
            "Resultado marcado como failed para impedir que artefatos diagnósticos ou "
            "placeholders sejam confundidos com georreferenciamento real."
        ),
        "failure_reason": reason,
        "attempts": attempts or [],
        "candidate_attempt_count": len(attempts or []),
        "best_failed_attempts": _best_failed_attempts(attempts or []),
        "timing": timing,
        "aoi_report": _aoi_report(job.request_payload),
        "effective_reference": _effective_reference_from_payload(job.request_payload),
    }
    _maybe_add_sprint22_ai_summary(
        result_payload,
        _ai_config_for_payload(job.request_payload),
        result_payload.get("attempts", []),
    )
    job_report = storage.write_json(
        job.job_id,
        "job_report.json",
        {
            "job_id": job.job_id,
            "status": JobStatus.FAILED.value,
            "timing": timing,
            "result": result_payload,
        },
    )
    diagnostic_record = _write_attempt_diagnostics_archive(
        job, storage, storage.job_dir(job.job_id), "attempt_diagnostics.zip"
    )
    failed_job = job.with_artifact(
        job_report,
        event=JobEvent(
            phase="artifact",
            status="succeeded",
            message="Relatório de falha operacional gravado.",
            metadata={"artifact": job_report.name},
        ),
    )
    if diagnostic_record is not None:
        failed_job = failed_job.with_artifact(
            diagnostic_record,
            event=JobEvent(
                phase="artifact",
                status="succeeded",
                message="Arquivo ZIP de diagnósticos por tentativa gravado.",
                metadata={"artifact": diagnostic_record.name},
            ),
        )
    return failed_job.with_status(
        JobStatus.FAILED,
        result_payload=result_payload,
        error_message=reason,
        event=JobEvent(
            phase="worker_finish",
            status="failed",
            message="Job finalizado sem COG sintético para fonte externa real.",
            metadata={"artifact_origin": "no_synthetic_georeferencing_output"},
        ),
    )


def _generate_sprint6_artifacts(job_id: str, storage: LocalArtifactStorage) -> _GeneratedArtifacts:
    job_dir = storage.job_dir(job_id)
    job_dir.mkdir(parents=True, exist_ok=True)

    cog_name = "georeferenced_output.cog.tif"
    geojson_name = "gcps_matches.geojson"
    gpkg_name = "gcps_matches.gpkg"
    validation_name = "cog_validation.json"
    stac_name = "stac_item.json"
    manifest_name = "artifact_manifest.json"

    bounds = Bounds(minx=-43.25, miny=-22.95, maxx=-43.15, maxy=-22.85, crs="EPSG:4326")
    image = _synthetic_rgb_image(width=1024, height=1024)
    match_set = _synthetic_match_set()

    cog_path = export_cog(image, job_dir / cog_name, bounds)
    cog_validation = validate_cog(cog_path)

    geojson_path = write_matches_geojson(
        job_dir / geojson_name,
        match_set,
        bounds=bounds,
        reference_width=1024,
        reference_height=1024,
        georeference_origin="georeferenced_primary_reference",
    )
    gpkg_path = write_matches_gpkg(
        job_dir / gpkg_name,
        match_set,
        bounds=bounds,
        reference_width=1024,
        reference_height=1024,
        georeference_origin="georeferenced_primary_reference",
    )
    validation_record = storage.write_json(job_id, validation_name, dict(cog_validation))

    stac_path = write_stac_item(
        job_dir / stac_name,
        item_id=f"georref-{job_id}",
        bounds=bounds,
        cog_path=cog_path,
        assets={"gcps_geojson": geojson_path, "gcps_gpkg": gpkg_path},
        properties={
            "georref:origin": "georeferenced_primary_reference",
            "georref:matcher": match_set.matcher_name,
            "georref:inliers": match_set.inlier_count,
            "georref:rmse_px": match_set.rmse_px,
        },
    )
    write_artifact_manifest(
        job_dir / manifest_name,
        job_id=job_id,
        artifacts=(
            ManifestArtifact(
                cog_name,
                cog_path,
                "image/tiff; application=geotiff; profile=cloud-optimized",
                "data",
            ),
            ManifestArtifact(
                geojson_name,
                geojson_path,
                "application/geo+json",
                "gcps",
            ),
            ManifestArtifact(
                gpkg_name,
                gpkg_path,
                "application/geopackage+sqlite3",
                "gcps",
            ),
            ManifestArtifact(
                validation_name,
                Path(validation_record.uri),
                "application/json",
                "validation",
            ),
            ManifestArtifact(
                stac_name,
                stac_path,
                "application/json",
                "metadata",
            ),
        ),
    )

    records = (
        storage.record_existing(
            job_id,
            cog_name,
            "image/tiff; application=geotiff; profile=cloud-optimized",
        ),
        storage.record_existing(job_id, geojson_name, "application/geo+json"),
        storage.record_existing(job_id, gpkg_name, "application/geopackage+sqlite3"),
        validation_record,
        storage.record_existing(job_id, stac_name, "application/json"),
        storage.record_existing(job_id, manifest_name, "application/json"),
    )
    return _GeneratedArtifacts(artifact_records=records, cog_validation=dict(cog_validation))


def _synthetic_rgb_image(*, width: int, height: int) -> NDArray[np.uint8]:
    x = np.linspace(0, 255, width, dtype=np.uint8)
    y = np.linspace(0, 255, height, dtype=np.uint8)
    xx, yy = np.meshgrid(x, y)
    channel_b = ((xx.astype(np.uint16) + yy.astype(np.uint16)) // 2).astype(np.uint8)
    return np.dstack((xx, yy, channel_b)).astype(np.uint8)


def _synthetic_sprint16b_match_set() -> MatchSet:
    candidates = tuple(
        MatchCandidate(
            image_x=float(8 + (index % 8) * 7),
            image_y=float(8 + (index // 8) * 7),
            reference_x=float(8 + (index % 8) * 7),
            reference_y=float(8 + (index // 8) * 7),
            distance=0.01,
            confidence=0.99,
            accepted=True,
        )
        for index in range(64)
    )
    return MatchSet(
        matcher_name="synthetic-sprint16b_fixture",
        candidates=candidates,
        raw_match_count=len(candidates),
        inlier_count=len(candidates),
        inlier_ratio=1.0,
        rmse_px=0.0,
        median_error_px=0.0,
        p95_error_px=0.0,
    )


def _synthetic_match_set() -> MatchSet:
    candidates = tuple(
        MatchCandidate(
            image_x=float(128 + (index % 4) * 220),
            image_y=float(128 + (index // 4) * 220),
            reference_x=float(132 + (index % 4) * 220),
            reference_y=float(124 + (index // 4) * 220),
            distance=float(0.1 + index * 0.01),
            confidence=0.95,
            accepted=True,
        )
        for index in range(16)
    )
    return MatchSet(
        matcher_name="synthetic-sprint6",
        candidates=candidates,
        raw_match_count=16,
        inlier_count=16,
        inlier_ratio=1.0,
        rmse_px=1.2,
        median_error_px=1.0,
        p95_error_px=2.1,
    )


@celery_app.task(  # type: ignore[untyped-decorator]
    name="app.workers.tasks.process_georeferencing_job"
)
def process_georeferencing_job(job_id: str) -> dict[str, Any]:
    """Processa job de georreferenciamento no worker Celery."""

    settings = get_settings()
    repository = create_job_repository(
        backend=settings.job_repository_backend,
        directory=settings.job_repository_dir,
        database_url=str(settings.database_url),
    )
    storage = LocalArtifactStorage(settings.artifact_dir)
    repository.ensure_schema()
    return process_georeferencing_job_with_repositories(job_id, repository, storage)


__all__ = ["process_georeferencing_job", "process_georeferencing_job_with_repositories"]