# Sprint 18.3 — Georreferenciamento real em lote, mosaico local e progresso por imagem

## Objetivo

Consolidar o fluxo real já existente antes da integração de IA pesada. Este sprint melhora o pipeline RootSIFT/FLANN + StrongGeometricVerifier, reduz tempo por imagem e torna o acompanhamento de jobs multi-imagem visível na UI.

## Entregas

- Processamento sequencial de múltiplas imagens com resultado por imagem (`per_image_results`).
- Progresso persistido no job (`result_payload.progress`) e eventos `georeference_progress`.
- UI com polling automático e barra de progresso do georreferenciamento.
- Otimização do matching com cache de features da imagem fonte.
- Redimensionamento controlado para matching e reescala da homografia para a resolução original.
- Candidatos em mosaico local 3x3 quando há tiles vizinhos disponíveis.
- Tentativa multi-zoom controlada no modo rigoroso.
- Diagnósticos operacionais por imagem quando o verificador rejeita todos os candidatos.

## Escopo deliberadamente fora

- Inferência real LightGlue/EfficientLoFTR/MatchAnything.
- Aceitação sem StrongGeometricVerifier.
- Relaxamento de guardrails de produção.

## Validação

```powershell
python -m ruff check .
python -m mypy app
python scripts\smoke_sprint18_3_batch_progress.py
python -m pytest tests\unit\test_sprint18_3_candidate_pipeline.py -vv
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=70
```
