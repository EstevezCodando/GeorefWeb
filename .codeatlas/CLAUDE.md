# Code Atlas — Contexto para IA: georref_webservice-main

> Digest gerado pelo Code Atlas em 2026-06-04 12:31 UTC. Não edite à mão — é regenerado a cada `codeatlas scan`. Consulte os dados detalhados via servidor MCP (`codeatlas`), **não** lendo os JSONs crus de `.codeatlas/` (custosos em tokens).

## Arquitetura
- **Nós:** 7347 · **Arestas:** 9491
- **Tipos dominantes:** concept (1747), import (1702), variable (1605), function (1013), file (333), method (313)
- **Clusters (comunidades funcionais):**
    - docs (2377 nós) — predominância: concept
    - workers (539 nós) — predominância: function
    - unit (279 nós) — predominância: function
    - api (273 nós) — predominância: function
    - docs (172 nós) — predominância: concept
    - georeferencing (154 nós) — predominância: function
    - ai_matching (127 nós) — predominância: function
    - auto_aoi (118 nós) — predominância: function
- **Endpoints REST mapeados:** 47
    - `GET /`
    - `GET /api/v1/ai-matching/status`
    - `GET /api/v1/docs/content`
    - `GET /api/v1/jobs/{job_id}`
    - `GET /api/v1/jobs/{job_id}/artifacts`
    - `GET /api/v1/jobs/{job_id}/artifacts.zip`
    - … (+41 mais — use `atlas_list_nodes`)

## Indicadores e hotspots
- **Redução de tokens (mapa vs. fonte):** 79.6%
- **AI Readiness:** 68/100  (tipagem 100%, docs 10%, tamanho 97%, acoplamento 97%, testes 40%)
- **Tech-Debt contextual:** 48/100

**Hotspots prioritários** (issue × centralidade — comece a refatoração por aqui):

| Severidade | Regra | Local | Problema |
|---|---|---|---|
| critical | C001 | `app/workers/tasks.py:330` | `_process_real_reference_batch_job` — 488 linhas |
| critical | SOL002 | `app/core/search/index.py:109` | `build` — 9 parâmetros |
| critical | C001 | `app/core/ai_matching/config.py:105` | `parse_ai_matching_config` — 163 linhas |
| critical | C001 | `app/core/georeferencing/candidate_pipeline.py:228` | `georeference_from_patch_inputs` — 325 linhas |
| critical | C001 | `app/workers/tasks.py:1421` | `_succeed_real_reference_job` — 180 linhas |
| critical | SOL002 | `app/application/location_search.py:405` | `search_uploaded_batch` — 9 parâmetros |
| critical | C001 | `app/workers/tasks.py:1826` | `_run_batch_bootstrap_recovery` — 152 linhas |
| critical | C001 | `app/workers/tasks.py:2705` | `_candidate_config_from_payload` — 188 linhas |
| critical | SOL002 | `app/workers/tasks.py:1826` | `_run_batch_bootstrap_recovery` — 11 parâmetros |
| critical | SOL002 | `app/workers/tasks.py:952` | `_run_auto_aoi_fallbacks` — 15 parâmetros |

## Workflow de refatoração (use as ferramentas MCP `codeatlas`)

Não leia `graph.json`/`*.cytoscape.json` — consulte sob demanda:

1. **Orientar-se:** `atlas_status` — visão geral do projeto.
2. **Triar:** `atlas_quality_issues(severity="critical")` — comece pelos hotspots acima.
3. **Localizar:** `atlas_search("<descrição do comportamento>")` ou `atlas_get_file("<arquivo>")` para achar o nó-alvo (ID `tipo:arquivo::nome`).
4. **Contexto mínimo:** `atlas_context_pack(node_id, task="modify", budget=1200)` — traz só callers/callees/impactos/riscos/testes que cabem no orçamento de tokens.
5. **Medir o risco ANTES de mexer:** `atlas_impact_analysis(node_id)` — raio de explosão (callers diretos/indiretos, arquivos dependentes, testes que cobrem).
6. **Aplicar a mudança** com esse contexto; rode os testes apontados.
7. **Validar ganho:** re-scan e compare `atlas_readiness` (AI Readiness deve subir, Tech-Debt cair).
8. **Registrar decisão:** `atlas_memory_store(type="decision", content=...)` — persiste o porquê para sessões futuras.

## Mantendo o atlas atualizado

Os dados acima refletem o último scan. Após mudanças relevantes, regenere:

```bash
codeatlas scan "C:\Users\Afect\Downloads\georref_webservice-main\georref_webservice-main"
```

Isso reconstrói o grafo e regenera `token_index.json`, `readiness.json` e este digest. Para visualização interativa: `codeatlas serve "C:\Users\Afect\Downloads\georref_webservice-main\georref_webservice-main" --port 3009`.
