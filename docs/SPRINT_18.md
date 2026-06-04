# Sprint 18 — Separação Produção/Demo e endurecimento do fluxo operacional

## Objetivo

Separar explicitamente caminhos sintéticos/demo do fluxo de produção e reduzir ambiguidades da UI antes da integração operacional de IA pesada.

Este sprint não adiciona novos matchers IA. Ele endurece o workflow para impedir que fixtures, COGs sintéticos, índices demo ou AOIs fallback sejam confundidos com resultados reais.

## Entregas

- Novas flags operacionais:
  - `GEORREF_PRODUCTION_HARDENING_ENABLED=true` por padrão;
  - `GEORREF_ALLOW_SYNTHETIC_DEMO=false` por padrão;
  - `GEORREF_ENABLE_DEMO_INDEXES=false` por padrão;
  - `GEORREF_ALLOW_AOI_FALLBACK=false` por padrão.
- Endpoint `/api/v1/runtime/capabilities` para UI e operadores verem o modo ativo.
- Bloqueio de artefatos sintéticos do fluxo Sprint 6 quando `allow_synthetic_demo` não está habilitado.
- Bloqueio de `asset://synthetic-sprint16b` fora de modo demo explícito.
- Bloqueio de índices fixture/demo por padrão.
- Preservação de demo por job com `config.allow_synthetic_demo=true` para testes controlados.
- Preservação de índice demo por payload com `allow_demo=true` ou variável de ambiente.
- UI com banner de modo operacional.
- UI reorganizada com passos mais explícitos:
  1. upload;
  2. AOI real;
  3. referência/MBTiles;
  4. busca/georreferenciamento.
- AOI fallback removida do fluxo normal; só fica ativa em teste/headless ou flag explícita.
- Smokes e testes para guardrails produção/demo.

## Variáveis de ambiente

```powershell
$env:GEORREF_PRODUCTION_HARDENING_ENABLED="true"
$env:GEORREF_ALLOW_SYNTHETIC_DEMO="false"
$env:GEORREF_ENABLE_DEMO_INDEXES="false"
$env:GEORREF_ALLOW_AOI_FALLBACK="false"
```

Para testes locais que precisam de fixtures sintéticas:

```powershell
$env:GEORREF_ALLOW_SYNTHETIC_DEMO="true"
$env:GEORREF_ENABLE_DEMO_INDEXES="true"
```

A recomendação é não habilitar essas flags em produção.

## Comportamento esperado

### Produção

- Job sem fonte real aplicável falha com `artifact_origin=blocked_synthetic_demo`.
- Nenhum `georeferenced_output.cog.tif` sintético é gerado.
- Índices demo não são criados pela API sem autorização explícita.
- AOI fallback não é usada para usuário real.

### Demo/teste

- `config.allow_synthetic_demo=true` permite o fluxo sintético Sprint 6 por job.
- `allow_demo=true` permite índices fixture em chamadas específicas.
- `GEORREF_ENABLE_DEMO_INDEXES=true` permite fixtures globalmente em ambientes de teste.

## Testes

```powershell
python -m ruff check .
python -m mypy app
python scripts\smoke_sprint18_production_hardening.py
python -m pytest tests\integration\test_sprint18_production_hardening.py -vv
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=70
```

## Observação

A integração de IA pesada permanece para sprint posterior. Este sprint prepara o sistema para que os resultados reais e os resultados demo sejam rastreáveis e operacionalmente distintos.
