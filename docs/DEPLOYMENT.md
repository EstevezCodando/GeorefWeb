# Guia de Implantação — Georref Webservice

---

## 1. Pré-requisitos

| Dependência      | Versão mínima | Necessário em              |
|---|---|---|
| Docker           | 24.x          | Produção e dev             |
| Docker Compose   | 2.20          | Produção e dev             |
| Python           | 3.11          | Desenvolvimento local      |
| PostgreSQL       | 16 + PostGIS 3| Produção (ou JSON em dev)  |
| Redis            | 7.x           | Sempre (broker Celery)     |

---

## 2. Quick Start (Docker Compose)

```bash
# 1. Clonar e configurar
cp .env.example .env
# Editar .env — especialmente POSTGRES_PASSWORD

# 2. Subir todos os serviços
docker compose up

# 3. Verificar saúde
curl http://localhost:8000/health
# → {"status": "ok", "service": "georref", "environment": "local"}

# 4. Acessar UI
# Abrir http://localhost:8000/ui/
```

---

## 3. Variáveis de Ambiente

Todas as variáveis usam o prefixo `GEORREF_`. Definidas em `app/core/config.py`.

### 3.1 Infraestrutura

| Variável                          | Padrão                                        | Descrição                          |
|---|---|---|
| `GEORREF_ENV`                     | `local`                                       | Ambiente lógico                    |
| `GEORREF_API_HOST`                | `0.0.0.0`                                     | Host de bind da API                |
| `GEORREF_API_PORT`                | `8000`                                        | Porta HTTP                         |
| `GEORREF_DATABASE_URL`            | `postgresql://georref:georref@localhost:5432/georref` | PostgreSQL DSN         |
| `GEORREF_REDIS_URL`               | `redis://localhost:6379/0`                    | Redis DSN                          |
| `GEORREF_JOB_REPOSITORY_BACKEND` | `json`                                        | `json` (dev) ou `postgres` (prod)  |
| `POSTGRES_PASSWORD`               | `georref_dev_only`                            | Senha do PostgreSQL no Docker      |

### 3.2 Diretórios

| Variável                  | Padrão        | Descrição                              |
|---|---|---|
| `GEORREF_WORKDIR`         | `workdir`     | Diretório de trabalho por job          |
| `GEORREF_UPLOAD_DIR`      | `uploads`     | Uploads de imagens                     |
| `GEORREF_ARTIFACT_DIR`    | `artifacts`   | Artefatos gerados (COG, GeoJSON, etc.) |
| `GEORREF_BACKUP_DIR`      | `backups`     | Backups operacionais                   |
| `GEORREF_MBTILES_DIR`     | `mbtiles`     | Cache de tiles MBTiles                 |
| `GEORREF_AI_MODEL_DIR`    | `models`      | Pesos de modelos IA                    |

### 3.3 Limites e Políticas

| Variável                             | Padrão | Descrição                              |
|---|---|---|
| `GEORREF_MAX_UPLOAD_SIZE_MB`         | `100`  | Tamanho máximo de upload por arquivo   |
| `GEORREF_RATE_LIMIT_REQUESTS`        | `60`   | Requisições por janela                 |
| `GEORREF_RATE_LIMIT_WINDOW_SECONDS`  | `60`   | Janela de rate limiting em segundos    |
| `GEORREF_ARTIFACT_RETENTION_DAYS`    | `30`   | Retenção de artefatos antes de expirar |

### 3.4 IA (Opcionais)

| Variável                          | Padrão       | Descrição                              |
|---|---|---|
| `GEORREF_AI_ENABLED`              | `false`      | Ativa matchers IA opcionais            |
| `GEORREF_AI_DEVICE`               | `cpu`        | `cpu`, `cuda`, `cuda:0`, `mps`         |
| `GEORREF_AI_MATCHERS`             | `lightglue,efficientloftr,matchanything` | Matchers habilitados |
| `GEORREF_LIGHTGLUE_MODEL_PATH`    | `null`       | Caminho do modelo LightGlue            |
| `GEORREF_EFFICIENTLOFTR_MODEL_PATH` | `null`     | Caminho do modelo EfficientLoFTR       |
| `GEORREF_MATCHANYTHING_MODEL_ID`  | `zju-community/matchanything_eloftr` | HuggingFace model ID |

