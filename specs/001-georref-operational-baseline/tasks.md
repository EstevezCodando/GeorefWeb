# Tasks: Georref Operational Baseline

**Input**: Design documents from `specs/001-georref-operational-baseline/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`,
`contracts/`, `quickstart.md`

**Tests**: Included because the project constitution requires contract and
quality validation for operational behavior.

**Organization**: Tasks are grouped by user story so the baseline can be
rebuilt, audited or evolved incrementally.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel because it touches different files or only reads
  context.
- **[Story]**: Maps task to user story from `spec.md`.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Confirm repository and SDD scaffolding before behavior work.

- [ ] T001 Review package metadata and quality tool configuration in `pyproject.toml`
- [ ] T002 [P] Review local environment defaults in `.env.example`
- [ ] T003 [P] Review CI quality gates in `.github/workflows/ci.yml`
- [ ] T004 [P] Review application entrypoint and router mounting in `app/main.py`
- [ ] T005 [P] Review runtime directory bootstrap in `app/core/config.py`
- [ ] T006 [P] Review UI static entrypoints in `app/web/static/index.html`
- [ ] T007 Record any setup drift found during review in `specs/001-georref-operational-baseline/quickstart.md`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared domain, storage, security, cancellation and observability
needed before any user story is changed.

**CRITICAL**: No user story work should proceed until this phase is complete.

- [ ] T008 [P] Verify job domain states and serialization in `app/domain/jobs.py`
- [ ] T009 [P] Verify geometry/AOI contracts in `app/domain/geometry.py`
- [ ] T010 [P] Verify job repository backends in `app/infra/job_repository.py`
- [ ] T011 [P] Verify artifact storage safety in `app/infra/artifact_storage.py`
- [ ] T012 [P] Verify upload size and filename security in `app/core/security/limits.py`
- [ ] T013 [P] Verify optional antivirus path in `app/core/security/antivirus.py`
- [ ] T014 Verify reference source validation and demo blocking in `app/core/reference_sources.py`
- [ ] T015 Verify strong verifier thresholds and reasons in `app/core/cv/strong_verifier.py`
- [ ] T016 Verify worker cancellation checkpoints in `app/workers/tasks.py`
- [ ] T017 Verify runtime cleanup preservation rules in `app/api/runtime.py`
- [ ] T018 Add or update foundational regression tests in `tests/unit/test_config.py`
- [ ] T019 Run foundational checks documented in `specs/001-georref-operational-baseline/quickstart.md`

**Checkpoint**: Foundation ready. User stories can now be audited or evolved.

---

## Phase 3: User Story 1 - Georreferenciar imagens historicas com referencia real (Priority: P1) MVP

**Goal**: Create, process and audit real georeferencing jobs without synthetic
success.

**Independent Test**: Upload image, select real reference/AOI, create job, and
verify success artifacts only when strong verifier accepts; otherwise verify
failure report and no placeholder COG.

### Tests for User Story 1

- [ ] T020 [P] [US1] Verify upload API tests in `tests/integration/test_sprint7_uploads_ui.py`
- [ ] T021 [P] [US1] Verify job lifecycle API tests in `tests/integration/test_jobs_api.py`
- [ ] T022 [P] [US1] Verify classical pipeline tests in `tests/unit/test_classical_pipeline.py`
- [ ] T023 [P] [US1] Verify strong verifier tests in `tests/unit/test_sprint11_strong_verifier.py`
- [ ] T024 [P] [US1] Verify production hardening tests in `tests/integration/test_sprint18_production_hardening.py`

### Implementation for User Story 1

- [ ] T025 [US1] Verify upload endpoint behavior in `app/api/uploads.py`
- [ ] T026 [US1] Verify job creation schema in `app/api/schemas/jobs.py`
- [ ] T027 [US1] Verify job creation and idempotency in `app/application/jobs.py`
- [ ] T028 [US1] Verify real-reference worker routing in `app/workers/tasks.py`
- [ ] T029 [US1] Verify candidate georeference pipeline in `app/core/georeferencing/candidate_pipeline.py`
- [ ] T030 [US1] Verify classical matching implementation in `app/core/cv/pipeline.py`
- [ ] T031 [US1] Verify COG export and validation in `app/core/raster/cog.py`
- [ ] T032 [US1] Verify GeoJSON/GPKG/STAC/manifest writers in `app/core/artifacts/`
- [ ] T033 [US1] Verify no-synthetic failure report behavior in `app/workers/tasks.py`
- [ ] T034 [US1] Run `python scripts/smoke_sprint16b_candidate_georeferencing.py` from `scripts/smoke_sprint16b_candidate_georeferencing.py`

**Checkpoint**: Direct georeferencing works or fails transparently.

---

## Phase 4: User Story 2 - Encontrar localizacao provavel antes do georreferenciamento (Priority: P1)

**Goal**: Build/reuse visual indexes and return probable locations, consensus
clusters, outliers and auto AOI previews.

