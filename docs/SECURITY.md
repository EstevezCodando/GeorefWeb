# Segurança — Georref Webservice

---

## 1. Modelo de Ameaças

### Superfície de ataque

| Vetor                | Risco                                          | Mitigação                            |
|---|---|---|
| Path traversal via nomes de arquivo | Leitura/escrita fora do diretório permitido | `Path(name).name` + `resolve().relative_to()` |
| Upload de arquivo malicioso | Malware no servidor | Validação MIME + tamanho; hook antivírus opcional |
| SSRF via template de tile URL | Acesso a recursos internos | `validate_reference_selection()` valida URLs |
| Abuso de rate limit | DoS por volume de requests | `FixedWindowRateLimiter` por IP/usuário |
| Injeção SQL | Acesso não autorizado ao banco | Todas as queries usam `psycopg3` parametrizado |
| Credenciais expostas | Acesso indevido ao banco | Senhas apenas em env vars; `.env` no `.gitignore` |
| Artefatos sintéticos em produção | Resultados falsos aceitos como reais | `production_safe=False` nos matchers fake; hardening flags |

---

## 2. Mitigações Implementadas

### 2.1 Path Traversal

**Padrão de sanitização** aplicado em todos os caminhos derivados de input do usuário:

```python
# Correto — usado em artifact_storage.py, location_search.py, tile_cache.py
safe_name = Path(user_input).name  # Remove todos os componentes de diretório
if not safe_name:
    raise ValueError("Nome inválido")
path = base_dir / safe_name
path.resolve().relative_to(base_dir.resolve())  # Garante que está sob base_dir
```

**Locais onde aplicado:**
- `app/infra/artifact_storage.py` — `_sanitize_name()` em `resolve()`, `write_json()`, `write_text()`
- `app/api/location_search.py` — `mbtiles_name`, `previous_gpkg_name`, upload de GPKG
- `app/api/tile_cache.py` — `_safe_mbtiles_path()`

### 2.2 Upload de Arquivos

```python
# app/api/uploads.py
# Limite de tamanho por chunk
while chunk := await file.read(1024 * 1024):  # 1MB por vez
    size += len(chunk)
    enforce_upload_size(size, max_size_bytes)
    output.write(chunk)

# Arquivo armazenado em subdiretório UUID — isolamento por upload
directory = upload_dir / "images" / str(uuid4())
```

### 2.3 Validação de Fonte de Referência

`validate_reference_selection()` em `app/core/reference_sources.py`:
- Rejeita URLs não registradas no catálogo sem `accepted_terms`
- Bloqueia fontes sintéticas quando `production_hardening_enabled=True`
- Valida CRS e tipo de fonte (`xyz`, `wms`, `wmts`, `mbtiles`)

### 2.4 SQL Parameterizado

**100% das queries** no `PostgresJobRepository` usam parâmetros posicionais do psycopg3:

```python
cursor.execute(
    "INSERT INTO jobs (...) VALUES (%s, %s, %s, ...)",
    (job.job_id, job.kind.value, ...)  # Sempre separado do SQL
)
```

**Zero string concatenação** em SQL detectada na codebase.

### 2.5 Rate Limiting

`FixedWindowRateLimiter` em `app/core/security/limits.py`:
- Configurable via `GEORREF_RATE_LIMIT_REQUESTS` e `GEORREF_RATE_LIMIT_WINDOW_SECONDS`
- Por padrão: 60 requests / 60 segundos por cliente

### 2.6 Flags de Hardening

| Flag                              | Valor prod | Efeito                                          |
|---|---|---|
| `GEORREF_PRODUCTION_HARDENING_ENABLED` | `true` | Bloqueia caminhos demo/sintéticos na API     |
| `GEORREF_ALLOW_SYNTHETIC_DEMO`    | `false`    | Proíbe `_generate_sprint6_artifacts()` em prod |
| `GEORREF_ENABLE_DEMO_INDEXES`     | `false`    | Proíbe `build_fixture_index()` na API           |
| `GEORREF_ALLOW_AOI_FALLBACK`      | `false`    | Proíbe fallback de AOI com bounds sintéticos    |

### 2.7 Redação de Logs

`app/core/security/redaction.py` remove tokens e credenciais de mensagens de log antes de registrar eventos.

---

## 3. Riscos Conhecidos e Aceitos

### 3.1 Sem Autenticação HTTP

**Risco:** Qualquer cliente na rede pode criar jobs, consumir artefatos e acessar o dashboard.  
**Decisão:** O serviço é projetado para operar em rede privada (Docker network, VPN, k8s namespace). A autenticação é responsabilidade da camada de infraestrutura (proxy reverso, API Gateway).  
**Mitigação recomendada para produção:** Colocar um Nginx/Traefik com autenticação básica ou JWT à frente.

### 3.2 URL Template de Tile Server

**Risco:** O campo `url_template` é passado para um cliente HTTP sem validação de host.  
**Limitação atual:** A validação existe apenas para fontes registradas no catálogo. URLs customizadas com `kind=xyz` passam sem whitelist de hosts.  
**Recomendação:** Em produção, habilitar `production_hardening_enabled=True` e usar somente fontes pré-registradas.

### 3.3 Celery sem TLS no Redis

**Risco:** Tarefas Celery trafegam em texto plano entre API e Worker.  
**Recomendação:** Usar Redis com TLS em produção ou garantir que a comunicação ocorre apenas na rede privada do cluster.

---

## 4. Checklist de Segurança para Deploy em Produção

- [ ] `POSTGRES_PASSWORD` definida como senha forte (não `georref_dev_only`)
- [ ] `GEORREF_PRODUCTION_HARDENING_ENABLED=true`
- [ ] `GEORREF_ALLOW_SYNTHETIC_DEMO=false`
- [ ] `GEORREF_ENABLE_DEMO_INDEXES=false`
- [ ] Proxy reverso com autenticação à frente da API
- [ ] Redis acessível apenas na rede interna (sem exposição de porta 6379)
- [ ] PostgreSQL acessível apenas na rede interna
- [ ] Volume de artefatos com permissões restritas (não world-readable)
- [ ] `.env` não commitado no git (verificar `.gitignore`)
- [ ] Modelos IA armazenados em caminho não acessível via HTTP
