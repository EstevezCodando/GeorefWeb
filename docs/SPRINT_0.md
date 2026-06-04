# Sprint 0 — Fundação do repositório e CI

## Entregas implementadas

- Estrutura modular inicial em `app/`.
- API FastAPI com endpoint `/health`.
- Configuração central com `pydantic-settings` e variáveis `GEORREF_*`.
- Criação de diretórios de trabalho, uploads e artefatos.
- Testes mínimos de importação, healthcheck, configuração e diretório de job.
- `pyproject.toml` com dependências runtime e extras de desenvolvimento.
- GitHub Actions para `ruff`, `mypy` e `pytest` em Python 3.11 e 3.12.
- Dockerfile CPU básico.
- Docker Compose com API, Redis e Postgres/PostGIS.
- `.env.example`.

## Validação local feita neste pacote

```bash
python -m pytest -q
python -m compileall app tests -q
```

Resultado: 5 testes passaram.

`ruff` e `mypy` estão configurados no projeto e no GitHub Actions. A execução local nesta sessão não foi feita porque as ferramentas não estavam instaladas no ambiente base, mas elas serão instaladas no CI por `pip install -e ".[dev]"`.

## Próximo sprint sugerido

Sprint 1 — Domínio e contratos serializáveis:

- entidades `ImageAsset`, `ReferenceAsset`, `ReferenceContext`, `MatchSet`;
- DTOs Pydantic;
- GeoJSON/WKT com Shapely;
- CRS com PyProj;
- validações de bbox, área e CRS;
- regra de bloqueio para importações QGIS/PyQt no core.
