# Sprint 13 — Busca nacional por localização provável

## Objetivo

Implementar a base técnica para descoberta de regiões candidatas no Brasil sem renderizar o país inteiro a cada consulta. A busca usa um `ReferenceIndex` pré-computado com patches/tiles, descritores globais simples e ranking top-N.

## Componentes implementados

- `app/core/search/types.py`: contratos de índice, patch, candidato e resultado.
- `app/core/search/index.py`: pipeline de indexação de patches e armazenamento de descritores em `.npy`.
- `app/core/search/service.py`: busca top-N em índice preparado, cache hit/miss e estimativa de custo.
- `app/core/search/exports.py`: export GeoJSON e GPKG de candidatos.
- `app/application/location_search.py`: registro em memória para índice fixture reutilizável.
- `app/api/location_search.py`: endpoints mínimos de indexação e busca.
- UI atualizada com upload múltiplo, acompanhamento básico por imagem, fontes de referência cadastradas e painel simples de candidatos.

## Endpoints

```http
POST /api/v1/location-search/indexes
POST /api/v1/location-search/jobs
```

## Guardrails

- Brasil inteiro exige índice preparado.
- O resultado informa `rendered_whole_brazil=false` quando usa índice.
- Testes usam somente patches fake/fixture.
- Google Satellite e Bing Satellite aparecem como opções cadastradas na UI, mas com aviso de chave/licença/termos do usuário.
- CI não acessa Google, Bing, OSM nem serviços externos reais.

## Smoke tests

```bash
python scripts/smoke_sprint13_location_search.py
python scripts/smoke_sprint13_location_search_guardrails.py
```

## Limitações

- FAISS/HNSW ainda é opcional/futuro; o Sprint 13 usa busca linear sobre descritores pequenos.
- PostGIS real ainda não é obrigatório no core; bbox e candidatos são serializáveis para posterior persistência.
- A UI de candidatos é um mapa simplificado, não MapLibre/OpenLayers completo.
- O pipeline usa descritores globais simples para validar arquitetura; embeddings neurais reais entram depois.