### 3.5 Segurança e Modos

| Variável                              | Padrão | Descrição                                      |
|---|---|---|
| `GEORREF_PRODUCTION_HARDENING_ENABLED` | `true` | Ativa separação produção/demo                 |
| `GEORREF_ALLOW_SYNTHETIC_DEMO`         | `false`| Permite fixtures sintéticas (somente testes)  |
| `GEORREF_ENABLE_DEMO_INDEXES`          | `false`| Permite índices fixture (somente testes)      |
| `GEORREF_ALLOW_AOI_FALLBACK`           | `false`| Permite fallback de AOI sintética             |

### 3.6 Recovery Defaults

| Variável                                          | Padrão                    |
|---|---|
| `GEORREF_RECOVERY_MODE`                           | `bootstrap_intralote`     |
| `GEORREF_RECOVERY_MAX_ATTEMPTS_PER_IMAGE`         | `72`                      |
| `GEORREF_RECOVERY_MAX_CLASSICAL_ATTEMPTS_PER_IMAGE` | `64`                    |
| `GEORREF_RECOVERY_DIAGNOSTIC_ARTIFACTS`           | `true`                    |
| `GEORREF_RECOVERY_MIN_CANDIDATES`                 | `8`                       |

### 3.7 Celery / Teste

| Variável                          | Padrão  | Descrição                                         |
|---|---|---|
| `GEORREF_CELERY_TASK_ALWAYS_EAGER` | `false` | Executa tarefas síncronas (somente testes/smoke) |

---

## 4. Topologia Docker Compose

```yaml
services:
  api:      # FastAPI + Uvicorn — porta 8000
  worker:   # Celery worker — sem porta exposta
  redis:    # Redis 7 Alpine — porta 6379
  postgres: # PostGIS 16 — porta 5432
```

### Volumes persistentes

| Volume              | Montado em       | Conteúdo                          |
|---|---|---|
| `georref-data`      | `/data`          | Workdir, uploads, artefatos, MBTiles |
| `georref-postgres`  | PostgreSQL data dir | Dados do banco                 |

---

## 5. Escalamento Horizontal

### Workers adicionais

```bash
# Subir 3 workers em paralelo
docker compose up --scale worker=3
```

Cada worker é stateless — competem pelo mesmo Redis broker. O job locking é garantido pelo status `RUNNING` no repositório.

### Workers GPU

Para habilitar IA com GPU, use uma imagem com CUDA e configure:

```env
GEORREF_AI_ENABLED=true
GEORREF_AI_DEVICE=cuda
GEORREF_LIGHTGLUE_MODEL_PATH=/models/lightglue.pt
GEORREF_EFFICIENTLOFTR_MODEL_PATH=/models/efficientloftr.pt
```

E no `docker-compose.yml` do worker:
```yaml
deploy:
  resources:
    reservations:
      devices:
        - capabilities: [gpu]
```

---

## 6. Desenvolvimento Local (sem Docker)

```bash
# Instalar dependências
pip install -e ".[dev]"

# Configurar variáveis
export GEORREF_JOB_REPOSITORY_BACKEND=json
export GEORREF_CELERY_TASK_ALWAYS_EAGER=true
export GEORREF_PRODUCTION_HARDENING_ENABLED=false

# Iniciar API
uvicorn app.main:app --reload

# Rodar testes
pytest tests/unit/ -v
pytest tests/integration/ -v
```

---

## 7. Verificações de Saúde

```bash
# API
curl http://localhost:8000/health

# AI matchers
curl http://localhost:8000/api/v1/ai-matching/status

# Dashboard operacional
curl http://localhost:8000/api/v1/ops/dashboard
```
