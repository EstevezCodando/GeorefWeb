# Sprint 9 — Cache MBTiles e fontes WMS/WMTS/XYZ

## Objetivo

Reimplementar cache de referências como serviço seguro, testável e legalmente consciente, gerando MBTiles a partir de fontes WMS, WMTS ou XYZ configuradas pelo usuário.

## Entregas

- `TileSource` configurável pelo usuário.
- Suporte a fontes `xyz`, `wmts` e `wms`.
- `MBTilesWriter` com schema `metadata` e `tiles`.
- `TileCacheService` com validação, cotas e resumo.
- `TileFetcher` com User-Agent explícito, retry/backoff e validação de content-type.
- Rate limiting simples por intervalo mínimo entre requisições.
- Guardrail obrigatório de `accepted_terms=true`.
- Bloqueio de Google/Bing sem chave/licença própria declarada.
- Testes com tile server fake local.
- Smoke tests para cache aceito e guardrails.

## Decisões

O sistema não acessa Google, Bing, OSM ou qualquer fonte externa real em testes automatizados. CI usa servidor HTTP local fake.

Google Satellite e Bing Satellite são tratados como fontes restritas: não são padrão do sistema, não possuem URL hardcoded e só podem ser usados quando o usuário declara licença/termos e fornece chave própria.

## Critérios de aceite atendidos

- Nunca baixa tiles de Google/Bing em CI.
- Usuário precisa declarar responsabilidade/licença via `accepted_terms`.
- Sistema respeita limite de bbox/zoom/tamanho por `max_tiles` e `max_mb`.
- MBTiles gerado é lido pelo `MBTilesRenderer`.
- Tile server fake cobre caminho positivo.
- Testes cobrem quota excedida, content-type inválido, tile faltante e schema MBTiles.

## Smoke tests

```bash
python scripts/smoke_sprint9_tile_cache.py
python scripts/smoke_sprint9_tile_cache_guardrails.py
```

## Limitações

- Ainda não há endpoint HTTP dedicado para cache.
- Ainda não há tela de UI para cache.
- WMTS usa template `{z}/{x}/{y}`.
- WMS usa GetMap por tile para cache controlado.
