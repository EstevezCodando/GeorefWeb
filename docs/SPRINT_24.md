# Sprint 24 — EfficientLoFTR Adapter and Semi-Dense Matching

## Objetivo

Adicionar `efficientloftr` como matcher IA semi-denso opcional para casos em que RootSIFT/FLANN e LightGlue não produzem correspondências suficientes ou espacialmente estáveis.

O matcher continua sendo apenas um gerador de correspondências candidatas. Nenhum resultado IA é aceito sem passar pelo `StrongGeometricVerifier`.

## Arquivos principais

```text
app/core/ai_matching/efficientloftr_adapter.py
app/core/ai_matching/config.py
app/core/ai_matching/registry.py
app/core/ai_matching/install_check.py
app/core/ai_matching/diagnostics.py
scripts/check_ai_matchers.py
scripts/smoke_sprint24_efficientloftr_adapter.py
```

## Configuração

```json
{
  "ai_enabled": true,
  "ai_policy": "cascade",
  "ai_matchers": ["lightglue", "efficientloftr"],
  "efficientloftr_weights_path": "models/efficientloftr/outdoor.ckpt",
  "efficientloftr_max_image_side": 1280,
  "efficientloftr_max_matches": 3000,
  "efficientloftr_confidence_threshold": 0.2,
  "efficientloftr_spatial_nms_px": 12,
  "ai_max_seconds_per_pair": 45,
  "ai_max_pairs_per_image": 2,
  "ai_acceptance_requires_strong_verifier": true
}
```

## Execução

EfficientLoFTR só roda quando todos estes critérios são satisfeitos:

- `ai_enabled=true`;
- `ai_policy` permite IA;
- `efficientloftr` está em `ai_matchers`;
- a tentativa clássica anterior foi rejeitada por motivo compatível com `ai_run_after_reasons`;
- o rank do candidato está dentro dos limites configurados;
- `efficientloftr_weights_path` existe;
- PyTorch e o pacote/repositório EfficientLoFTR estão disponíveis.

Se pesos ou dependências faltarem, a tentativa retorna `ai_unavailable` e o job não quebra.

## Guardrails

- Não há download automático de pesos.
- Não há dependência pesada obrigatória no backend principal.
- Imports pesados ocorrem apenas dentro do adapter.
- `mode=fast` continua desabilitando IA.
- Matches semi-densos são filtrados por confiança, limite total e NMS espacial.
- Distribuição espacial é registrada em `density_grid.json`.
- `spatially_clustered_matches` entra em warnings quando a distribuição dos matches é concentrada demais.
- Aceite produtivo continua exigindo `StrongGeometricVerifier`.

## Artefatos diagnósticos

Quando `ai_save_diagnostics=true`, uma tentativa EfficientLoFTR gera:

```text
attempt_diagnostics/
  attempt_XXX_ai_efficientloftr_matches.json
  attempt_XXX_ai_efficientloftr_matches.geojson
  attempt_XXX_ai_efficientloftr_visual.jpg
  attempt_XXX_ai_efficientloftr_density_grid.json
  attempt_XXX_ai_efficientloftr_metadata.json
```

O `metadata.json` inclui:

```json
{
  "sprint": "24",
  "matcher": "efficientloftr",
  "model_name": "efficientloftr_outdoor",
  "model_path": "models/efficientloftr/outdoor.ckpt",
  "raw_match_count": 2300,
  "filtered_match_count": 640,
  "confidence_threshold": 0.2,
  "spatial_nms_px": 12,
  "spatially_clustered_matches": false
}
```

## Verificação de instalação

```powershell
python scripts/check_ai_matchers.py
```

O comando não carrega o modelo e não executa inferência. Ele apenas reporta dependências, caminho de pesos e disponibilidade.

## Smoke tests

Sem EfficientLoFTR instalado ou sem pesos locais:

```powershell
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts
python scripts/check_ai_matchers.py
python scripts/smoke_sprint24_efficientloftr_adapter.py --expect-unavailable
```

Com dependências e pesos locais:

```powershell
python scripts/smoke_sprint24_efficientloftr_adapter.py --run-real-efficientloftr --weights-path models/efficientloftr/outdoor.ckpt
```
