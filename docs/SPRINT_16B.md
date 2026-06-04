# Sprint 16B — Georreferenciamento real a partir de candidatos e COG final

## Objetivo

Conectar os candidatos visuais de referência ao fluxo real de matching, verificação geométrica forte, warp e exportação de COG final.

## Fluxo

```text
imagem não georreferenciada
→ referência tileada/AOI
→ top-N candidatos visuais
→ RootSIFT + FLANN
→ StrongGeometricVerifier
→ warp por homografia
→ georeferenced_output.cog.tif real
```

## Entregas

- Pipeline `candidate_pipeline` para georreferenciamento a partir de candidatos.
- Ranking top-N por descritor visual.
- Matching RootSIFT/FLANN para cada candidato.
- Aprovação obrigatória pelo `StrongGeometricVerifier`.
- Warp por homografia quando a geometria é aprovada.
- Exportação de COG real apenas quando há transformação aprovada.
- Exportação de `gcps_matches.geojson`, `gcps_matches.gpkg`, `cog_validation.json`, `stac_item.json`, `artifact_manifest.json` e `job_report.json`.
- Relatório de falha com candidatos testados e motivos de rejeição quando nenhum candidato passa.
- CI com `mock://...`, sem Google/Bing reais.

## Guardrail principal

Fontes externas reais nunca geram COG sintético. Se nenhum candidato passa matching/verificação, o job termina como `failed` ou `needs_review` e gera relatório, não `georeferenced_output.cog.tif`.

## Payload útil

```json
{
  "config": {
    "accepted_reference_terms": true,
    "candidate_zoom": 14,
    "max_tiles": 64,
    "max_candidates": 5,
    "min_visual_score": 0.0,
    "strict_validation": true
  }
}
```

## Critérios de aceite

- Cenário mock aprovado gera COG real.
- Candidato errado não gera COG.
- Homografia degenerada não gera COG.
- COG gerado passa validação.
- Relatório lista matcher, inliers, RMSE, candidato e tentativas.
- Testes CI não baixam Google/Bing reais.

## Testes e smokes

```powershell
python scripts\smoke_sprint16b_candidate_georeferencing.py
python -m pytest tests\unit\test_sprint16b_candidate_georeferencing.py -vv
python -m pytest tests\integration\test_sprint16b_georeference_from_candidates.py -vv
```
