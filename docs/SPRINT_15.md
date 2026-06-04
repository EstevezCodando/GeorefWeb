# Sprint 15 — UI operacional v2 com mapa real, lote e fontes validadas

## Objetivo

Substituir a UI mínima por uma interface operacional com mapa real, upload múltiplo, AOI desenhável/editável, fontes pré-cadastradas e acompanhamento por imagem, alinhada ao backend dos Sprints 0 a 14.

## Entregas

- UI `/ui/` com OpenLayers na área principal.
- Pan/zoom, desenho de bbox/AOI por mouse, edição e limpeza da AOI.
- Upload múltiplo com status por imagem.
- Catálogo de fontes em `GET /api/v1/reference-sources`.
- Validação de fonte em `POST /api/v1/reference-sources/validate`.
- Google Satellite pré-cadastrado como XYZ: `https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}`.
- Bing Satellite pré-cadastrado como quadkey: `http://ecn.t3.tiles.virtualearth.net/tiles/a{q}.jpeg?g=1`.
- Suporte core a templates quadkey `{q}`.
- Aviso e aceite explícito de responsabilidade do usuário para fontes externas.
- Busca de candidatos integrada ao mapa.
- Botão de recuperação de falhas quando há job ativo.
- Smoke tests do Sprint 15.

## Política Google/Bing

O webservice fornece conectores técnicos. O projeto não concede licença sobre dados de terceiros. O usuário é responsável por verificar termos, cache, download, redistribuição, derivados e limites dos provedores. Após aceite explícito no payload, o uso técnico da fonte é permitido pelo sistema. CI e testes automatizados não acessam provedores reais.

## Testes

```bash
python scripts/smoke_sprint15_ui_sources.py
python scripts/smoke_sprint15_ui_batch_flow.py
python -m pytest tests/unit/test_sprint15_reference_sources.py
python -m pytest tests/integration/test_sprint15_reference_sources_api.py
```
