# Implementation Readiness Checklist: Georref Operational Baseline

**Purpose**: Confirm that the documented baseline can guide future changes and
audits.
**Created**: 2026-06-03
**Feature**: [spec.md](../spec.md)

## SDD Artifacts

- [x] Project constitution exists at `.specify/memory/constitution.md`.
- [x] Feature specification exists at `specs/001-georref-operational-baseline/spec.md`.
- [x] Implementation plan exists at `specs/001-georref-operational-baseline/plan.md`.
- [x] Research decisions exist at `specs/001-georref-operational-baseline/research.md`.
- [x] Data model exists at `specs/001-georref-operational-baseline/data-model.md`.
- [x] Contracts exist under `specs/001-georref-operational-baseline/contracts/`.
- [x] Quickstart exists at `specs/001-georref-operational-baseline/quickstart.md`.
- [x] Tasks exist at `specs/001-georref-operational-baseline/tasks.md`.

## Operational Gates

- [x] Real-reference requirement is explicit.
- [x] Synthetic/demo output is restricted to tests or explicit demo.
- [x] Strong geometric verification is the acceptance gate.
- [x] AI is optional and diagnostic by default.
- [x] MBTiles operational CRS is EPSG:3857.
- [x] Cancellation and recovery behavior are documented.
- [x] Artifact/report auditability is documented.
- [x] UI guardrails are documented.

## Validation Gates

- [x] Required local commands are listed.
- [x] Smoke scripts are listed by operational area.
- [x] Optional real IA smokes are separated from default validation.
- [x] Known runtime directories are listed.
- [x] Troubleshooting points are linked to operational behavior.

## Known Follow-Up

- [ ] Initialize full Spec Kit CLI scaffolding only if the team wants local
  `/speckit.*` command execution.
- [ ] Generate static OpenAPI snapshot only if future integrations require a
  versioned machine-readable contract.
- [ ] Create separate SaaS specification before adding authentication,
  organizations, roles, billing or cloud deployment.
