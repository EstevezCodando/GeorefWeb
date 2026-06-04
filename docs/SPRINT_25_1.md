# Patch 25.1 — MatchAnything via Hugging Face/Transformers

## Objetivo

Adicionar suporte ao modelo Hugging Face `zju-community/matchanything_eloftr` no adapter experimental MatchAnything, sem depender do pacote Python clássico `matchanything`/`match_anything`.

## Modelo local esperado

O modelo deve estar disponível localmente antes do job. O sistema não baixa pesos automaticamente.

Estrutura recomendada:

```text
models/matchanything_eloftr/
  config.json
  model.safetensors
  preprocessor_config.json
```

Configuração recomendada:

```json
{
  "ai_enabled": true,
  "ai_policy": "diagnostic_only",
  "ai_matchers": ["matchanything"],
  "matchanything_weights_path": "models/matchanything_eloftr/model.safetensors",
  "matchanything_experimental": true,
  "matchanything_allow_auto_accept": false,
  "ai_max_pairs_per_image": 1,
  "ai_max_seconds_per_pair": 60,
  "ai_max_image_side": 768
}
```

`matchanything_weights_path` pode apontar para o arquivo `model.safetensors` ou para o diretório `models/matchanything_eloftr`.

## Backend suportado

O Patch 25.1 reconhece MatchAnything como disponível quando:

- `torch` está instalado;
- `transformers` está instalado;
- `safetensors` está instalado;
- `transformers.AutoImageProcessor` existe;
- `transformers.AutoModelForKeypointMatching` existe;
- os arquivos locais `config.json`, `model.safetensors` e `preprocessor_config.json` existem.

O adapter ainda mantém fallback para pacote clássico `matchanything`, `match_anything` ou `matchanything.models`, caso esse backend exista no ambiente.

## Guardrails preservados

- MatchAnything continua experimental.
- O modo recomendado continua sendo `diagnostic_only`.
- `matchanything_allow_auto_accept=false` por padrão.
- Mesmo com auto-accept explicitamente liberado, o `StrongGeometricVerifier` continua obrigatório.
- O adapter não baixa pesos durante jobs.
- O matcher não roda em `mode=fast` quando a política IA é desabilitada pelo parser.

## Verificação

```powershell
python scripts/check_ai_matchers.py --config ai_check_matchanything.json
python scripts/smoke_sprint25_matchanything_adapter.py --expect-unavailable
```

Com modelo real local:

```powershell
python scripts/smoke_sprint25_matchanything_adapter.py --run-real-matchanything --weights-path models/matchanything_eloftr/model.safetensors
```