**Independent Test**: Build an MBTiles index, run single-image and batch
search, download artifacts, and preview auto AOIs.

### Tests for User Story 2

- [ ] T035 [P] [US2] Verify real location search unit tests in `tests/unit/test_sprint16_real_location_search.py`
- [ ] T036 [P] [US2] Verify location search API tests in `tests/integration/test_sprint16_location_search_api.py`
- [ ] T037 [P] [US2] Verify batch search tests in `tests/integration/test_sprint17_batch_location_search.py`
- [ ] T038 [P] [US2] Verify auto AOI policy tests in `tests/unit/test_sprint21_2_auto_aoi_policy_modes.py`
- [ ] T039 [P] [US2] Verify auto AOI preview API tests in `tests/integration/test_sprint21_2_auto_aoi_preview_api.py`

### Implementation for User Story 2

- [ ] T040 [US2] Verify location search endpoints in `app/api/location_search.py`
- [ ] T041 [US2] Verify location search registry/use cases in `app/application/location_search.py`
- [ ] T042 [US2] Verify visual index creation in `app/core/search/index.py`
- [ ] T043 [US2] Verify MBTiles index creation in `app/core/search/mbtiles_index.py`
- [ ] T044 [US2] Verify search service scoring and candidates in `app/core/search/service.py`
- [ ] T045 [US2] Verify search exports in `app/core/search/exports.py`
- [ ] T046 [US2] Verify auto AOI service and geometry in `app/core/auto_aoi/service.py`
- [ ] T047 [US2] Verify auto AOI export contracts in `app/core/auto_aoi/exports.py`
- [ ] T048 [US2] Run `python scripts/smoke_sprint17_batch_location_search.py` from `scripts/smoke_sprint17_batch_location_search.py`

**Checkpoint**: Probable location flow is independently demonstrable.

---

## Phase 5: User Story 3 - Acompanhar, cancelar e recuperar jobs de lote (Priority: P2)

**Goal**: Provide operational control over long-running jobs and real batch
recovery.

**Independent Test**: Cancel an active job and create a recovery job from a
batch with successes and failures.

### Tests for User Story 3

- [ ] T049 [P] [US3] Verify cancellation service tests in `tests/unit/test_jobs_service.py`
- [ ] T050 [P] [US3] Verify batch recovery tests in `tests/unit/test_sprint12_batch_recovery.py`
- [ ] T051 [P] [US3] Verify recovery UI/API tests in `tests/integration/test_sprint18_2_recovery_mbtiles_ui.py`
- [ ] T052 [P] [US3] Verify attempt budget smoke in `scripts/smoke_patch29_1_attempt_budget.py`

### Implementation for User Story 3

- [ ] T053 [US3] Verify cancel endpoint in `app/api/jobs.py`
- [ ] T054 [US3] Verify cancel state transition in `app/application/cancellation.py`
- [ ] T055 [US3] Verify cooperative cancel checks in `app/workers/tasks.py`
- [ ] T056 [US3] Verify batch recovery service in `app/core/batch_recovery/service.py`
- [ ] T057 [US3] Verify recovery selector/evaluator in `app/core/batch_recovery/selector.py`
- [ ] T058 [US3] Verify recovery report and graph output in `app/application/jobs.py`
- [ ] T059 [US3] Run `python scripts/smoke_patch29_3_strategy_recovery.py` from `scripts/smoke_patch29_3_strategy_recovery.py`

**Checkpoint**: Long jobs can be controlled without fake recovery output.

---

## Phase 6: User Story 4 - Usar IA como diagnostico controlado (Priority: P2)

**Goal**: Keep AI optional, visible, bounded and subordinate to geometry.

**Independent Test**: Check IA status, run diagnostic config, and confirm
reports show executed/unavailable/error per requested matcher.

### Tests for User Story 4

- [ ] T060 [P] [US4] Verify AI config tests in `tests/unit/test_sprint10_ai_matchers.py`
- [ ] T061 [P] [US4] Verify AI contract tests in `tests/unit/test_sprint22_ai_contract.py`
- [ ] T062 [P] [US4] Verify LightGlue smoke in `scripts/smoke_sprint23_lightglue_adapter.py`
- [ ] T063 [P] [US4] Verify EfficientLoFTR smoke in `scripts/smoke_sprint24_efficientloftr_adapter.py`
- [ ] T064 [P] [US4] Verify MatchAnything smoke in `scripts/smoke_sprint25_matchanything_adapter.py`

### Implementation for User Story 4

- [ ] T065 [US4] Verify AI status endpoint in `app/api/ai_matching.py`
- [ ] T066 [US4] Verify AI config parsing and bounds in `app/core/ai_matching/config.py`
- [ ] T067 [US4] Verify install/status checks in `app/core/ai_matching/install_check.py`
- [ ] T068 [US4] Verify AI registry behavior in `app/core/ai_matching/registry.py`
- [ ] T069 [US4] Verify LightGlue adapter in `app/core/ai_matching/lightglue_adapter.py`
- [ ] T070 [US4] Verify EfficientLoFTR adapter in `app/core/ai_matching/efficientloftr_adapter.py`
- [ ] T071 [US4] Verify MatchAnything adapter in `app/core/ai_matching/matchanything_adapter.py`
- [ ] T072 [US4] Verify AI report integration in `app/workers/tasks.py`
- [ ] T073 [US4] Run unavailable-model smokes from `scripts/smoke_sprint23_lightglue_adapter.py`

