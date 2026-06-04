# Guia de Contribuição — Georref Webservice

---

## 1. Filosofia de Código

> **Simples, direto e verificável.** Prefira código que um novo membro da equipe consiga entender em 5 minutos sem perguntar a ninguém.

- **Explícito > implícito**: nomes descritivos, docstrings em classes públicas, tipos anotados em 100% do código
- **Imutabilidade no domínio**: objetos de `app/domain/` sempre `frozen=True`; mutations via builder methods
- **Sem fallbacks silenciosos**: falhas devem ser explícitas — nunca retornar `None` onde uma exceção é mais adequada
- **Sem acesso a arquivo sem sanitização**: qualquer path derivado de input externo passa por `Path(x).name` + `resolve().relative_to()`

---

## 2. Estrutura de Pastas

```
app/
├── api/            # Routers FastAPI — apenas HTTP glue, sem lógica de negócio
├── application/    # Serviços de caso de uso — orquestra domain + core + infra
├── core/           # Algoritmos reutilizáveis — sem conhecimento de HTTP ou jobs
├── domain/         # Entidades imutáveis — sem dependência de frameworks
├── infra/          # Implementações concretas de I/O (DB, FS)
└── workers/        # Entry points Celery — delega para application/core/infra
```

**Regra de dependência estrita**: ver `docs/ARCHITECTURE.md` seção 2.

---

## 3. Convenções de Nomenclatura

| Categoria             | Padrão                                     | Exemplo                         |
|---|---|---|
| Módulos privados      | Underscore prefix                          | `_adapter_utils.py`             |
| Funções privadas      | Underscore prefix                          | `_sanitize_name()`              |
| Dataclasses domínio   | PascalCase                                 | `JobRecord`, `MatchSet`         |
| Enums                 | PascalCase + membros UPPER_SNAKE           | `JobStatus.QUEUED`              |
| Constantes de módulo  | UPPER_SNAKE                                | `_EFFICIENTLOFTR_MODEL_CACHE`   |
| Settings fields       | snake_case (sem prefixo GEORREF_)          | `max_upload_size_mb`            |
| Test functions        | `test_` + comportamento esperado em inglês | `test_sanitize_name_rejects_traversal` |

---

## 4. Tipagem

- **100% de anotações de tipo** — `mypy --strict` deve passar sem erros
- `from __future__ import annotations` em todos os arquivos Python
- Prefer `tuple[X, ...]` a `list[X]` para coleções imutáveis de retorno
- `NDArray[np.uint8]` em vez de `np.ndarray` para arrays numpy
- Evite `Any` exceto em adapters de bibliotecas terceiras que não têm stubs

```python
# Correto
def resolve(self, job_id: str, name: str) -> Path: ...

# Errado
def resolve(self, job_id, name):  # sem anotações
```

---

## 5. Docstrings

**Obrigatório** para:
- Todos os módulos (module-level docstring)
- Todas as classes públicas
- Todos os métodos públicos com comportamento não-óbvio

**Formato preferido** (sem seções Sphinx/Google desnecessárias para funções simples):

```python
def build_candidates(source_xy, reference_xy, scores, *, source_scale, reference_scale):
    """Constrói tupla de MatchCandidate a partir de coordenadas e scores normalizados."""
    ...
```

Para funções complexas com invariantes:
```python
def georeference_from_patch_inputs(config: CandidateGeoreferenceConfig) -> CandidateGeoreferenceResult:
    """Executa o loop de tentativas de georreferenciamento por patch.

    Para cada patch candidato (ordenados por score visual decrescente),
    tenta matching clássico (RootSIFT + FLANN) seguido de verificação
    geométrica (RANSAC + StrongVerifier). Se falhar e IA estiver habilitada,
    tenta com o AI runner configurado.

    Retorna no primeiro patch aceito, ou CandidateGeoreferenceFailure se
    todos os patches dentro do budget falharem.
    """
```

---

## 6. Testes

### Estrutura

```
tests/
├── unit/           # Testa uma função/classe isolada; sem I/O real
├── integration/    # Testa via API ou com banco/filesystem real
└── e2e/            # Playwright — testa a UI no browser
```

### Requisitos por PR

- Cada nova função pública em `app/application/` ou `app/core/` deve ter pelo menos 1 teste unitário
- Cada novo endpoint em `app/api/` deve ter pelo menos 1 teste de integração
- Testes **não** podem importar de `app.core.ai_matchers` (módulo legado removido)
- Testes de camada de domínio **não** podem importar de `app.infra` ou `app.api`

### Execução

```bash
# Unitários
pytest tests/unit/ -v

# Integração
pytest tests/integration/ -v

# Com cobertura
pytest --cov=app --cov-report=term-missing

# Smoke tests
python scripts/smoke_sprint10_ai_matchers.py
python scripts/check_ai_install.py
```

---

## 7. Exceções

**Proibido:**
```python
# Nunca
except Exception:
    pass  # swallow silenciosamente

except Exception as exc:
    return some_default  # a menos que seja safety net documentada com comentário
```

**Correto:**
```python
# Capturar somente as exceções esperadas
except (OSError, ValueError) as exc:
    return None  # cache miss — arquivo corrompido, será regenerado

# Para safety nets no topo de pipelines, incluir o tipo
except Exception as exc:
    exc_type = type(exc).__name__
    return _fail_job(job, storage, reason=f"({exc_type}) {exc}")
```

---

## 8. Padrão de Commits

```
<tipo>(<escopo>): <mensagem imperativa curta>

[corpo opcional — explica o porquê, não o quê]

[issue/sprint opcional: Sprint-32, Fix-#123]
```

**Tipos:**
- `feat`: nova funcionalidade
- `fix`: correção de bug
- `refactor`: refatoração sem mudança de comportamento
- `docs`: somente documentação
- `test`: adição/correção de testes
- `chore`: mudanças de CI, build, config

**Exemplos:**
```
fix(api): corrigir path traversal em mbtiles_name via Path().name

security(infra): adicionar DuplicateJobError e tratamento de UniqueViolation

refactor(workers): split tasks.py em 9 sub-módulos por responsabilidade

docs(arch): adicionar ARCHITECTURE.md e DOMAIN_MODEL.md
```

---

## 9. Checklist de PR

Antes de abrir um Pull Request:

- [ ] `mypy --strict app/` passa sem erros novos
- [ ] `ruff check app/` passa sem erros novos
- [ ] `pytest tests/unit/ tests/integration/ -v` passa 100%
- [ ] Novos arquivos Python têm module-level docstring
- [ ] Nenhuma dependência nova para `app.core.ai_matchers` (removido)
- [ ] Nenhum `except Exception: pass` sem comentário explicativo
- [ ] Nenhum path de arquivo sem sanitização `Path(x).name`
- [ ] Se novo endpoint: adicionado em `docs/API_REFERENCE.md`
- [ ] Se nova entidade de domínio: adicionada em `docs/DOMAIN_MODEL.md`
- [ ] `git diff --stat` revisado para não incluir `.env` ou arquivos de modelo

---

## 10. Ambiente de Desenvolvimento

```bash
# Setup
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
.venv\Scripts\activate     # Windows

pip install -e ".[dev]"

# Linting
ruff check app/ tests/
mypy --strict app/

# Formatar
ruff format app/ tests/
```
