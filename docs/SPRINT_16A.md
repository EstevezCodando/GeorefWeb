# Sprint 16A — Busca real por índice de referência tileado

## Objetivo

Substituir a busca provável baseada apenas em fixture/demo por uma busca real em índice de referência tileado.

A busca provável passa a aceitar uma fonte XYZ/quadkey/WMS/WMTS, uma AOI e um zoom. O sistema baixa/renderiza tiles controlados por limite, gera patches e descritores visuais, e compara uma imagem enviada pelo usuário contra esse índice.

## Escopo

Este sprint resolve localização provável visual. Ele não promete georreferenciamento final nem exportação de COG. A exportação de COG real fica condicionada a matching local, verificação geométrica forte e warp, implementados no Sprint 16B.

## Entregas

- Índice real por tiles a partir de AOI e fonte tileada.
- Validação de aceite de termos para fontes externas.
- Expansão de AOI em tiles por zoom.
- Limite `max_tiles` para evitar custo explosivo.
- Descritores visuais por patch.
- Busca de imagem real `upload://...` contra índice real.
- Resultados top-N com `real_reference_index=true` e `index_kind=real_tile_index`.
- CI/smokes com `mock://...`, sem acesso a Google/Bing reais.

## Endpoints

```http
POST /api/v1/location-search/indexes
POST /api/v1/location-search/jobs
```

## Exemplo de criação de índice real

```json
{
  "index_id": "google-aoi-z14",
  "mode": "real",
  "source_id": "google_satellite_xyz",
  "kind": "xyz",
  "accepted_terms": true,
  "bounds": {
    "minx": -48.2,
    "miny": -16.1,
    "maxx": -47.7,
    "maxy": -15.6,
    "crs": "EPSG:4326"
  },
  "zoom": 14,
  "max_tiles": 128
}
```

## Exemplo de busca

```json
{
  "index_id": "google-aoi-z14",
  "query_asset_uri": "upload://<upload_id>",
  "max_candidates": 5
}
```

## Resultado esperado

O resultado é uma lista de regiões candidatas com score visual. Esses candidatos são insumos para georreferenciamento posterior; não são georreferenciamento aprovado.

## Critérios de aceite

- Busca real não usa fixture salvo quando modo demo/teste é explícito.
- Brasil inteiro só é permitido se índice já estiver preparado.
- Google/Bing/custom exigem aceite quando aplicável.
- O sistema respeita AOI, zoom e `max_tiles`.
- CI não acessa provedores reais.

## Testes e smokes

```powershell
python scripts\smoke_sprint16_real_location_search.py
python -m pytest tests\unit\test_sprint16_real_location_search.py -vv
python -m pytest tests\integration\test_sprint16_location_search_api.py -vv
```
