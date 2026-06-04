# Patch Sprint 15.2 — Busca fixture marcada como demo

## Objetivo

Evitar que a busca nacional fixture/demo seja apresentada como resultado real de localização provável.

Antes do patch, a UI podia exibir candidatos fixos como Brasília, Rio e Manaus mesmo quando a imagem não tinha relação com esses locais. Isso era útil para CI/smoke, mas enganoso para uso operacional.

## Correções implementadas

- A busca fixture é marcada como `demo`.
- A UI informa explicitamente que candidatos fixture são sintéticos.
- O fluxo normal exige índice real ou MBTiles indexado para busca operacional.
- Candidatos demo não devem ser usados como evidência real de localização.

## Critérios de aceite

- A UI não deve apresentar fixture como busca nacional real.
- O modo demo deve ser explícito.
- Testes antigos continuam podendo usar fixture para smoke/CI.

## Testes e smokes

```powershell
python scripts\smoke_sprint15_ui_sources.py
python scripts\smoke_sprint15_ui_batch_flow.py
python -m pytest tests\integration\test_sprint7_uploads_ui.py -vv
python -m pytest tests\e2e\test_sprint7_ui_playwright.py -vv
```