**Checkpoint**: IA is observable and cannot bypass strong verification.

---

## Phase 7: User Story 5 - Operar tudo pela UI local com guardrails de producao (Priority: P3)

**Goal**: Make the UI the safe operational surface for the complete local flow.

**Independent Test**: Use `/ui/` to select reference/AOI, create/cancel jobs,
verify IA, run probable search and download artifacts.

### Tests for User Story 5

- [ ] T074 [P] [US5] Verify UI integration test in `tests/integration/test_sprint7_uploads_ui.py`
- [ ] T075 [P] [US5] Verify Playwright E2E in `tests/e2e/test_sprint7_ui_playwright.py`
- [ ] T076 [P] [US5] Verify UI source tests in `tests/integration/test_sprint15_reference_sources_api.py`
- [ ] T077 [P] [US5] Verify UI layout smoke in `scripts/smoke_sprint31_ui_layout_contract.py`

### Implementation for User Story 5

- [ ] T078 [US5] Verify UI markup structure in `app/web/static/index.html`
- [ ] T079 [US5] Verify UI behavior and API calls in `app/web/static/app.js`
- [ ] T080 [US5] Verify UI visual tokens and responsive layout in `app/web/static/styles.css`
- [ ] T081 [US5] Verify reference source contract with UI in `app/api/reference_sources.py`
- [ ] T082 [US5] Verify tile cache metadata contract with UI in `app/api/tile_cache.py`
- [ ] T083 [US5] Verify runtime cleanup UI contract in `app/api/runtime.py`
- [ ] T084 [US5] Run `node --check app/web/static/app.js` from `app/web/static/app.js`
- [ ] T085 [US5] Run `python scripts/smoke_sprint31_ui_layout_contract.py` from `scripts/smoke_sprint31_ui_layout_contract.py`

**Checkpoint**: UI is safe for repeated local operation.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: Keep the SDD baseline and historical documentation aligned.

- [ ] T086 [P] Update operational README references in `README.md`
- [ ] T087 [P] Update sprint index if needed in `docs/README_HISTORICO_SPRINTS.md`
- [ ] T088 [P] Add SDD references to docs when future sprint docs are created in `docs/`
- [ ] T089 Run full quality gate from `specs/001-georref-operational-baseline/quickstart.md`
- [ ] T090 Review generated docs for unresolved placeholders in `specs/001-georref-operational-baseline/`
- [ ] T091 Review constitution compliance in `.specify/memory/constitution.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies.
- **Foundational (Phase 2)**: depends on Setup; blocks all stories.
- **US1 and US2**: start after Foundation; both are P1 and can be audited in
  parallel by different people.
- **US3**: depends on job lifecycle from US1.
- **US4**: depends on job reporting from US1 but can validate status endpoint
  independently.
- **US5**: depends on public API contracts from US1-US4.
- **Polish**: after selected user stories pass.

### User Story Dependencies

- **US1**: required MVP.
- **US2**: required MVP for unknown-location workflows; independent from US1
  once shared reference/index foundation exists.
- **US3**: builds on job states and batch result payloads.
- **US4**: integrates with attempts/reporting but must remain optional.
- **US5**: uses all contracts as operator surface.

### Parallel Opportunities

- T002-T006 can run in parallel.
- T008-T013 can run in parallel.
- Tests inside each user story marked `[P]` can run in parallel.
- US1 and US2 can be audited in parallel after Phase 2.
- Adapter checks T069-T071 can run in parallel if models/dependencies are
  isolated.

## Parallel Example: US2

```text
Task: "Verify real location search unit tests in tests/unit/test_sprint16_real_location_search.py"
Task: "Verify batch search tests in tests/integration/test_sprint17_batch_location_search.py"
Task: "Verify auto AOI policy tests in tests/unit/test_sprint21_2_auto_aoi_policy_modes.py"
```

## Implementation Strategy

### MVP First

1. Complete Setup and Foundational.
2. Complete US1 direct georeferencing contract.
3. Validate with API/job/artifact tests.
4. Demo a success or transparent failure with no synthetic output.

### Incremental Delivery

1. Add US2 probable location search.
2. Add US3 cancel/recovery.
3. Add US4 IA diagnostics.
4. Add US5 UI consolidation.
5. Re-run quality gates and update docs.

### Brownfield Audit Strategy

Because this feature documents an existing implementation, each task should be
treated as "verify, adjust if drift exists, and add tests when a gap is found."
Do not rewrite working code solely to match document wording; update the spec
or code only when behavior and contract disagree.
