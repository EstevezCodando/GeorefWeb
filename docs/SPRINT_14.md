# Sprint 14 — Observabilidade, custos e segurança operacional

## Objetivo

Tornar o serviço operável, auditável e mais seguro para uso local, científico e futuro SaaS.

## Entregas implementadas

- Métricas estruturadas por fase com `MetricsCollector`.
- Snapshot operacional para dashboard com contagem de jobs, falhas, métricas e estimativa simples de custo.
- Shim testável para emissão OpenTelemetry (`emit_opentelemetry_metric`).
- Amostragem de CPU/RAM e detecção opcional de GPU via PyTorch quando instalado.
- Redação/mascaramento de segredos em logs, métricas e atributos.
- Rate limiter de janela fixa reutilizável.
- Limite máximo de upload por arquivo via `GEORREF_MAX_UPLOAD_SIZE_MB`.
- Hook opcional de antivírus para uploads.
- Expiração de artefatos antigos.
- Backup local de diretórios de artefatos.
- Auditoria de fontes externas WMS/WMTS/XYZ, com bloqueio conceitual para Google/Bing sem chave/licença.
- Endpoints operacionais:
  - `GET /api/v1/ops/dashboard`;
  - `GET /api/v1/ops/metrics`;
  - `POST /api/v1/ops/artifacts/expire`;
  - `POST /api/v1/ops/backups`.
- Extra opcional `.[ai]` no `pyproject.toml`.
- Verificação de instalação de dependências IA por `scripts/check_ai_install.py`.
- Loaders plug-and-play mínimos para LightGlue, EfficientLoFTR e MatchAnything, sem fallback sintético.

## Decisão sobre IA plug-and-play

EfficientLoFTR e MatchAnything passam a ter loaders plug-and-play que verificam dependências e modelos configurados. Quando uma dependência ou modelo está ausente, o erro é explícito. Nenhum loader gera pontos aleatórios, pontos em grade ou correspondências artificiais.

A inferência real ainda depende de adaptadores/pesos externos compatíveis, mas o projeto agora tem pontos de integração claros e verificáveis.

## Guardrails

- Logs e métricas mascaram tokens, senhas, chaves e URLs com `token`, `api_key`, `key` ou equivalentes.
- Uploads acima do limite retornam HTTP 413.
- Google/Bing continuam disponíveis apenas como fontes declaradas pelo usuário, com chave/licença própria e aceite explícito.
- O CI não acessa Google/Bing reais.
- A expiração de artefatos é explícita e testável.

## Smoke tests

```bash
python scripts/smoke_sprint14_observability_security.py
python scripts/smoke_sprint14_ai_install_check.py
```

## Validação completa

```bash
python -m ruff check .
python -m mypy app
python scripts/smoke_sprint14_observability_security.py
python scripts/smoke_sprint14_ai_install_check.py
python -m pytest
```
