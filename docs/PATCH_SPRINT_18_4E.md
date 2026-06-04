### Patch Sprint 18.4e — recuperação de lote sem falsa execução quando não há sementes

O Patch 18.4e corrige a recuperação por propagação quando todas as imagens do lote falham. Antes, a UI permitia acionar **Tentar recuperar falhas usando sucessos do lote** mesmo quando `success_count = 0`, criando um job derivado com status de sucesso e artefatos diagnósticos vazios ou pouco informativos.

Principais mudanças:

- A UI só exibe o botão de recuperação quando o job original tem pelo menos uma imagem `succeeded` e pelo menos uma imagem `failed`.
- O backend valida a elegibilidade de recuperação com base em `per_image_results`, `success_count` e `failure_count`.
- Jobs de recuperação sem sementes elegíveis passam a terminar como `failed`, com `reason = no_eligible_seed_images`.
- O relatório de recuperação registra `eligible_seed_count` e `failed_image_count`, evitando falso positivo operacional.
- Os artefatos `recovery_report.json`, `recovery_graph.json` e `recovery_report.md` continuam sendo gerados quando a chamada é feita diretamente, mas agora descrevem explicitamente a indisponibilidade da recuperação.

Comandos de validação:

```powershell
python -m ruff check .
python -m mypy app
python scripts\smoke_sprint18_2_recovery_mbtiles_ui.py
python -m pytest tests\integration\test_sprint18_2_recovery_mbtiles_ui.py -vv
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=70
```
