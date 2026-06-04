# Sprint 7 — UI web mínima

Data: 2026-05-24

## Objetivo

Disponibilizar uma interface web mínima para que usuários não técnicos consigam executar o fluxo inicial de georreferenciamento sem depender da documentação técnica ou do QGIS.

## Entregas implementadas

- UI estática servida pelo FastAPI em `/ui/`.
- Redirecionamento de `/` para `/ui/`.
- Upload de imagens via `POST /api/v1/uploads/images`.
- Formulário de georreferenciamento com:
  - upload de imagens;
  - mapa simplificado para desenho de AOI;
  - seleção de referência por tipo e URI;
  - modo rápido, equilibrado ou rigoroso;
  - criação de job;
  - lista de jobs;
  - tela de resultado;
  - visualização simplificada de overlay e matches;
  - links de download de artefatos.
- Estados de erro amigáveis na interface.
- Aviso visual para status `needs_review`.
- Testes de integração para UI e upload.
- Teste e2e com Playwright usando criação de job mockada.
- Smoke test manual `scripts/smoke_sprint7_ui.py`.

## Arquivos principais

```text
app/api/uploads.py
app/main.py
app/web/static/index.html
app/web/static/styles.css
app/web/static/app.js
tests/integration/test_sprint7_uploads_ui.py
tests/e2e/test_sprint7_ui_playwright.py
scripts/smoke_sprint7_ui.py
```

## Endpoints adicionados

```http
POST /api/v1/uploads/images
```

Resposta:

```json
{
  "upload_id": "...",
  "asset_uri": "upload://...",
  "filename": "fixture.png",
  "content_type": "image/png",
  "size_bytes": 1234
}
```

## Como rodar localmente

```bash
python -m uvicorn app.main:app --reload
```

Acesse:

```text
http://127.0.0.1:8000/ui/
```

## Smoke test

Com a API rodando:

```bash
python scripts/smoke_sprint7_ui.py
```

O script valida:

- tela `/ui/` servida;
- upload de imagem fixture;
- criação de job pela API;
- consulta de status;
- listagem de artefatos.

## Testes automatizados

```bash
python -m pytest tests/integration/test_sprint7_uploads_ui.py
python -m pytest tests/e2e/test_sprint7_ui_playwright.py
```

No CI, o Chromium do Playwright é instalado antes da suíte de testes. Em ambiente local sem Chromium, o teste e2e é pulado com mensagem explícita.

## Critérios de aceite cobertos

- Usuário consegue seguir o fluxo em uma página web única.
- Não há elementos de QGIS/PyQt na UI.
- Estados de erro são exibidos em linguagem simples.
- Status `needs_review` aparece como aviso explícito.
- Upload de fixture é testado.
- Criação de job mockada é validada com Playwright.
- Tela de resultado renderiza job e artefato.

## Limitações conhecidas

- O mapa é um componente simplificado, ainda sem MapLibre/OpenLayers.
- O desenho de AOI usa uma bbox sintética de teste.
- A visualização de overlay/matches é diagnóstica, não renderiza ainda o COG real no browser.
- Ainda não há autenticação, cotas, histórico persistente por usuário ou edição manual de GCPs.
- O job continua usando o processamento sintético do Sprint 6 para artefatos, até integração completa com pipeline real.
