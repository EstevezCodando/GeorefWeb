# Patch Sprint 15.1 — Fontes reais, quadkey Bing e bloqueio de COG sintético

## Objetivo

Corrigir problemas observados após o teste manual da UI operacional v2:

- fonte Bing Satellite aparecendo fatiada/deslocada;
- jobs com Google/Bing gerando ou sugerindo artefatos sintéticos como se fossem georreferenciamento real;
- aceite de responsabilidade/licença não sendo tratado como requisito operacional para fonte externa.

## Correções implementadas

### Aceite obrigatório para fonte externa

O aceite de responsabilidade/licença passa a ser impeditivo para fontes que exigem termos, como Google Satellite, Bing Satellite e fontes custom externas WMS/WMTS/XYZ/quadkey.

Referências internas ou legadas, como `asset://...`, `upload://...`, `reference={}` e raster local, continuam compatíveis com os testes e fluxos anteriores.

### Bing Satellite com quadkey

Bing Satellite é uma fonte quadkey, não XYZ puro. O template default é:

```text
http://ecn.t3.tiles.virtualearth.net/tiles/a{q}.jpeg?g=1
```

A UI calcula `{q}` a partir de `z/x/y` e normaliza coordenadas de tile para evitar mosaico fatiado/deslocado.

### Google Satellite XYZ

Google Satellite permanece cadastrado como XYZ:

```text
https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}
```

### Bloqueio de COG sintético

Quando a referência é uma fonte externa real e o pipeline ainda não tem matches reais aprovados, o worker não gera `georeferenced_output.cog.tif`.

Nesses casos, o job termina como `failed` e gera apenas `job_report.json`, com campos como:

```json
{
  "artifact_origin": "no_synthetic_georeferencing_output",
  "geometric_status": "not_estimated",
  "matcher_used": null,
  "real_matches_count": 0
}
```

## Critérios de aceite

- Google/Bing exigem aceite de responsabilidade/licença.
- Bing não é renderizado como XYZ puro.
- Fonte externa real não gera COG placeholder.
- Testes CI continuam usando mocks/fixtures, sem baixar Google/Bing reais.

## Testes e smokes

```powershell
python scripts\smoke_sprint15_ui_sources.py
python scripts\smoke_sprint15_ui_batch_flow.py
python scripts\smoke_sprint15_real_source_guardrails.py
python -m pytest tests\integration\test_sprint15_real_source_guardrails.py -vv
```
