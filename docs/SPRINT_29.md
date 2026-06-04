# Sprint 29 — README objetivo e pacote final de validação local

## Objetivo

Transformar o README em um manual de implantação local, mantendo o histórico técnico em `docs/` e deixando o topo do repositório orientado a operação real.

## Alterações

- O README principal foi reorganizado como guia operacional curto.
- O histórico completo anterior ao Sprint 29 foi preservado em `docs/README_HISTORICO_SPRINTS.md`.
- Foram mantidos comandos oficiais para instalação, Redis/API/Celery, UI, IA opcional, modelos e validação local.
- A seção de troubleshooting foi reduzida aos problemas reais já observados no projeto.
- Foi adicionado o smoke `scripts/smoke_sprint29_readme_operational.py` para validar a presença das seções e comandos essenciais.

## Critérios de aceite

- README começa com instruções de operação local, não com histórico longo.
- Histórico técnico permanece acessível em `docs/`.
- README inclui comandos de modelos IA:
  - EfficientLoFTR em `models/efficientloftr/eloftr_outdoor.ckpt`;
  - MatchAnything em `models/matchanything_eloftr`;
  - check combinado via `scripts/check_ai_matchers.py --config .\ai_check_all_real.json`.
- README inclui a sequência final de validação local.
- O smoke Sprint 29 passa.

## Validação sugerida

```powershell
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts tests
node --check app/web/static/app.js
pytest --cov=app --cov-report=xml
python scripts/smoke_sprint29_readme_operational.py
```
