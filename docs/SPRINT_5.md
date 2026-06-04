# Sprint 5 — API assíncrona e fila de jobs

Este sprint transforma o core em um serviço HTTP com ciclo básico de jobs assíncronos.

## Implementado

- Endpoints FastAPI:
  - `POST /api/v1/georeferencing/jobs`
  - `GET /api/v1/jobs/{job_id}`
  - `POST /api/v1/jobs/{job_id}/cancel`
  - `GET /api/v1/jobs/{job_id}/artifacts`
  - `GET /api/v1/jobs/{job_id}/artifacts/{artifact_name}`
  - `GET /api/v1/jobs/{job_id}/logs`
- `JobService` para criação, consulta, cancelamento, artefatos e logs.
- Celery configurado com Redis.
- Worker Celery inicial em `app.workers.tasks`.
- Persistência em JSON para desenvolvimento/testes e PostgreSQL para Docker/produção local.
- Storage local de artefatos por job.
- Idempotência básica por `idempotency_key`.
- Scripts de smoke para API eager e cancelamento.

## Observação de escopo

O worker do Sprint 5 valida o ciclo HTTP → fila → worker → persistência → artefatos.
A execução real do pipeline com upload, referência e artefatos GIS completos será conectada nos próximos sprints.
