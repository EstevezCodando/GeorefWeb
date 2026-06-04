# Patch Sprint 18.2 — Recovery seguro, AOI explícita e progresso MBTiles

## Objetivo

Corrigir a UX/semântica de recuperação de falhas e melhorar o acompanhamento da criação de MBTiles para busca nacional/provável.

## Entregas

- Recovery por propagação indisponível para job individual falhado sem sementes.
- Relatórios de recovery não vazios mesmo quando a recuperação é recusada.
- UI oculta/desabilita botão de recovery quando não há lote recuperável.
- `job_report.json` inclui `aoi_report` com polígono original e bbox operacional.
- Cache MBTiles iniciado pela UI usa `run_async=true`.
- Barra de progresso MBTiles com polling automático.
- Textos da UI esclarecem que `Atualizar MBTiles` recarrega a lista e que índice visual é etapa de busca, não georreferenciamento.

## Limitação documentada

A UI envia o polígono desenhado, mas nesta versão as etapas tileadas usam o bbox operacional derivado do polígono. Máscara poligonal interna no matching fica para sprint posterior.

## Testes

- `scripts/smoke_sprint18_2_recovery_mbtiles_ui.py`
- `tests/integration/test_sprint18_2_recovery_mbtiles_ui.py`
