# Histórico técnico consolidado até o Sprint 28

Este arquivo preserva o README completo anterior ao Sprint 29. O README principal passou a ser um manual operacional curto para instalação, uso local e validação.

# Georref SaaS

Base modular do SaaS de georreferenciamento automático de imagens antigas, imagens não georreferenciadas e lotes de imagens com referência raster/tileada local ou externa.

Este repositório contém a implementação validada dos **Sprints 0 a 28**, incluindo os patches operacionais dos Sprints 15, 18, 19, a consolidação do **Sprint 20**, o início do **Sprint 21.x** com AOI automatizada por imagem, os **Sprints 22 a 25/25.1** de IA diagnóstica/LightGlue/EfficientLoFTR/MatchAnything, o **Sprint 26** de fechamento demo/mock e o **Sprint 27** de robustez/otimização de IA e o **Sprint 28** de tutorial operacional full-screen:

- **Sprint 0 — Fundação do repositório e CI**
- **Sprint 1 — Domínio e contratos serializáveis**
- **Sprint 2 — Núcleo clássico de georreferenciamento**
- **Sprint 3 — Renderização de referência independente de QGIS**
- **Sprint 4 — ReferenceContext e lote eficiente**
- **Sprint 5 — API assíncrona e fila de jobs**
- **Sprint 6 — Exportação COG, GeoJSON e GPKG**
- **Sprint 7 — UI web mínima**
- **Sprint 8 — Mosaico não georreferenciado v2**
- **Sprint 9 — Cache MBTiles e fontes WMS/WMTS/XYZ**
- **Sprint 10 — Matchers IA isolados**
- **Sprint 11 — Verificador geométrico forte**
- **Sprint 12 — Recuperação iterativa de falhas por propagação de referência do lote**
- **Sprint 13 — Busca nacional por localização provável**
- **Sprint 14 — Observabilidade, custos e segurança operacional**
- **Sprint 15 — UI operacional v2 com mapa real, lote e fontes validadas**
- **Patch Sprint 15.1 — Fontes reais, quadkey Bing e bloqueio de COG sintético**
- **Patch Sprint 15.2 — Busca fixture marcada como demo e não-real**
- **Sprint 16A — Busca real por índice de referência tileado**
- **Sprint 16B — Georreferenciamento real a partir de candidatos e exportação de COG real**
- **Sprint 17 — Cache MBTiles persistente e busca provável multi-imagem**
- **Sprint 18 — Separação Produção/Demo e hardening operacional**
- **Patch Sprint 18.1 — UI/UX de referência local, AOI e escala final**
- **Patch Sprint 18.2 — Recovery seguro, AOI explícita e progresso MBTiles**
- **Sprint 18.3 — Georreferenciamento real em lote, mosaico local, multi-zoom e progresso por imagem**
- **Patch Sprint 18.4 — AOI Web Mercator, referência MBTiles local e nomes de saída**
- **Patch Sprint 18.4b — Web Mercator operacional, GPKG e consenso espacial na UI**
- **Patch Sprint 18.4c — EPSG:3857 nativo, UI de jobs e correções Google/Bing/MBTiles**
- **Patch Sprint 18.4d — separação referência final vs. MBTiles de busca e área AOI em km²**
- **Patch Sprint 18.4e — recuperação de lote sem falsa execução quando não há sementes**
- **Patch Sprint 18.4f — MBTiles no mapa, grade MI 100k, z15 padrão, cache cancelável e correção MBTiles/QGIS**
- **Sprint 19 — Pré-processamento de matching, mosaico 3x3/5x5, cache de features e relatório comparativo**
- **Sprint 19.1 — ajustes de saída COG, referência efetiva e UI de camadas**
- **Sprint 19.2 — retry robusto em lote, AOI ampla e ambiente local**
- **Sprint 19.3 — hardening de tipagem, busca nacional e compatibilidade estática**
- **Patch Sprint 19.3a — limpeza Ruff no retry de georreferenciamento candidato**
- **Sprint 19.4 — pacote ZIP de artefatos, progresso UI, timestamps e memória espacial**
- **Patch Sprint 19.4a — progresso granular, cancelamento de job e hardening da UI durante processamento**
- **Patch Sprint 19.4b — diagnóstico das melhores falhas e revisão da busca nacional/GPKG**
- **Patch Sprint 19.4c — limpeza de runtime, status de indexação visual e ajustes de layout**
- **Patch Sprint 19.4e — retomada de índices visuais e clarificação de GPKG prévio**
- **Patch Sprint 19.4f — overlays acima da AOI, tutorial expandido e persistência JSON tolerante a lock**
- **Sprint 20 — consolidação 19.4g/19.5, guarda WMS antes de criar job e README atualizado**
- **Sprint 21 — modos Diagnóstico e Bootstrap intralote**
- **Patch Sprint 21.1 — serviço puro de derivação de AOI automatizada por imagem**
- **Patch Sprint 21.2 — endpoint de prévia das AOIs automatizadas por imagem**
- **Patch Sprint 21.3 — UI pós-consenso para gerar, visualizar e aplicar AOIs automatizadas**
- **Patch Sprint 21.4 — worker usa AOI operacional por imagem com fallback auditável**
- **Patch Sprint 21.5 — filtro espacial MBTiles por AOI operacional**
- **Patch Sprint 21.6 — exportação final e auditoria das AOIs automatizadas**
- **Patch Sprint 21.7 — documentação consolidada, smoke test e fechamento do Sprint 21.x**
- **Sprint 22 — AI Matching Orchestration and Diagnostic Contract**
- **Sprint 23 — LightGlue Real Adapter**
- **Sprint 24 — EfficientLoFTR Adapter and Semi-Dense Matching**
- **Sprint 25 — MatchAnything experimental em modo diagnóstico**
- **Patch 25.1 — MatchAnything via Hugging Face/Transformers**
- **Sprint 26 — Fechamento produção/demo e limpeza de mocks visíveis**
- **Sprint 27 — Robustez e otimização de IA sem aumentar risco**
- **Sprint 28 — UI operacional com Tutorial em página inteira**

O objetivo arquitetural é manter um backend Python puro, testável, containerizável e sem dependência de QGIS/PyQt no domínio, no core e na aplicação.

## Estado atual

O projeto já possui:

- API FastAPI com `/health`;
- contratos de domínio serializáveis;
- pipeline clássico RootSIFT/FLANN/RANSAC/warp/crop/GeoTIFF;
- renderização de referência por raster local, MBTiles e WMS/WMTS/XYZ;
- cache local de renderizações, descritores e tiles;
- processamento em lote com reuso de `ReferenceContext`;
- API de jobs com Celery + Redis e persistência JSON/Postgres;
- exportação COG, GeoJSON, GPKG, manifesto com checksum e metadados STAC-like;
- UI operacional em `/ui/`, com OpenLayers, mapa real, zoom/pan, AOI desenhável/editável, upload múltiplo, status por imagem, candidatos e downloads;
- guarda operacional no botão **Criar job**: se a referência final for WMS, a UI abre confirmação antes de prosseguir; se o usuário cancelar, nenhum job é criado;
- mosaico diagnóstico não georreferenciado com grafo, layout global e relatório de distorção;
- cache MBTiles persistente e retomável com estado por tile (`pending`, `downloaded`, `failed`, `skipped`);
- fontes pré-cadastradas Google Satellite e Bing Satellite com templates XYZ/quadkey, aviso de responsabilidade e aceite explícito do usuário;
- busca de localização provável por índice pré-computado de patches, sem renderizar o Brasil inteiro a cada imagem;
- busca real por índice tileado a partir de AOI e fonte XYZ/quadkey/WMS/WMTS;
- indexação visual a partir de MBTiles local;
- busca provável multi-imagem com candidatos por imagem, clusters de consenso espacial, outliers e export GeoJSON;
- `StrongGeometricVerifier` com USAC/MAGSAC++ quando disponível, quadrantes, convex hull, concentração em bordas, condicionamento e `needs_review`;
- georreferenciamento real a partir de candidatos visuais, com RootSIFT/FLANN, verificador forte, warp e exportação de COG real quando aprovado;
- georreferenciamento final em lote com resultado por imagem, progresso por imagem, tentativa multi-zoom controlada e retry geométrico com mosaicos locais 3x3/5x5 ao redor do tile candidato;
- AOI operacional em `EPSG:3857` para cálculos em metros, incluindo payloads da UI, cache MBTiles, busca provável, consenso espacial, WMS GetMap em BBOX Web Mercator e validação operacional; `EPSG:4326` é mantido apenas como representação auxiliar quando algum cálculo de tile XYZ/quadkey exige longitude/latitude;
- referência operacional por MBTiles local existente, com seleção explícita pela UI a partir de `GEORREF_MBTILES_DIR`, sem confundir conectores `xyz://` ou `quadkey://` de Google/Bing com arquivos MBTiles locais;
- separação estrita entre o MBTiles usado no pré-processamento de busca nacional e o MBTiles escolhido como referência final de georreferenciamento;
- exportação de saídas de georreferenciamento bem-sucedido com nome derivado da imagem original acrescido de `_georref`, preservando aliases genéricos apenas para compatibilidade de testes/fixtures;
- busca provável com cores por imagem no mapa, tooltip em hover, exportação GeoJSON/GPKG e camadas de candidatos, pontos representativos, clusters de consenso e outliers;
- exportação/reutilização de GPKG da busca nacional, incluindo footprints do índice visual, regiões prováveis da primeira imagem e consenso espacial multi-imagem;
- diagnóstico resumido das melhores tentativas falhas de georreferenciamento, com interpretação operacional por candidato/contexto/preprocessamento;
- cálculo e exibição da área operacional da AOI em km² `EPSG:3857`, incluindo aviso para AOIs grandes de 3.000 a 5.000 km² que devem preferencialmente usar cache MBTiles local;
- recuperação opcional de falhas por propagação de referências internas do lote;
- interface `Matcher` e `MatcherRegistry` para matchers IA opcionais;
- loaders plug-and-play mínimos para LightGlue, EfficientLoFTR e MatchAnything;
- observabilidade operacional com métricas, dashboard, custo estimado, expiração de artefatos, backup local e mascaramento de segredos;
- separação explícita entre modo produção e modo demo, com bloqueio padrão de COG sintético legado, índice fixture/demo, `mock://`, `fixture://` e AOI fallback;
- endpoint de capacidades em runtime para a UI apresentar o modo operacional ativo;
- carregamento visual de MBTiles local final no mapa via `/api/v1/tile-cache/mbtiles/{name}/tiles/{z}/{x}/{y}`;
- leitura e exibição de metadados MBTiles locais: zooms efetivamente presentes, formato, bounds em `EPSG:4326` e bounds operacional em `EPSG:3857`;
- grade MI 100k embutida em `app/data/mi_100k.gpkg`, servida por `/api/v1/reference-grid/mi-100k` e exibida como camada puramente visual na UI;
- cache MBTiles assíncrono cancelável, preservando o `.mbtiles` parcial e os tiles já baixados para retomada;
- defaults de busca/cache nacional em z13/z13;
- pré-processamento simétrico para matching local (`gray`, `gray_clahe`, `gray_edges`, `gray_clahe_edges`), inspirado no fluxo do plugin QGIS original, sem alterar o MBTiles visual/original;
- cache de features RootSIFT por imagem/tile/mosaico e modo de pré-processamento, salvo em `feature_cache/` dentro do diretório do job;
- relatório de tentativas com `preprocess_mode`, `reference_context`, contagem de features e hit/miss de cache para comparar tile isolado, mosaico 3x3 e mosaico 5x5;
- COG final com recorte justo, resolução preservada, suporte a alfa/no-data e debug opcional de contextos de referência;
- adaptação automática de `max_candidates` por área da AOI e tamanho do lote, com retry ampliado por imagem falhada;
- ranking determinístico de candidatos, priorização opcional por `preferred_patch_ids` e auditoria de `config_effective`;
- hardening de tipagem no fluxo de busca nacional/localização provável, reduzindo ambiguidades entre tuplas de tile, objetos com `x/y/z`, arrays NumPy/OpenCV e resultados serializáveis;
- limpeza de branches redundantes no retry de candidatos para manter `ruff` sem `RUF034`;
- download consolidado de todos os artefatos de um job em `/api/v1/jobs/{job_id}/artifacts.zip`, mantendo também os downloads individuais;
- UI com botão **Baixar pacote ZIP**, área de artefatos com rolagem vertical e barra de progresso por job exibindo fase, percentual, imagem atual, sucessos e falhas;
- registro de data/hora de início e término do processamento no `job_report.json` e em `image_###_result.json` para cada imagem do lote;
- exportação de `accepted_footprints.gpkg` como memória espacial dos footprints/candidatos aprovados no lote;
- retry de imagens falhadas priorizando a vizinhança dos patches/footprints já aprovados no mesmo lote;
- índice visual MBTiles multiescala com descritores 1x1, 3x3 e 5x5 para busca provável;
- progresso granular de georreferenciamento dentro de candidatos/retry, incluindo tentativa, candidato, preprocessamento e contexto de referência no `result_payload.progress`;
- cancelamento de job de georreferenciamento pela UI, com interrupção cooperativa no worker entre tentativas;
- bloqueio do botão **Criar job** enquanto há job ativo em `queued`, `running` ou `cancel_requested`;
- travamento operacional da visualização final na AOI em escala aproximada 1:60.000 durante o job, sem reescrever ou apagar as camadas do mapa;
- limites padrão de tempo por imagem/retry para evitar que um lote amplo pareça congelado em uma tentativa pesada.
- adapter LightGlue opcional no novo pacote `app/core/ai_matching`, com lazy import de PyTorch/LightGlue, status `ai_unavailable` quando dependências ou pesos não existem, e diagnóstico separado em `attempt_diagnostics/`;
- adapter EfficientLoFTR opcional, semi-denso, com pesos locais obrigatórios, filtro por confiança, limite de matches, NMS espacial e `density_grid.json`;
- adapter MatchAnything experimental via Hugging Face/Transformers, com `model.safetensors` local, relatório comparativo JSON/HTML e bloqueio de aceite automático por padrão;
- testes automatizados com `ruff`, `mypy`, `pytest` e smoke tests manuais.
- tutorial operacional full-screen na UI, com navegação por fluxos, exemplos de configuração e interpretação de artefatos;
- endpoint `/api/v1/ai-matching/status` para verificar disponibilidade de LightGlue, EfficientLoFTR e MatchAnything sem carregar modelos pesados;
- botão **Verificar IA** na UI, exibindo dependências faltantes, pesos ausentes, device e estado de cada matcher real.


### Sprint 19 — Pré-processamento de matching, mosaico 3x3/5x5, cache de features e relatório comparativo

O Sprint 19 incorpora ao pipeline web a parte operacionalmente relevante observada no plugin QGIS original: melhorar a extração de inliers antes da homografia, sem corromper ou transformar permanentemente o MBTiles visual.

Principais mudanças:

- O MBTiles baixado ou selecionado permanece preservado como raster visual original. O sistema não regrava o arquivo em preto e branco.
- O matching passa a aplicar pré-processamento em memória, de forma simétrica, na imagem de entrada e na referência.
- Modos suportados: `gray`, `gray_clahe`, `gray_edges` e `gray_clahe_edges`.
- `gray_clahe_edges` aplica grayscale, CLAHE e máscara por bordas Canny/dilatação para reduzir áreas homogêneas e realçar estruturas lineares.
- O pipeline tenta primeiro o tile candidato isolado e, se configurado, também mosaicos temporários 3x3 e 5x5 montados com os tiles vizinhos do próprio MBTiles ou da referência tileada.
- Os mosaicos são temporários e usados apenas para matching; não são salvos no MBTiles.
- Features RootSIFT da imagem, tile e mosaico são cacheadas por `preprocess_mode`, identidade do patch e dimensão preparada em `feature_cache/`.
- Cada tentativa registrada no `job_report` inclui `preprocess_mode`, `reference_context`, `feature_cache_hit`, `source_feature_count` e `reference_feature_count`.
- Em caso de sucesso, a validação COG inclui bloco `sprint19_matching` com modo de pré-processamento, contexto usado e contadores de cache.

Configurações aceitas no payload `config`:

```json
{
  "preprocess_modes": ["gray", "gray_clahe_edges"],
  "mosaic_retry_radii": [0, 1, 2],
  "mosaic_radius": 1,
  "max_match_dimension": 1400,
  "flann_checks": 48
}
```

Interpretação de `mosaic_retry_radii`:

- `0`: tile isolado;
- `1`: mosaico 3x3;
- `2`: mosaico 5x5;
- `3`: mosaico 7x7.

Defaults por modo:

- `fast`: `preprocess_modes=["gray"]`, `mosaic_retry_radii=[0]`;
- `balanced`: `preprocess_modes=["gray", "gray_clahe_edges"]`, `mosaic_retry_radii=[0, 1, 2]`;
- `strict`: `preprocess_modes=["gray", "gray_clahe", "gray_edges", "gray_clahe_edges"]`, `mosaic_retry_radii=[0, 1, 2, 3]`.

Validação rápida sugerida:

```powershell
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts
python -m pytest tests\unit\test_sprint19_preprocessing_mosaic_cache.py -vv
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=70
```


### Patch Sprint 18.4f — MBTiles no mapa, grade MI 100k, z15 padrão, cache cancelável e correção MBTiles/QGIS

O Patch 18.4f fecha ajustes operacionais sobre o Patch 18.4e para tornar o uso de MBTiles local mais transparente na UI, permitir desenho da AOI sobre a própria cobertura raster da referência e corrigir metadados MBTiles para compatibilidade com leitores externos como QGIS.

Principais mudanças:

- Quando o usuário seleciona **MBTiles local existente** como referência final, a UI carrega o arquivo como camada raster no mapa e permite desenhar a AOI sobre a cobertura real da referência.
- O backend expõe tiles locais por `GET /api/v1/tile-cache/mbtiles/{name}/tiles/{z}/{x}/{y}`.
- O backend expõe metadados por `GET /api/v1/tile-cache/mbtiles/{name}/metadata`.
- A listagem de MBTiles passa a incluir zooms efetivamente presentes na tabela `tiles`, formato, bounds, `minzoom` e `maxzoom`.
- A UI mostra os metadados do MBTiles final selecionado: zooms, formato e bounds.
- A grade `mi_100k.gpkg` foi incorporada em `app/data/mi_100k.gpkg`.
- Foi criado o endpoint `GET /api/v1/reference-grid/mi-100k`, que retorna a grade MI 100k como `FeatureCollection`.
- A UI ganhou checkbox **Grade MI 100k**, com rótulo do atributo `mi` no centro dos enquadramentos.
- A grade MI é somente visual: não entra no payload, não altera a AOI, não vira referência, não participa de georreferenciamento, busca nacional, matching ou recovery.
- Zoom mínimo e máximo da busca/cache nacional agora usam 15 por padrão tanto na UI quanto no schema da API.
- Enquanto um download MBTiles está em andamento, a UI trava os controles da busca nacional para impedir alterar zoom, nome do MBTiles, limites ou GPKG durante o processamento.
- Foi adicionado o botão **Cancelar download MBTiles**. Ele apenas sinaliza cancelamento do download atual, libera a UI e preserva o arquivo `.mbtiles` parcial com os tiles já baixados para retomada posterior.
- A geração de metadados MBTiles foi corrigida para compatibilidade com QGIS: `metadata.bounds` agora fica em `EPSG:4326`, conforme esperado por leitores MBTiles, enquanto `georref:bounds_epsg3857` preserva o bbox operacional em metros.

Endpoints adicionados/alterados:

```text
GET  /api/v1/reference-grid/mi-100k
GET  /api/v1/tile-cache/mbtiles/{name}/metadata
GET  /api/v1/tile-cache/mbtiles/{name}/tiles/{z}/{x}/{y}
POST /api/v1/tile-cache/jobs/{job_id}/cancel?mbtiles_name=<arquivo.mbtiles>
```

Validação rápida sugerida:

```powershell
python -m ruff check .
python -m mypy app
python -m compileall app scripts
python scripts\smoke_sprint18_4f_mbtiles_grid.py
```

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

### Patch Sprint 18.4d — separação referência final vs. MBTiles de busca e área AOI em km²

O Patch 18.4d fecha a ambiguidade operacional observada na UI entre **MBTiles da busca nacional** e **MBTiles da referência final**:

- a seção “Busca nacional por localização provável” continua controlando o MBTiles de pré-processamento/cache/indexação;
- a seção “Referência” passa a exibir um seletor próprio de **MBTiles para georreferenciamento final** apenas quando a fonte cadastrada for “MBTiles local existente”;
- o payload de criação de job final deixa de enviar `mbtiles_name`/`reference_mbtiles` quando a referência final escolhida for Google, Bing, XYZ, WMS ou WMTS;
- o worker passa a resolver caminho MBTiles apenas quando a própria referência final for explicitamente `local_mbtiles`, `kind=mbtiles` ou `uri=mbtiles://...`;
- a UI exibe, abaixo do botão **Criar job**, a área operacional da AOI em km² calculada em `EPSG:3857`;
- o campo `max_tiles` da busca/cache passa a ter default maior, compatível com AOIs grandes de 3.000–5.000 km², e a UI adiciona `Máx. MB` para controlar o limite de tamanho do MBTiles;
- o payload do job registra `aoi_area_km2_epsg3857` e `final_reference_mode` para auditoria.

A regra de operação fica explícita:

1. **Google/Bing/XYZ/WMS/WMTS como referência final:** o job usa a fonte online/customizada selecionada, sem herdar o MBTiles da busca nacional.
2. **MBTiles local como referência final:** o usuário seleciona explicitamente o arquivo no seletor da seção Referência.
3. **Busca nacional:** usa seu próprio MBTiles de cache/indexação e não gera COG nem altera automaticamente a referência final.

Para AOIs de 3.000 a 5.000 km², o fluxo recomendado é gerar/retomar MBTiles local com `max_tiles` e `max_mb` compatíveis, criar o índice visual, fazer busca provável/consenso e só então selecionar explicitamente o MBTiles final ou uma AOI derivada para georreferenciamento final.

### Patch Sprint 18.4c — EPSG:3857 nativo, UI de jobs e correções Google/Bing/MBTiles

O Patch 18.4c corrige regressões observadas no uso real da UI após os patches 18.4/18.4b:

- a UI deixa de enviar bbox Web Mercator com rótulo `EPSG:4326`; `boundsFromAoi()` agora preserva `EPSG:3857`;
- a busca provável e o cache MBTiles continuam usando o polígono desenhado no mapa como AOI operacional em metros;
- o fetcher WMS passa a montar `GetMap` com BBOX em `EPSG:3857`, alinhado aos provedores tileados/Web Mercator;
- a função de resolução de MBTiles no worker só trata `mbtiles://`, `mbtiles_path`, `mbtiles_name` ou configurações explícitas como arquivo local; conectores `xyz://google-satellite` e `quadkey://bing-satellite` não são mais interpretados como caminhos MBTiles;
- patches extraídos de tiles/MBTiles passam a carregar bounds em `EPSG:3857`, de modo que COGs, GPKGs e cálculos de interseção/área operem em metros;
- a UI remove a numeração duplicada do checklist inicial;
- a UI ganha botão **Limpar lotes e jobs**, que limpa apenas a lista visual local sem apagar registros persistidos no backend;
- overlays de candidatos respeitam `bbox_epsg3857` quando disponível;
- saídas bem-sucedidas para uploads reais usam o nome original com sufixo `_georref`, por exemplo `Voo-usaf-8138_georref.cog.tif`.

Validação rápida sugerida:

```powershell
python -m ruff check .
python -m mypy app
python scripts\smoke_sprint18_4_mercator_gpkg_ui.py
python scripts\smoke_sprint18_4_ui_reference_outputs.py
python -m pytest tests\integration\test_sprint16b_georeference_from_candidates.py -vv
python -m pytest tests\integration\test_sprint17_batch_location_search.py -vv
```

## Requisitos locais

- Python 3.11 ou 3.12;
- Docker e Docker Compose para ambiente integrado;
- Git;
- ambiente virtual Python recomendado.

Dependências principais:

- `opencv-contrib-python-headless`;
- `numpy`;
- `rasterio`;
- `fiona`;
- `shapely`;
- `pyproj`;
- `fastapi`;
- `celery`;
- `redis`;
- `psycopg`.

## Instalação local

Linux/macOS:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
pip install -e ".[dev]"
```

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
pip install -e ".[dev]"
```

Opcionalmente copie o arquivo de ambiente:

```powershell
Copy-Item .env.example .env
```

## Instalação opcional de IA em CPU

O projeto não exige IA para rodar o backend. Para testar os adapters reais em CPU, instale primeiro as dependências opcionais. O extra `ai` inclui PyTorch/Transformers/SafeTensors e as dependências leves necessárias para o EfficientLoFTR real, incluindo `kornia==0.6.11`, versão compatível com o código oficial usado via `src.loftr`.

```powershell
python -m pip install -U pip
python -m pip install -e ".[dev,ai]"
python -m pip install git+https://github.com/cvg/LightGlue.git
```

Se preferir instalar manualmente sem o extra:

```powershell
python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
python -m pip install transformers huggingface-hub safetensors
python -m pip install einops joblib loguru pytorch-lightning yacs "kornia==0.6.11"
python -m pip install git+https://github.com/cvg/LightGlue.git
```

Observações importantes:

- O backend principal continua funcionando sem IA e sem esses pacotes.
- Os adapters fazem imports pesados apenas no momento da inferência.
- Jobs de produção não devem baixar pesos automaticamente; baixe/cacheie os modelos antes de iniciar o serviço.
- Em CPU, LightGlue, EfficientLoFTR e MatchAnything podem ser lentos. Use `diagnostic_only`, `ai_max_pairs_per_image=1` e imagens/AOIs pequenas no primeiro teste.

### Baixar pesos e modelos oficiais de IA

Os caminhos abaixo são os caminhos esperados pelo webservice nos exemplos e nos smokes reais.

#### LightGlue/SuperPoint

O adapter LightGlue usa o pacote `lightglue`. Os pesos oficiais do SuperPoint/LightGlue são baixados pelo próprio pacote para o cache do PyTorch quando o modelo é instanciado pela primeira vez. Para evitar download durante o primeiro job, faça o aquecimento manual depois de instalar o pacote:

```powershell
python -c "from lightglue import LightGlue, SuperPoint; SuperPoint(max_num_keypoints=2048); LightGlue(features='superpoint'); print('LightGlue/SuperPoint cache OK')"
```

Os arquivos ficam no cache do PyTorch do usuário, por exemplo:

```text
%USERPROFILE%\.cache	orch\hub\checkpoints```

#### EfficientLoFTR

O adapter EfficientLoFTR usa o código oficial clonado em `third_party/EfficientLoFTR` e o checkpoint local:

```text
models/efficientloftr/eloftr_outdoor.ckpt
```

Comandos PowerShell:

```powershell
New-Item -ItemType Directory -Force third_party | Out-Null
if (-not (Test-Path third_party\EfficientLoFTR)) {
  git clone https://github.com/zju3dv/EfficientLoFTR.git third_party\EfficientLoFTR
}

$env:PYTHONPATH = "$PWD	hird_party\EfficientLoFTR;$env:PYTHONPATH"

python -m pip install gdown
New-Item -ItemType Directory -Force models\efficientloftr | Out-Null
gdown --folder "https://drive.google.com/drive/folders/1GOw6iVqsB-f1vmG6rNmdCcgwfB4VZ7_Q?usp=sharing" -O models\efficientloftr

$ckpt = Get-ChildItem models\efficientloftr -Recurse -Filter eloftr_outdoor.ckpt | Select-Object -First 1
if ($null -eq $ckpt) { throw "eloftr_outdoor.ckpt não encontrado após o download." }
Copy-Item $ckpt.FullName .\models\efficientloftr\eloftr_outdoor.ckpt -Force

python -c "import src.loftr; import kornia; print('EfficientLoFTR import OK'); print('kornia', kornia.__version__)"
```

Configuração mínima para o webservice:

```json
{
  "ai_enabled": true,
  "ai_policy": "diagnostic_only",
  "ai_matchers": ["efficientloftr"],
  "efficientloftr_weights_path": "models/efficientloftr/eloftr_outdoor.ckpt",
  "efficientloftr_max_image_side": 768,
  "efficientloftr_max_matches": 1000,
  "efficientloftr_confidence_threshold": 0.2,
  "efficientloftr_spatial_nms_px": 12,
  "ai_max_pairs_per_image": 1,
  "ai_max_seconds_per_pair": 60,
  "ai_device": "auto",
  "ai_fallback_device": "cpu"
}
```

#### MatchAnything via Hugging Face/Transformers

O Patch 25.1 usa o modelo Hugging Face `zju-community/matchanything_eloftr` via `AutoImageProcessor` e `AutoModelForKeypointMatching`. O diretório local esperado é:

```text
models/matchanything_eloftr/
  config.json
  model.safetensors
  preprocessor_config.json
```

Comandos PowerShell:

```powershell
python -m pip install -U huggingface-hub
New-Item -ItemType Directory -Force models | Out-Null
hf download zju-community/matchanything_eloftr --local-dir models\matchanything_eloftr
Get-ChildItem models\matchanything_eloftr
```

Configuração mínima para o webservice:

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
  "ai_max_image_side": 768,
  "ai_device": "auto",
  "ai_fallback_device": "cpu"
}
```

#### Check combinado dos modelos reais

Crie um JSON local para validar todos os backends reais reconhecidos pelo webservice:

```powershell
$jsonAIReal = @'
{
  "ai_enabled": true,
  "ai_policy": "diagnostic_only",
  "ai_matchers": ["lightglue", "efficientloftr", "matchanything"],
  "efficientloftr_weights_path": "models/efficientloftr/eloftr_outdoor.ckpt",
  "efficientloftr_max_image_side": 768,
  "efficientloftr_max_matches": 1000,
  "efficientloftr_confidence_threshold": 0.2,
  "efficientloftr_spatial_nms_px": 12,
  "matchanything_weights_path": "models/matchanything_eloftr/model.safetensors",
  "matchanything_experimental": true,
  "matchanything_allow_auto_accept": false,
  "ai_max_pairs_per_image": 1,
  "ai_max_seconds_per_pair": 60,
  "ai_max_image_side": 768,
  "ai_device": "auto",
  "ai_fallback_device": "cpu"
}
'@

[System.IO.File]::WriteAllText(
  ".\ai_check_all_real.json",
  $jsonAIReal,
  [System.Text.UTF8Encoding]::new($false)
)

python scripts/check_ai_matchers.py --config .i_check_all_real.json
```

Resultado esperado em CPU, com tudo instalado e baixado:

```text
matchers_available = fake_ai, lightglue, efficientloftr, matchanything
cuda_available = false
```

Smokes reais opcionais:

```powershell
python scripts/smoke_sprint23_lightglue_adapter.py --run-real-lightglue
python scripts/smoke_sprint24_efficientloftr_adapter.py --run-real-efficientloftr --weights-path models/efficientloftr/eloftr_outdoor.ckpt
python scripts/smoke_sprint25_matchanything_adapter.py --run-real-matchanything --weights-path models/matchanything_eloftr/model.safetensors
```

Os smokes reais validam carregamento e execução do adapter. Em imagens sintéticas pequenas, é aceitável o modelo retornar `status=failed` sem matches, desde que não retorne `ai_unavailable` nem exceção não tratada.

### Verificar instalação de IA

Rode:

```powershell
python scripts/check_ai_install.py
```

Ou confira pelo `pip`:

```powershell
python -m pip list | Select-String -Pattern "torch|lightglue|loftr|efficient|transformers|huggingface|safetensors|kornia"
```

Validação direta:

```powershell
python -c "import torch, torchvision, lightglue, kornia, transformers, huggingface_hub, safetensors; print('imports ok'); print(torch.__version__); print('cuda:', torch.cuda.is_available())"
```

Em ambiente sem GPU, o esperado é `cuda: False`. Isso é aceitável; os matchers neurais apenas serão mais lentos.

### Variáveis de ambiente de IA

```bash
GEORREF_AI_ENABLED=false
GEORREF_AI_DEVICE=cpu
GEORREF_AI_MODEL_DIR=./models
GEORREF_AI_MATCHERS=lightglue,efficientloftr,matchanything
GEORREF_LIGHTGLUE_MODEL_PATH=./models/lightglue
GEORREF_EFFICIENTLOFTR_MODEL_PATH=./models/efficientloftr
GEORREF_MATCHANYTHING_MODEL_ID=zju-community/matchanything_eloftr
HF_TOKEN=
```

No PowerShell:

```powershell
$env:GEORREF_AI_ENABLED="true"
$env:GEORREF_AI_DEVICE="cpu"
$env:GEORREF_AI_MODEL_DIR=".\models"
$env:GEORREF_AI_MATCHERS="lightglue,efficientloftr,matchanything"
```

Sem modelo configurado, o comportamento correto é `status=unavailable` ou falha explícita por dependência/modelo ausente. O sistema não cria correspondências artificiais.

## Rodar a API localmente

```bash
python -m uvicorn app.main:app --reload
```

Acesse:

```text
http://localhost:8000/health
http://localhost:8000/ui/
```

No PowerShell com jobs em modo local-lite/eager:

```powershell
$env:GEORREF_CELERY_TASK_ALWAYS_EAGER="true"
$env:GEORREF_JOB_REPOSITORY_BACKEND="json"
$env:GEORREF_JOB_REPOSITORY_DIR=".\workdir\jobs"
$env:GEORREF_WORKDIR=".\workdir"
$env:GEORREF_UPLOAD_DIR=".\uploads"
$env:GEORREF_ARTIFACT_DIR=".\artifacts"
$env:GEORREF_MBTILES_DIR=".\mbtiles"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8017 --reload
```

## Execução via Docker Compose

```bash
docker compose up --build api worker redis postgres
```

A API ficará disponível em:

```text
http://localhost:8000/health
```

Parar ambiente:

```bash
docker compose down
```

## Variáveis de ambiente principais

| Variável | Padrão | Descrição |
|---|---:|---|
| `GEORREF_ENV` | `local` | Ambiente lógico da aplicação. |
| `GEORREF_API_HOST` | `0.0.0.0` | Host de bind da API. |
| `GEORREF_API_PORT` | `8000` | Porta HTTP da API. |
| `GEORREF_WORKDIR` | `workdir` | Diretório de trabalho dos jobs. |
| `GEORREF_UPLOAD_DIR` | `uploads` | Diretório de uploads. |
| `GEORREF_ARTIFACT_DIR` | `artifacts` | Diretório de artefatos. |
| `GEORREF_BACKUP_DIR` | `backups` | Diretório de backups locais. |
| `GEORREF_MBTILES_DIR` | `mbtiles` | Diretório local permitido para MBTiles persistentes. |
| `GEORREF_DATABASE_URL` | PostgreSQL local/Docker | URL do PostgreSQL/PostGIS. |
| `GEORREF_REDIS_URL` | Redis local/Docker | URL do Redis. |
| `GEORREF_CELERY_TASK_ALWAYS_EAGER` | `false` | Executa jobs no processo da API para smoke/local-lite. |
| `GEORREF_MAX_UPLOAD_SIZE_MB` | `100` | Tamanho máximo de upload por arquivo. |
| `GEORREF_RATE_LIMIT_REQUESTS` | `60` | Limite de requisições por janela. |
| `GEORREF_RATE_LIMIT_WINDOW_SECONDS` | `60` | Janela de rate limit. |
| `GEORREF_ARTIFACT_RETENTION_DAYS` | `30` | Retenção padrão de artefatos. |
| `GEORREF_ANTIVIRUS_ENABLED` | `false` | Habilita hook opcional de antivírus. |

## Aviso sobre fontes WMS/WMTS/XYZ, Google Satellite, Bing Satellite e cache local

Este projeto fornece mecanismos técnicos para conectar, renderizar e eventualmente armazenar localmente tiles ou imagens provenientes de serviços WMS, WMTS, XYZ ou equivalentes. O uso desses mecanismos está condicionado aos termos de uso, licenças, políticas de cache, limites de requisição, atribuição e direitos autorais de cada provedor.

O usuário é o único responsável por garantir que possui autorização para acessar, baixar, armazenar, cachear, transformar, redistribuir ou utilizar os dados de qualquer fonte configurada no sistema. O desenvolvedor e os mantenedores do projeto não fornecem licença sobre dados de terceiros e não se responsabilizam por uso indevido, violação contratual, violação de direitos autorais, extração não autorizada, scraping, redistribuição ou criação de produtos derivados a partir de fontes externas.

Fontes como Google Satellite e Bing Satellite podem possuir restrições específicas sobre cache, download, stitching, extração, redistribuição e criação de produtos derivados. Antes de usar essas fontes, consulte os termos oficiais vigentes e utilize apenas mecanismos permitidos, credenciais próprias e limites contratados. Em ambientes de teste e CI, utilize servidores mock, fixtures locais ou fontes abertas explicitamente licenciadas para cache.

## Testes e qualidade

Validação padrão:

```bash
python -m ruff check .
python -m mypy app
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=70
```

Validação rápida sem cobertura:

```bash
python -m ruff check .
python -m mypy app
python -m pytest
```

## Smoke tests manuais

### Sprint 2

```bash
python scripts/smoke_sprint2.py
python scripts/smoke_sprint2_blank.py
```

### Sprint 3

```bash
python scripts/smoke_sprint3_raster_cache.py
python scripts/smoke_sprint3_mbtiles.py
python scripts/smoke_sprint3_wms_mock.py
```

### Sprint 4

```bash
python scripts/smoke_sprint4_batch_context.py
python scripts/smoke_sprint4_cancel.py
```

### Sprint 5

Com Docker Compose rodando:

```bash
python scripts/smoke_sprint5_openapi.py
python scripts/smoke_sprint5_api_lifecycle.py
python scripts/smoke_sprint5_download_artifact.py
```

### Sprint 6

```bash
python scripts/smoke_sprint6_exports.py
```

### Sprint 7

Com a API rodando em modo local-lite:

```bash
python scripts/smoke_sprint7_ui.py
```

### Sprint 8

```bash
python scripts/smoke_sprint8_mosaic.py
python scripts/smoke_sprint8_mosaic_rejections.py
```

### Sprint 9

```bash
python scripts/smoke_sprint9_tile_cache.py
python scripts/smoke_sprint9_tile_cache_guardrails.py
```

### Sprint 10

```bash
python scripts/smoke_sprint10_ai_matchers.py
python scripts/smoke_sprint10_ai_guardrails.py
```

### Sprint 11

```bash
python scripts/smoke_sprint11_strong_verifier.py
python scripts/smoke_sprint11_strong_verifier_rejections.py
```

### Sprint 12

```bash
python scripts/smoke_sprint12_batch_recovery.py
python scripts/smoke_sprint12_batch_recovery_limits.py
```

### Sprint 13

```bash
python scripts/smoke_sprint13_location_search.py
python scripts/smoke_sprint13_location_search_guardrails.py
```

### Sprint 14

```bash
python scripts/smoke_sprint14_observability_security.py
python scripts/smoke_sprint14_ai_install_check.py
```

### Sprint 15

```bash
python scripts/smoke_sprint15_ui_sources.py
python scripts/smoke_sprint15_ui_batch_flow.py
python scripts/smoke_sprint15_real_source_guardrails.py
```

### Sprint 16A

```bash
python scripts/smoke_sprint16_real_location_search.py
```

### Sprint 16B

```bash
python scripts/smoke_sprint16b_candidate_georeferencing.py
```

### Sprint 17

```bash
python scripts/smoke_sprint17_mbtiles_cache_resume.py
python scripts/smoke_sprint17_batch_location_search.py
python scripts/smoke_sprint17_location_exports.py
```

## Estrutura do repositório

```text
app/
  api/
  application/
  domain/
  core/
    ai_matchers/
    artifacts/
    batch_recovery/
    benchmark/
    cv/
    georeferencing/
    maintenance/
    mosaic/
    observability/
    raster/
    reference/
    search/
    security/
    tiling/
  infra/
  web/
  workers/
tests/
  unit/
  integration/
  e2e/
docs/
scripts/
docker/
.github/workflows/
```

## Endpoints principais

### Jobs

```http
POST /api/v1/georeferencing/jobs
GET  /api/v1/jobs/{job_id}
POST /api/v1/jobs/{job_id}/cancel
GET  /api/v1/jobs/{job_id}/artifacts
GET  /api/v1/jobs/{job_id}/artifacts.zip
GET  /api/v1/jobs/{job_id}/artifacts/{artifact_name}
GET  /api/v1/jobs/{job_id}/logs
```

### Recuperação de falhas do lote

```http
POST /api/v1/jobs/{job_id}/recover-failures
GET  /api/v1/jobs/{job_id}/recovery-report
GET  /api/v1/jobs/{job_id}/recovery-graph
```

### Fontes e cache MBTiles

```http
GET  /api/v1/reference-sources
POST /api/v1/reference-sources/validate
POST /api/v1/tile-cache/jobs
POST /api/v1/tile-cache/jobs/{job_id}/resume
POST /api/v1/tile-cache/jobs/{job_id}/cancel?mbtiles_name=<arquivo.mbtiles>
GET  /api/v1/tile-cache/jobs/{job_id}/progress?mbtiles_name=<arquivo.mbtiles>
GET  /api/v1/tile-cache/mbtiles
GET  /api/v1/tile-cache/mbtiles/{name}/metadata
GET  /api/v1/tile-cache/mbtiles/{name}/tiles/{z}/{x}/{y}
GET  /api/v1/reference-grid/mi-100k
```

### Busca de localização provável

```http
POST /api/v1/location-search/indexes
POST /api/v1/location-search/indexes/from-mbtiles
POST /api/v1/location-search/jobs
POST /api/v1/location-search/batch-jobs
```

### Operações e observabilidade

```http
GET  /api/v1/ops/dashboard
GET  /api/v1/ops/metrics
POST /api/v1/ops/artifacts/expire
POST /api/v1/ops/backups
```

## Fluxos operacionais recomendados

### Georreferenciamento direto com fonte externa

1. Envie uma ou mais imagens.
2. Desenhe AOI plausível.
3. Escolha fonte externa ou MBTiles local.
4. Aceite a responsabilidade/licença da fonte quando exigido.
5. Crie o job.
6. O COG só será exportado se houver candidato, matches reais e aprovação do `StrongGeometricVerifier`.

Se o pipeline não aprovar a geometria, o job termina como `failed` ou `needs_review` e gera relatório de tentativas. O sistema não gera COG sintético para fonte externa real.

### Fluxo recomendado com MBTiles persistente

1. Escolha fonte Google/Bing/XYZ/WMS/WMTS.
2. Desenhe AOI ou bbox.
3. Defina `min_zoom`, `max_zoom`, `max_tiles` e nome do MBTiles.
4. Gere ou continue o MBTiles local.
5. Se algum tile falhar, rode `resume` até completar.
6. Indexe o MBTiles.
7. Rode busca provável para uma ou várias imagens.
8. Analise candidatos, clusters e outliers no mapa e nos GeoJSON.
9. Rode georreferenciamento final apenas nos candidatos/regiões escolhidos.

### Busca provável multi-imagem

A busca provável multi-imagem é pré-processamento. Ela não roda matcher local, não faz warp e não exporta COG. O objetivo é reduzir espaço de busca e permitir que o usuário analise consenso espacial entre imagens próximas.

Exemplo: se três imagens não georreferenciadas retornarem candidatos em regiões próximas, o cluster resultante aumenta a probabilidade de que aquela região seja a localização correta do conjunto. Candidatos isolados entram como outliers.

## Resumo por sprint

### Sprint 0 — Fundação do repositório e CI

Base reprodutível com `pyproject.toml`, CI, Dockerfile, Docker Compose, `/health`, estrutura modular e testes iniciais.

### Sprint 1 — Domínio e contratos serializáveis

Contratos puros para bounds, polígonos, assets, contexto de referência, matches e resultados sem QGIS/PyQt.

### Sprint 2 — Núcleo clássico de georreferenciamento

Pipeline RootSIFT/FLANN/RANSAC/warp/crop/GeoTIFF com falha explícita para casos fracos.

### Sprint 3 — Renderização de referência independente de QGIS

Renderizadores `RasterWindowRenderer`, `MBTilesRenderer`, `WMSGetMapRenderer` e cache de renderização.

### Sprint 4 — ReferenceContext e lote eficiente

Renderização e descritores da referência são calculados uma vez e reutilizados no lote.

### Sprint 5 — API assíncrona e fila de jobs

Endpoints REST de jobs, Celery, Redis, persistência, logs e artefatos.

### Sprint 6 — Exportação COG, GeoJSON e GPKG

COG com validação, GeoJSON/GPKG de GCPs, manifesto com checksums e metadados STAC-like.

### Sprint 7 — UI web mínima

Primeira UI em `/ui/` com upload, AOI simplificada, job, resultados e downloads.

### Sprint 8 — Mosaico não georreferenciado v2

Mosaico diagnóstico com grafo, layout global, warps controlados, blend e relatório de distorção. Não é evidência única de georreferenciamento.

### Sprint 9 — Cache MBTiles e fontes WMS/WMTS/XYZ

Cache seguro com `TileSource`, `TileFetcher`, `MBTilesWriter`, cotas, User-Agent, retry/backoff e guardrails legais.

### Sprint 10 — Matchers IA isolados

Interface `Matcher`, registro, adapters LightGlue/EfficientLoFTR/MatchAnything, benchmark mínimo e proibição de fallback aleatório.

### Sprint 11 — Verificador geométrico forte

`StrongGeometricVerifier` reduz falso positivo com USAC/MAGSAC++, quadrantes, convex hull, edge concentration, condicionamento, leave-one-out e `needs_review`.

### Sprint 12 — Recuperação iterativa de falhas do lote

Job derivado opcional que usa sucessos de alta confiança como sementes internas, com limites de custo, grafo de dependências e relatório adicional.

### Sprint 13 — Busca nacional por localização provável

Índice pré-computado de patches/tiles, descritores por patch, busca top-N, candidatos com score visual/geométrico e export GeoJSON/GPKG.

### Sprint 14 — Observabilidade, custos e segurança operacional

Dashboard, métricas, custo estimado, mascaramento de segredos, rate limit, limite de upload, antivírus opcional, expiração, backup e auditoria de fontes externas.

### Sprint 15 — UI operacional v2 com mapa real, lote e fontes validadas

Substitui a UI mínima por OpenLayers na área principal, com zoom/pan, desenho e edição de AOI por mouse, upload múltiplo, status por imagem, fontes de referência pré-cadastradas, busca de candidatos no mapa e recuperação de falhas. Google Satellite usa `https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}` e Bing Satellite usa `http://ecn.t3.tiles.virtualearth.net/tiles/a{q}.jpeg?g=1`; o uso exige aceite explícito de responsabilidade do usuário, mas não bloqueia o webservice depois do aceite. Testes automatizados usam mocks/fixtures e não acessam Google/Bing reais.

### Patch Sprint 15.1 — fontes reais e artefatos sintéticos

Correções imediatas após teste manual da UI v2:

- o aceite de responsabilidade/licença é impeditivo para criar jobs com fontes externas que exigem termos;
- Google Satellite permanece cadastrado como XYZ;
- Bing Satellite permanece cadastrado como fonte quadkey;
- a UI calcula quadkey no cliente e normaliza coordenadas de tile para evitar mosaico fatiado/deslocado;
- o backend não retorna `succeeded` nem gera COG final quando a fonte é externa real e o pipeline ainda não tem matches reais aprovados;
- nesses casos, o único artefato gerado é `job_report.json`, com motivo explícito e `real_matches_count=0`;
- testes e smokes continuam proibidos de acessar Google/Bing reais.

### Patch Sprint 15.2 — busca fixture marcada como demo

A busca nacional fixture passou a ser marcada explicitamente como demo. Ela não deve ser apresentada como resultado real de localização provável. O modo normal exige índice real ou MBTiles indexado.

### Sprint 16A — busca real por índice de referência tileado

A busca nacional deixa de depender apenas do índice fixture/demo e passa a aceitar um índice real preparado a partir de uma fonte tileada e de uma AOI informada pelo usuário.

Fluxo implementado:

1. o usuário escolhe uma fonte XYZ/quadkey/WMS/WMTS e desenha uma AOI;
2. o sistema valida aceite de responsabilidade/licença quando a fonte externa exige termos;
3. a AOI é expandida para tiles no zoom escolhido, respeitando `max_tiles`;
4. cada tile é baixado/renderizado uma vez e vira um patch de referência com descritor global;
5. a imagem enviada pelo usuário é carregada via `upload://...` e comparada contra o índice preparado;
6. o endpoint retorna top-N candidatos visuais reais, com `real_reference_index=true` e `index_kind=real_tile_index`.

Sprint 16A resolve a localização provável real por busca visual. Ele ainda não promete COG final.

### Sprint 16B — georreferenciamento real a partir de candidatos

O Sprint 16B conecta os candidatos visuais do índice tileado ao fechamento do ciclo real de georreferenciamento:

```text
imagem não georreferenciada
→ referência tileada/AOI
→ top-N candidatos visuais
→ RootSIFT + FLANN
→ StrongGeometricVerifier
→ warp por homografia
→ georeferenced_output.cog.tif real
```

Com fontes externas reais, o sistema continua proibido de gerar COG sintético. O worker tenta um pipeline real conservador antes de falhar:

- monta candidatos de referência a partir da AOI e do template XYZ/quadkey/WMS/WMTS;
- ranqueia candidatos por descritor global visual;
- testa top-N candidatos com RootSIFT/FLANN;
- aprova somente se o `StrongGeometricVerifier` aceitar a homografia;
- exporta `georeferenced_output.cog.tif`, `gcps_matches.geojson`, `gcps_matches.gpkg`, `cog_validation.json`, `stac_item.json`, `artifact_manifest.json` e `job_report.json` apenas quando há transformação real aprovada;
- se nenhum candidato passar, gera apenas relatório de falha com lista de tentativas e motivos de rejeição.

### Sprint 17 — Cache MBTiles persistente e busca provável multi-imagem

O Sprint 17 estabiliza o fluxo de referência antes do uso pesado de IA. Em vez de requisitar tiles de Google/Bing/XYZ durante cada georreferenciamento, o sistema permite gerar um cache local MBTiles persistente da área pretendida, retomar downloads incompletos e reutilizar essa referência local.

O MBTiles possui o schema padrão `metadata`/`tiles` e uma tabela de controle adicional `tile_download_state`, com status `pending`, `downloaded`, `failed` e `skipped`. Se uma requisição falha, o tile permanece no estado `failed` e o job pode ser retomado até completar a área.

A busca provável multi-imagem aceita várias imagens `upload://...`, retorna candidatos por imagem, exporta um GeoJSON por imagem e calcula clusters de consenso espacial e outliers. Essa etapa é pré-processamento: ela não roda matcher local, não faz warp e não exporta COG.

## Limitações atuais

- A qualidade da busca provável depende da resolução/zoom do MBTiles e da qualidade visual das imagens de entrada.
- A exportação de COG real só ocorre quando o matcher e o `StrongGeometricVerifier` aprovam a transformação. Caso contrário, o job falha explicitamente com relatório.
- Fontes externas reais, como Google/Bing/custom XYZ/WMS/WMTS, não geram COG sintético.
- A UI usa OpenLayers; refinamentos futuros podem adicionar autenticação, preferências persistentes e visualizadores GIS mais ricos.
- EfficientLoFTR e MatchAnything têm loaders plug-and-play mínimos, mas inferência real depende de modelos/adaptadores/pesos externos.
- O worker GPU é opcional e não é necessário para ambientes CPU.
- O dashboard operacional é diagnóstico; ainda não há Prometheus/Grafana real.
- Autenticação multiusuário e billing real ainda não foram implementados.

## Princípios preservados

- Backend sem QGIS/PyQt no core/domínio/aplicação.
- Falso positivo é pior que falha explícita.
- IA gera candidatos, mas não aprova sem validação geométrica.
- Fontes externas exigem licença/termos do usuário e testes com mocks.
- Referências externas grandes devem preferencialmente ser cacheadas como MBTiles local antes do georreferenciamento.
- Artefatos GIS devem ser auditáveis por manifesto e checksums.
- Cada sprint deve manter `ruff`, `mypy`, `pytest`, README atualizado e smoke tests.

## Sprint 18 — Separação Produção/Demo e hardening operacional

O Sprint 18 separa explicitamente recursos demo/fixture do fluxo de produção e melhora o fluxo da UI para reduzir ambiguidades antes da integração de IA pesada.

Principais mudanças:

- `GEORREF_PRODUCTION_HARDENING_ENABLED=true` por padrão.
- `GEORREF_ALLOW_SYNTHETIC_DEMO=false` por padrão.
- `GEORREF_ENABLE_DEMO_INDEXES=false` por padrão.
- `GEORREF_ALLOW_AOI_FALLBACK=false` por padrão.
- Endpoint `GET /api/v1/runtime/capabilities` para informar o modo operacional.
- COG sintético legado do Sprint 6 bloqueado em produção.
- `asset://synthetic-sprint16b` bloqueado fora de modo demo explícito.
- Índices fixture/demo bloqueados por padrão.
- UI com banner de modo operacional e passos mais claros.
- AOI fallback restrita a teste/headless ou flag explícita.

### Configuração recomendada para produção

```powershell
$env:GEORREF_PRODUCTION_HARDENING_ENABLED="true"
$env:GEORREF_ALLOW_SYNTHETIC_DEMO="false"
$env:GEORREF_ENABLE_DEMO_INDEXES="false"
$env:GEORREF_ALLOW_AOI_FALLBACK="false"
```

### Configuração para testes/demo controlado

```powershell
$env:GEORREF_ALLOW_SYNTHETIC_DEMO="true"
$env:GEORREF_ENABLE_DEMO_INDEXES="true"
```

Também é possível habilitar demo por payload em testes:

```json
{
  "config": {"allow_synthetic_demo": true}
}
```

ou, para índices fixture:

```json
{
  "mode": "demo",
  "allow_demo": true
}
```

### Testes do Sprint 18

```powershell
python scripts\smoke_sprint18_production_hardening.py
python -m pytest tests\integration	est_sprint18_production_hardening.py -vv
```

Documentação detalhada: `docs/SPRINT_18.md`.

## Sprint 26 — Fechamento produção/demo e limpeza de mocks visíveis

O Sprint 26 reforça o comportamento operacional iniciado no Sprint 18: recursos demo continuam disponíveis para smoke tests e CI, mas deixam de aparecer como caminho normal na UI e nos endpoints de produção.

Principais mudanças:

- `reference_smoke` só é listado por `GET /api/v1/reference-sources` quando `GEORREF_ENABLE_DEMO_INDEXES=true` ou `GEORREF_ALLOW_SYNTHETIC_DEMO=true`.
- A UI começa sem referência selecionada e exibe **Selecione uma referência real** até o usuário escolher MBTiles local, XYZ, WMS, WMTS, Google ou Bing.
- O checkbox `fake_ai` foi removido da UI operacional. Usuários comuns veem apenas LightGlue, EfficientLoFTR e MatchAnything.
- `fake_ai` permanece aceito por JSON avançado e pelos smoke tests como matcher de contrato/CI; ele não representa matching real e não deve ser usado para decisão produtiva.
- `mock://` e `fixture://` são bloqueados para índice visual e cache MBTiles quando não houver `allow_demo=true` ou `GEORREF_ENABLE_DEMO_INDEXES=true`. O erro explícito é `mock_tile_source_disabled_in_production`.
- `BuildReferenceIndexRequest.mode` agora usa default `real`; uma chamada vazia falha com orientação de parâmetros reais, em vez de criar índice demo acidentalmente.

Configuração recomendada para produção continua:

```powershell
$env:GEORREF_PRODUCTION_HARDENING_ENABLED="true"
$env:GEORREF_ALLOW_SYNTHETIC_DEMO="false"
$env:GEORREF_ENABLE_DEMO_INDEXES="false"
$env:GEORREF_ALLOW_AOI_FALLBACK="false"
```

Para smoke/CI com fixtures, seja explícito no payload:

```json
{
  "mode": "demo",
  "allow_demo": true
}
```

Para testes que usam `mock://` ou `fixture://` como fonte tileada realista, inclua `allow_demo=true` no payload do índice/cache ou no objeto de configuração interno usado pelo smoke.

Smoke novo:

```powershell
python scripts/smoke_sprint26_production_demo_hardening.py
```


## Sprint 27 — Robustez e otimização de IA sem aumentar risco

O Sprint 27 reduz custo de execução de IA sem alterar o modelo decisório: toda saída de IA continua sendo candidata, diagnóstica por padrão e subordinada ao `StrongGeometricVerifier`.

Principais mudanças:

- LightGlue, EfficientLoFTR e MatchAnything ganharam cache privado por processo/worker para modelos carregados. A chave inclui parâmetros operacionais relevantes, como matcher, pesos/caminho, extractor e device.
- As tentativas IA dentro de um mesmo job ganharam cache por par `(imagem, patch, matcher, config_hash)`. Com múltiplos `preprocess_modes`, a mesma IA não roda duas vezes para o mesmo par imagem/patch.
- As tentativas IA passam a registrar `model_cache_hit` e `ai_output_cache_hit` em metadata/relatório para auditoria.
- A UI ganhou preset **Preset IA** com opções `Sem IA`, `Diagnóstico leve CPU`, `LightGlue apenas`, `Cascade restrito` e `MatchAnything experimental`.
- O preset conservador de CPU usa `diagnostic_only`, `lightglue`, `ai_max_pairs_per_image=1`, `ai_max_seconds_per_pair=60`, `ai_max_image_side=768` e `ai_max_matches=1000`.
- A política `failed_candidates_only` exige confirmação visual na UI. O COG final continua dependendo do verificador geométrico forte.
- `lightglue_allow_download=false` é enviado pela UI por padrão. Jobs reais não devem baixar pesos implicitamente.

### LightGlue sem download implícito

O adapter LightGlue agora diferencia execução operacional de pré-cache explícito. Em job real, mantenha:

```json
{
  "lightglue_allow_download": false
}
```

Para preparar o cache de forma consciente, execute manualmente:

```powershell
python scripts/precache_lightglue.py --extractor superpoint --device cpu
```

Esse comando é a ação explícita que pode instanciar LightGlue/SuperPoint e preencher o cache local do PyTorch conforme a instalação do ambiente. Depois disso, os jobs seguem com `lightglue_allow_download=false`.

### Metadata Sprint 27

Cada tentativa IA pode incluir campos como:

```json
{
  "matcher_family": "ai",
  "matcher_name": "lightglue",
  "ai_model_cache_hit": false,
  "ai_output_cache_hit": true
}
```

Nos artefatos `attempt_XXX_ai_*_metadata.json`, os adapters também registram:

```json
{
  "model_cache_hit": true,
  "ai_output_cache_hit": false
}
```

### Verificação

```powershell
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts tests
node --check app/web/static/app.js
python scripts/smoke_sprint22_ai_contract.py
python scripts/smoke_sprint23_lightglue_adapter.py --expect-unavailable
python scripts/smoke_sprint24_efficientloftr_adapter.py --expect-unavailable
python scripts/smoke_sprint25_matchanything_adapter.py --expect-unavailable
python scripts/smoke_sprint27_ai_cache_and_presets.py
```


## Sprint 28 — UI operacional com Tutorial em página inteira

O Sprint 28 reduz erro operacional na UI, substituindo o painel lateral de tutorial por um overlay full-screen com navegação por seções e adicionando verificação leve de disponibilidade IA antes do job.

Principais mudanças:

- O botão **Tutorial** abre uma página/overlay em tela inteira, mantendo a UI principal limpa.
- O tutorial agora é organizado em seções: conceitos essenciais, fluxo sem IA, busca provável + consenso + AOI automática, diagnóstico de falhas, IA diagnóstica, IA produtiva controlada, artefatos, configurações prontas e problemas comuns.
- A UI ganhou o botão **Verificar IA** dentro da configuração avançada de IA.
- O endpoint `/api/v1/ai-matching/status` retorna disponibilidade de LightGlue, EfficientLoFTR e MatchAnything com base na configuração atual, sem executar inferência e sem carregar imagens/modelos pesados.
- A resposta diferencia dependências faltantes, pesos ausentes, device solicitado, disponibilidade CUDA/PyTorch e observações operacionais.
- O controle MatchAnything permanece visível na UI como opção experimental, desligado por padrão, diagnóstico/revisão manual por padrão e sem aceite automático.

### Verificação IA pela UI

O botão **Verificar IA** usa a configuração atual da UI e do JSON avançado. Exemplos de interpretação:

- `lightglue: disponível`: dependências existem e o uso está autorizado pela configuração atual;
- `lightglue: indisponível`: pode faltar pacote, pesos pré-cacheados ou autorização explícita de download;
- `efficientloftr: indisponível`: normalmente indica ausência de `efficientloftr_weights_path` ou `PYTHONPATH` do EfficientLoFTR;
- `matchanything: indisponível`: normalmente indica ausência de `model.safetensors`, `transformers`, `safetensors` ou backend local compatível.

A verificação é informativa. Ela não altera o critério decisório: o georreferenciamento final continua subordinado ao `StrongGeometricVerifier`.

### Verificação

```powershell
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts tests
node --check app/web/static/app.js
pytest --cov=app --cov-report=xml
python scripts/smoke_sprint28_ui_tutorial_ai_status.py
```



### Patch Sprint 18.1 — UI/UX de referência local, AOI e escala final

O frontend foi ajustado para reduzir ambiguidades no fluxo operacional:

- **Referência de teste local** foi renomeada para **Demo/fixture interno**, deixando claro que não é um arquivo local do usuário.
- A busca provável agora exibe uma seleção de **MBTiles local existente** a partir de `GEORREF_MBTILES_DIR`, com botão para atualizar a lista.
- Os controles de MBTiles, zoom mínimo, zoom máximo, máximo de tiles e botões de busca receberam explicações via hover do mouse.
- Os três modos de processamento final receberam tooltips explicando custo, robustez e caso de uso recomendado:
  - `Rápido`: menor custo, indicado para AOI pequena e imagem fácil;
  - `Equilibrado`: padrão recomendado para uso geral;
  - `Rigoroso`: mais lento e conservador, indicado para imagens antigas, urbanas ou com risco de falso positivo.
- Ao criar um job de georreferenciamento final, a UI fixa o mapa na AOI em escala aproximada **1:60.000**, bloqueia interações do mapa durante a criação do job e envia explicitamente a geometria do polígono desenhado como AOI.
- A busca provável informa que usa a **área interna do polígono AOI**, não apenas a janela/canvas visível do mapa.

Observação: por segurança do navegador, a UI não escolhe caminhos arbitrários da máquina do usuário. Arquivos `.mbtiles` locais devem estar em `GEORREF_MBTILES_DIR`; a UI lista esse diretório pelo endpoint `/api/v1/tile-cache/mbtiles`.


### Patch Sprint 18.2 — Recovery seguro, AOI explícita e progresso MBTiles

Este patch corrige dois problemas observados em uso real da UI:

- a recuperação por propagação não deve aparecer como sucesso quando não há lote com sementes elegíveis;
- o cache MBTiles precisa mostrar progresso automático, sem depender do usuário clicar repetidamente em “Atualizar MBTiles”.

Mudanças principais:

- Jobs de recuperação para imagem individual falhada retornam `failed` com motivo `no_eligible_seed_images`.
- `recovery_report.json`, `recovery_graph.json` e `recovery_report.md` passam a ser sempre gravados com conteúdo não vazio.
- A UI oculta/desabilita a recuperação quando o job não possui múltiplas imagens e possíveis sementes no lote.
- O `job_report.json` passa a incluir `aoi_report`, com:
  - geometria original desenhada;
  - bbox operacional usado para tiles/cache/indexação/georreferenciamento;
  - informação explícita de que a máscara poligonal interna ainda não é aplicada ao matching.
- A criação/retomada de MBTiles pode rodar em modo assíncrono pela UI (`run_async=true`).
- A UI exibe barra de progresso automática com tiles baixados, pendentes, falhados, ignorados, percentual e tamanho atual do MBTiles.
- O botão “Atualizar MBTiles” passa a servir apenas para recarregar a lista de arquivos locais em `GEORREF_MBTILES_DIR`.
- A expressão “índice visual” foi explicada como uma estrutura de busca baseada em descritores extraídos dos tiles/patches do MBTiles; ela não georreferencia e não gera COG.

Comandos de validação:

```powershell
python -m ruff check .
python -m mypy app
python scripts\smoke_sprint18_2_recovery_mbtiles_ui.py
python -m pytest tests\integration\test_sprint18_2_recovery_mbtiles_ui.py -vv
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=70
```


### Sprint 18.3 — Georreferenciamento real em lote, mosaico local e progresso por imagem

Este sprint consolida o fluxo real existente antes da integração de IA pesada. O objetivo é melhorar o que já existe com RootSIFT/FLANN + `StrongGeometricVerifier`, sem relaxar guardrails de produção.

Principais mudanças:

- jobs com múltiplas imagens passam a gerar `per_image_results`, com status, tentativas, diagnóstico e artefatos por imagem;
- o worker salva progresso intermediário por imagem em `result_payload.progress` e em eventos `georeference_progress`;
- a UI passa a fazer polling automático de jobs `queued/running` e exibe barra de progresso por imagem;
- o matching foi otimizado com cache dos descritores da imagem fonte por job/imagem e redimensionamento controlado para matching;
- a homografia estimada em imagens redimensionadas é reescalada para a resolução original antes do warp;
- candidatos podem ser montados como mosaicos locais 3x3 ao redor do tile candidato, aumentando área de referência e chance de matches reais;
- modo `fast`, `balanced` e `strict` agora também ajustam `max_candidates`, `mosaic_radius`, `zoom_window`, `max_match_dimension` e `flann_checks`;
- modo `strict` pode testar zooms vizinhos de forma controlada;
- relatórios de falha por imagem incluem dica operacional, como aumentar zoom, reduzir AOI ou usar MBTiles local completo.

Comandos de validação:

```powershell
python -m ruff check .
python -m mypy app
python scripts\smoke_sprint18_3_batch_progress.py
python -m pytest tests\unit\test_sprint18_3_candidate_pipeline.py -vv
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=70
```

Observação: a integração de IA pesada continua planejada para sprint posterior. O Sprint 18.3 foca em robustez, desempenho e acompanhamento do fluxo clássico já existente.

### Patch Sprint 18.4 — AOI Web Mercator, referência MBTiles local e nomes de saída

Este patch melhora o uso operacional da UI e do backend para referência local, CRS e artefatos de saída.

Principais mudanças:

- A UI passa a apresentar a AOI desenhada também em `EPSG:3857`, com coordenadas em metros, mantendo o equivalente `EPSG:4326` para compatibilidade.
- O payload do job registra `config.aoi_web_mercator` e o `job_report.json` passa a incluir `operational_bbox`, `operational_bbox_crs`, `operational_bbox_epsg3857` e `ui_aoi_web_mercator`.
- MBTiles passa a gravar metadado `georref:bounds_epsg3857`.
- A UI ganha botão **Limpar lista** em “Lote e jobs”.
- Cards de job passam a mostrar data/hora local de criação, facilitando distinguir execuções sucessivas.
- A referência final passa a incluir opção **MBTiles local existente**, permitindo usar cache local já baixado como referência operacional.
- O backend aceita referência `kind=mbtiles` / `mbtiles://...` no georreferenciamento final, buscando arquivos dentro de `GEORREF_MBTILES_DIR`.
- Saídas de georreferenciamento bem-sucedido passam a usar o nome original da imagem com sufixo `_georref`, por exemplo `imagem_georref.cog.tif`, `imagem_georref_gcps_matches.geojson` e `imagem_georref_gcps_matches.gpkg`.

Comandos de validação:

```powershell
python -m ruff check .
python -m mypy app
python scripts\smoke_sprint18_4_ui_reference_outputs.py
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=70
```

### Patch Sprint 18.4b — Web Mercator operacional, GPKG e consenso espacial na UI

Este patch complementa o Sprint 18.4 para garantir que `EPSG:3857` seja usado como CRS operacional dos cálculos tileados, e não apenas como exibição na UI.

Principais mudanças:

- A AOI desenhada é enviada no payload principal em `EPSG:3857`; o equivalente `EPSG:4326` fica preservado apenas para interoperabilidade com tile math/GeoJSON.
- Cálculos de interseção, área, prior geométrico e consenso espacial multi-imagem usam metros em `EPSG:3857`.
- O cache MBTiles aceita AOI em `EPSG:3857`, converte internamente para tiles XYZ/quadkey quando necessário e grava `georref:bounds_epsg3857` nos metadados.
- A UI inclui referência **MBTiles local existente** como fonte operacional do georreferenciamento final.
- A busca provável exporta também `location_search_results.gpkg`, com camadas para candidatos por imagem, pontos representativos, clusters de consenso e outliers.
- Polígonos de candidatos aparecem no mapa com cores diferentes por imagem e tooltip em hover indicando imagem, candidato e contagem estimada de pontos/feições.
- A UI permite importar GPKG prévio de busca provável para reutilização ou atualização do relatório de consenso.

Interpretação importante: regiões prováveis e consenso espacial são resultados de busca visual e agrupamento espacial, não pontos homólogos validados. Eles servem para direcionar o georreferenciamento final para áreas mais prováveis. Pontos homólogos reais continuam sendo exportados apenas quando o georreferenciamento final passa pelo matcher e pelo `StrongGeometricVerifier`.

Comandos de validação:

```powershell
python -m ruff check .
python -m mypy app
python scripts\smoke_sprint18_4_mercator_gpkg_ui.py
python scripts\smoke_sprint18_4_ui_reference_outputs.py
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=70
```

## Sprint 19.1 — ajustes de saída COG, referência efetiva e UI de camadas

Esta revisão complementa o Sprint 19 com quatro ajustes operacionais:

1. **Camadas da UI separadas**: o mapa base OSM permanece em uma camada fixa. Referências online WMS/XYZ/WMTS são carregadas em uma camada `referenceLayer`, e MBTiles local em `mbtilesLayer`. Ao alternar de WMS para MBTiles, o WMS é limpo e o OSM continua visível. Ao alternar de MBTiles para WMS, o MBTiles é limpo.
2. **Bloqueio de zoom inexistente em MBTiles final**: quando a referência final é MBTiles local, o backend valida os zooms realmente presentes no arquivo. Se o job pedir um `candidate_zoom` ausente, o erro informa os zooms disponíveis. A UI também valida o zoom antes de criar o job.
3. **Relatório de referência efetiva**: `job_report.json` passa a incluir `effective_reference`, indicando se o processamento usou MBTiles local ou fonte online/WMS, o `source_id`, `kind`, `zoom`, `max_tiles`, bounds e caminho/URL efetivamente usados.
4. **Debug de mosaicos e contexto de referência**: quando uma tentativa é aceita, o worker grava imagens em `debug_reference_contexts/` com o tile candidato, o contexto aceito (`tile`, `mosaic_3x3` ou `mosaic_5x5`) e um JSON com bounds/shape. Isso ajuda a confirmar se o mosaico foi montado na ordem correta.

### Saída COG com recorte e resolução preservada

A exportação final não usa mais obrigatoriamente o tamanho completo do tile/mosaico de referência. Depois que a homografia passa no verificador forte, o sistema projeta os cantos da imagem de entrada no espaço da referência, calcula um bbox de saída justo e aplica o warp diretamente nesse recorte.

O objetivo é resolver três problemas observados em testes reais:

- reduzir drasticamente bordas sem informação;
- evitar que o COG final herde a extensão inteira do mosaico 5x5 quando a imagem ocupa só parte dele;
- preservar dimensões próximas às da imagem de entrada, limitado por `max_output_dimension`.

Novos parâmetros opcionais em `config`:

```json
{
  "preserve_source_resolution": true,
  "max_output_dimension": 8192,
  "output_padding_px": 4,
  "crop_output_to_valid_data": true,
  "debug_reference_contexts": true
}
```

O COG final pode ser exportado com 4 bandas RGBA. A quarta banda é alfa/no-data, permitindo que QGIS o desenhe sem bordas pretas quando houver transparência nas áreas fora da imagem original transformada.

## Sprint 19.2 — retry robusto em lote, AOI ampla e ambiente local

O Sprint 19.2 corrige uma limitação observada em lotes maiores: uma imagem podia georreferenciar em uma AOI menor e falhar em um lote maior, mesmo usando o mesmo zoom e o mesmo MBTiles. A causa era que a AOI maior aumentava o número de candidatos possíveis, alterava o ranking visual e podia deixar o candidato correto fora do `top N` testado.

### Mudanças no georreferenciamento em lote

- `max_candidates` agora é adaptado automaticamente por área da AOI operacional e tamanho do lote, desde que o usuário não tenha definido `config.max_candidates` explicitamente.
- Escala padrão do modo `balanced`: AOI menor que `750 km²` mantém o default do modo; `750–2000 km²` usa pelo menos 8 candidatos; `2000–5000 km²` usa pelo menos 12; `5000–10000 km²` usa pelo menos 16; acima de `10000 km²` usa pelo menos 20.
- O modo `strict` usa limites maiores para as mesmas faixas: 12, 18, 24 e 30 candidatos.
- Lotes com 4 ou mais imagens recebem bônus de `+3` candidatos; lotes com 10 ou mais imagens recebem bônus de `+5`.
- O `job_report.json` registra `adaptive_max_candidates_applied` e `adaptive_max_candidates_reason`, facilitando auditar se o aumento veio da área, do lote ou de configuração explícita.
- Se uma imagem do lote falhar, o worker faz um retry automático somente daquela imagem com busca ampliada.
- O retry usa mais candidatos, `flann_checks` maior, `max_match_dimension` maior, todos os preprocessamentos (`gray`, `gray_clahe`, `gray_edges`, `gray_clahe_edges`) e mosaicos até `mosaic_7x7` quando houver tiles suficientes.
- O `job_report.json` passa a registrar `config_effective` e o bloco `sprint19_2`, incluindo quantidade de retries e retries bem-sucedidos.
- Cada imagem passa a registrar `sprint19_2_retry`, indicando se houve retry, quantas tentativas foram feitas antes/depois e a configuração usada no retry.
- O ranking de candidatos ficou determinístico: empate de score visual é ordenado por `patch_id`.
- Foi adicionado suporte opcional a `config.preferred_patch_ids`, permitindo priorizar candidatos conhecidos em reprocessamentos controlados.

Parâmetros opcionais novos em `config`:

```json
{
  "max_candidates": 15,
  "retry_max_candidates": 30,
  "retry_preprocess_modes": ["gray", "gray_clahe", "gray_edges", "gray_clahe_edges"],
  "retry_mosaic_retry_radii": [0, 1, 2, 3],
  "preferred_patch_ids": ["mbtiles-z13-x3004-y4404"]
}
```

Quando `retry_max_candidates` não é informado, o retry também usa piso adaptativo por área: 15 candidatos para AOI pequena, 30 para AOI a partir de `750 km²`, 40 a partir de `2000 km²`, 50 a partir de `5000 km²` e 60 acima de `10000 km²`, sempre respeitando `max_tiles`.

Interpretação operacional: para imagens históricas, zoom maior nem sempre melhora. Nos testes reais, `z13` funcionou melhor que `z14` e `z15`, porque a referência moderna em zoom alto ficou detalhada demais e piorou os matches. Para lotes antigos, o padrão recomendado é começar em `z13`, usar AOI tão justa quanto possível e deixar o Sprint 19.2 ampliar candidatos automaticamente quando a AOI for grande.

### Variáveis de ambiente para desenvolvimento local no Windows

Durante os testes locais, foi identificado que algumas variáveis usadas em Docker não funcionam diretamente fora do Docker.

Para rodar localmente no PowerShell com PostgreSQL instalado no Windows e Celery em modo eager, use um conjunto como este:

```powershell
$env:GEORREF_CELERY_TASK_ALWAYS_EAGER="true"
$env:GEORREF_REDIS_URL="memory://"
$env:GEORREF_ENABLE_DEMO_INDEXES="false"
$env:GEORREF_ENABLE_SYNTHETIC_DEMO="false"
$env:GEORREF_MBTILES_DIR="$PWD\mbtiles"
$env:GEORREF_DATABASE_URL="postgresql://postgres:postgres@localhost:5434/georref"

python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Ajuste usuário, senha, porta e banco conforme a instalação local do PostgreSQL. No teste realizado, o PostgreSQL estava na porta `5434`, não na `5432`.

Comandos úteis de diagnóstico:

```powershell
Get-Service *postgres*
Test-NetConnection localhost -Port 5434
python -c "from app.core.config import get_settings; get_settings.cache_clear(); s=get_settings(); print('eager=', s.celery_task_always_eager); print('redis=', s.redis_url); print('db=', s.database_url)"
python -c "import os, psycopg; conn=psycopg.connect(os.environ['GEORREF_DATABASE_URL'], connect_timeout=5); print('conectou'); conn.close()"
```

Resultado esperado para ambiente local sem Redis externo:

```text
eager= True
redis= memory://
db= postgresql://postgres:postgres@localhost:5434/georref
```

Observações importantes:

- `GEORREF_PROCESS_JOBS_INLINE` não é a variável usada nesta versão. A variável correta é `GEORREF_CELERY_TASK_ALWAYS_EAGER=true`.
- Em Docker Compose, hosts como `postgres` e `redis` funcionam porque são nomes de serviços na rede Docker.
- Fora do Docker, use `localhost` e a porta exposta pelo serviço local.
- Mesmo com Celery eager, configure `GEORREF_REDIS_URL=memory://` para impedir tentativa de conexão em `redis:6379` durante testes locais.
- Para produção/Docker, será necessário revisar novamente as variáveis: `GEORREF_DATABASE_URL` deve voltar para o serviço do compose, por exemplo `postgresql://georref:georref@postgres:5432/georref`, e `GEORREF_REDIS_URL` deve voltar para algo como `redis://redis:6379/0`. O modo eager deve ficar `false` quando houver worker Celery real.

Comandos de validação do Sprint 19.2:

```powershell
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts
node --check app/web/static/app.js
python -m pytest tests/unit/test_sprint19_2_batch_retry.py -vv
python -m pytest `
  tests/unit/test_sprint19_1_output_warp.py `
  tests/unit/test_sprint19_preprocessing_mosaic_cache.py `
  tests/unit/test_sprint18_3_candidate_pipeline.py `
  tests/unit/test_sprint16b_candidate_georeferencing.py `
  -vv
```

## Sprint 19.3 — hardening de tipagem, busca nacional e compatibilidade estática

O Sprint 19.3 fecha ajustes de compatibilidade estática observados após os testes dos Sprints 19.1 e 19.2. O foco não é alterar a lógica de georreferenciamento, mas tornar o código mais explícito para `mypy`, `ruff` e manutenção futura.

Principais mudanças:

- Normalização dos pontos onde identificadores de tiles/candidatos eram tratados ora como tuplas `(z, x, y)`, ora como objetos com atributos `.z`, `.x` e `.y`.
- Ajuste de tipagem em `app/application/location_search.py` para separar de forma mais clara dados de tile, patches candidatos, bounds e metadados serializáveis.
- Correção de anotação em arrays NumPy/OpenCV usados no processamento visual, evitando atribuições incompatíveis entre imagens RGB/RGBA/uint8 e matrizes intermediárias numéricas.
- Remoção de `type: ignore` que deixou de ser necessário depois das correções de tipos.
- Manutenção da compatibilidade dos relatórios de busca provável, candidatos e clusters já esperados pela UI.
- Preservação do comportamento operacional do Sprint 19.2: adaptação de candidatos, retry ampliado e `preferred_patch_ids` continuam disponíveis.

Validação rápida sugerida:

```powershell
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts
node --check app/web/static/app.js
python -m pytest tests/unit/test_sprint19_2_batch_retry.py -vv
python -m pytest tests/unit/test_sprint19_preprocessing_mosaic_cache.py -vv
```

## Patch Sprint 19.3a — limpeza Ruff no retry de georreferenciamento candidato

O Patch 19.3a corrige um apontamento do Ruff no worker de georreferenciamento candidato.

Problema corrigido:

- Em `app/workers/tasks.py`, a montagem de `retry_attempts` usava um `if/else` em que os dois ramos executavam exatamente a mesma compreensão de lista.
- O Ruff reportava `RUF034 Useless if-else condition`.
- Como `CandidateGeoreferenceSuccess` e `CandidateGeoreferenceFailure` expõem `attempts`, o código foi simplificado para uma única expressão:

```python
retry_attempts = [attempt.to_json() for attempt in retry_result.attempts]
```

Efeito prático:

- remove ruído de lint;
- mantém o relatório de tentativas do retry igual ao comportamento anterior;
- evita divergência futura entre ramos redundantes;
- deixa o patch pronto para commit com `ruff check .` limpo.

Validação rápida sugerida:

```powershell
python -m ruff check .
python -m mypy app
```

## Patch Sprint 19.4e — retomada de índices visuais e clarificação de GPKG prévio

O Patch 19.4d corrige a continuidade operacional da busca nacional após a criação de `visual_index_footprints.gpkg`. O arquivo GPKG de footprints do índice visual é útil para auditoria no QGIS, mas não contém os descritores `.npy` necessários para executar as etapas 3 e 4. Por isso, a UI passa a listar explicitamente os índices visuais persistidos em `GEORREF_WORKDIR/reference_indexes` e permite selecionar um índice existente antes de buscar regiões prováveis ou consenso multi-imagem.

Principais mudanças:

- novo endpoint `GET /api/v1/location-search/indexes` para listar índices visuais persistidos no servidor;
- `LocationSearchRegistry.get_index()` agora consegue recarregar `reference_index.json` do disco quando a API reinicia ou a página é recarregada;
- a UI ganhou seletor **Índice visual existente** e botão **Atualizar índices**;
- quando há um único índice persistido, a UI pode selecioná-lo automaticamente;
- os botões das etapas 3 e 4 passam a depender do índice selecionado, não do upload de GPKG;
- o upload de `visual_index_footprints.gpkg` passa a exibir aviso claro de que esse GPKG é auditoria dos footprints e não substitui o índice visual com descritores;
- os textos de GPKG prévio foram ajustados: GPKG prévio serve para reutilizar/anexar resultados de busca/consenso, enquanto o índice visual deve ser selecionado na lista de índices.

Fluxo recomendado para retomar uma busca nacional:

1. Criar o índice visual a partir do MBTiles local.
2. Baixar `visual_index_footprints.gpkg` apenas para auditoria/QGIS, se necessário.
3. Se a página for recarregada ou a API reiniciada, clicar em **Atualizar índices**.
4. Selecionar o índice em **Índice visual existente**.
5. Executar **Buscar regiões prováveis da 1ª imagem** ou **Buscar consenso espacial multi-imagem**.

## Patch Sprint 19.4c — limpeza de runtime, status de indexação visual e ajustes de layout

O Patch 19.4c consolida ajustes observados após testes locais da busca nacional e da criação de índice visual a partir de MBTiles. O foco é evitar consumo acumulado de disco, tornar a indexação visual mais explícita para o usuário e melhorar a disposição dos controles da busca nacional na UI.

Principais mudanças:

- Novo endpoint `POST /api/v1/runtime/cleanup` para remover dados volumosos gerados em runtime.
- A limpeza remove uploads, artefatos e índices visuais temporários em `workdir/reference_indexes`, preservando MBTiles, jobs e GPKGs prévios importados.
- A UI ganhou o botão **Limpar artifacts e uploads**, disponível na seção **Lote e jobs**.
- Ao clicar em **Criar índice de busca visual**, a UI passa a alterar imediatamente o status para “Etapa 2/4 iniciada”, bloqueia temporariamente os controles da busca nacional e muda o texto do botão para **Criando índice visual...** até a resposta da API.
- A API passa a tratar `MemoryError` na criação de índice visual MBTiles com mensagem operacional clara, recomendando reduzir AOI, `max_patches` ou escalas.
- A área de busca nacional foi ajustada em grid responsivo, melhorando alinhamento dos botões, campos e legendas em telas largas e médias.
- O botão de limpeza não apaga o diretório de MBTiles (`GEORREF_MBTILES_DIR`) nem o repositório de jobs, para evitar perda de referência local e histórico operacional.

Endpoint novo:

```text
POST /api/v1/runtime/cleanup
```

Payload padrão usado pela UI:

```json
{
  "uploads": true,
  "artifacts": true,
  "reference_indexes": true
}
```

Resposta esperada:

```json
{
  "removed_paths": ["..."],
  "removed_files": 0,
  "removed_bytes": 0,
  "preserved_paths": ["..."]
}
```

Fluxo recomendado após o patch:

1. Subir Redis, API e Celery com diretórios locais fora do OneDrive, por exemplo `C:\georref_runtime`.
2. Criar ou selecionar MBTiles local.
3. Clicar em **Criar índice de busca visual** e aguardar status de conclusão.
4. Baixar `visual_index_footprints.gpkg` se desejar auditar/reutilizar footprints do índice.
5. Quando o runtime acumular muitos arquivos, usar **Limpar artifacts e uploads**.

Validação rápida sugerida:

```powershell
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts
node --check app/web/static/app.js
```

## Patch Sprint 19.4b — diagnóstico das melhores falhas e revisão da busca nacional/GPKG

O Patch 19.4b melhora a leitura operacional de falhas reais de matching e reorganiza o fluxo de busca nacional por localização provável na UI. O objetivo é separar melhor as etapas de índice, busca da primeira imagem, consenso multi-imagem e reutilização de GPKG, além de reduzir confusão quando uma imagem falha apesar de ter candidatos parcialmente promissores.

Principais mudanças:

- `job_report.json` e `image_###_result.json` passam a incluir `best_failed_attempts`, um resumo ordenado das melhores tentativas rejeitadas por imagem.
- `best_failed_attempts` prioriza tentativas com mais inliers, melhor razão de inliers, mais matches brutos, menor RMSE e maior score visual.
- Cada tentativa resumida traz `patch_id`, `rank`, `score_visual`, `raw_matches`, `inliers`, `inlier_ratio`, `rmse_px`, `p95_px`, `verifier_reasons`, `preprocess_mode`, `reference_context`, contagem de features e `diagnostic_interpretation`.
- O relatório geral de lote passa a incluir `best_failed_attempts_by_image` e um agregado `best_failed_attempts`, facilitando identificar se a falha foi por candidato fora do top-N, instabilidade geométrica, poucos matches ou homografia implausível.
- A construção do índice visual MBTiles exporta `visual_index_footprints.gpkg`, com footprints dos patches `1x1`, `3x3` e `5x5`, para auditoria e reutilização posterior.
- A busca de regiões prováveis da 1ª imagem agora usa o mesmo pipeline de exportação da busca em lote, gerando GeoJSON e GPKG reutilizáveis.
- A busca de consenso espacial multi-imagem fica desabilitada na UI quando há menos de duas imagens enviadas.
- A UI diferencia melhor `GPKG prévio de busca/consenso/índice`, `GPKG prévio selecionado` e modo de uso: ignorar, reutilizar ou atualizar consenso.
- A UI exibe links de download para artefatos do índice visual e da busca provável/consenso.
- Foram adicionados endpoints para download seguro de artefatos da busca nacional e do índice visual:

```text
GET /api/v1/location-search/indexes/{index_id}/artifacts/{artifact_name}
GET /api/v1/location-search/batch-jobs/{job_id}/artifacts/{artifact_name}
```

Interpretação operacional do novo diagnóstico:

- `too_few_matches`: poucos matches brutos; a referência pode estar fora da região correta ou visualmente muito diferente.
- `too_few_inliers`: houve matches, mas não houve consenso geométrico suficiente; tente AOI menor, modo `strict` ou mais candidatos.
- `high_leave_one_out_rmse`: houve inliers, mas a homografia é instável; refine AOI ou use candidatos/consenso espacial.
- `implausible_*` ou `excessive_*`: a homografia estimada foi geometricamente implausível; provável falso candidato.

Validação rápida sugerida:

```powershell
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts
node --check app/web/static/app.js
python -m pytest tests/unit/test_sprint19_2_batch_retry.py -vv
```

## Patch Sprint 19.4a — progresso granular, cancelamento de job e hardening da UI durante processamento

O Patch 19.4a corrige problemas observados em teste real com lote de 10 imagens, AOI ampla e MBTiles z13: o processamento não estava travado, mas o retry de uma imagem podia durar muitos minutos sem nova atualização visível na UI. O patch também reforça o estado operacional da interface durante jobs longos.

Principais mudanças:

- `georeference_from_reference_tiles()` passa a aceitar `progress_callback`, chamado durante cada candidato, contexto de referência e modo de pré-processamento.
- O `result_payload.progress` agora pode conter `attempt_index`, `estimated_attempts_total`, `candidate_index`, `candidates_total`, `patch_id`, `reference_context`, `preprocess_mode`, `elapsed_seconds`, `raw_matches`, `inliers`, `attempt_status` e `attempt_reason`.
- O percentual passa a avançar dentro da imagem, e não apenas ao mudar de imagem.
- O worker salva progresso granular durante `matching_candidates` e `retry_failed_image`, permitindo polling útil pela UI mesmo em retries longos.
- O botão **Cancelar job** foi adicionado à UI e chama `POST /api/v1/jobs/{job_id}/cancel`. O worker verifica cancelamento entre tentativas e grava `job_report.json` de cancelamento.
- O botão **Criar job** e controles críticos de upload/referência/AOI ficam bloqueados enquanto houver job ativo em `queued`, `running` ou `cancel_requested`.
- O mapa é reenquadrado e mantido operacionalmente na AOI em escala aproximada 1:60.000 durante o job; ao finalizar, as camadas base/referência/MBTiles são atualizadas para reduzir estados visuais quebrados após processamento longo.
- O retry padrão do modo `balanced` ficou menos explosivo: mantém preprocessamentos principais e mosaicos até 5x5 por padrão. `mosaic_7x7` permanece no modo `strict` ou quando configurado explicitamente.
- Foram adicionados limites cooperativos por imagem/retry via `max_seconds_per_image` e `max_seconds_per_retry`. Defaults: `fast=90s`, `balanced=180s`, `strict=420s`.

Novos parâmetros opcionais em `config`:

```json
{
  "max_seconds_per_image": 180,
  "max_seconds_per_retry": 180,
  "retry_mosaic_retry_radii": [0, 1, 2],
  "retry_preprocess_modes": ["gray", "gray_clahe_edges"]
}
```

Para lotes grandes e AOI acima de 5.000 km², recomenda-se começar com modo `fast` ou `balanced` conservador, validar candidatos/footprints aceitos e só então reprocessar imagens difíceis em `strict`.

Validação rápida sugerida:

```powershell
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts
node --check app/web/static/app.js
```

## Sprint 19.4 — pacote ZIP de artefatos, progresso UI, timestamps e memória espacial

O Sprint 19.4 fecha ajustes operacionais importantes para uso com lotes grandes de imagens. O foco é reduzir trabalho manual na UI, melhorar auditoria temporal dos jobs e aproveitar os sucessos já obtidos no próprio lote para guiar retries posteriores.

Principais mudanças implementadas:

- Novo endpoint `GET /api/v1/jobs/{job_id}/artifacts.zip`, que gera um pacote ZIP com todos os artefatos registrados do job. O download individual por artefato continua disponível em `GET /api/v1/jobs/{job_id}/artifacts/{artifact_name}`.
- A UI passa a exibir o botão **Baixar pacote ZIP** na seção de artefatos do job, ao lado dos links individuais.
- A seção de artefatos da UI ganhou rolagem vertical com altura limitada, evitando que lotes extensos estiquem demais a página quando há dezenas de COGs, GeoJSONs, GPKGs e JSONs auxiliares.
- O card de progresso do georreferenciamento mostra fase, percentual, imagem atual, total de imagens, sucessos e falhas durante o polling do job.
- Os defaults de `min_zoom`, `max_zoom`, `candidate_zoom` e indexação pela UI voltam para `13`, valor mais robusto para imagens históricas em testes reais com AOI ampla.
- O `job_report.json` passa a incluir bloco `timing` com `job_created_at`, `processing_started_at`, `processing_finished_at` e `processing_duration_seconds`.
- Em lotes, cada imagem gera também `image_###_result.json`, contendo status, tentativas, diagnóstico, artefatos, retry usado e bloco `timing` próprio.
- Imagens aprovadas passam a registrar `accepted_footprint` com bounds e bbox em `EPSG:3857`.
- O lote bem-sucedido ou parcialmente bem-sucedido gera `accepted_footprints.gpkg`, com camada `accepted_footprints`, servindo como memória espacial do projeto para auditoria e reprocessamentos.
- O retry automático de falhas passa a priorizar patches aprovados anteriormente no lote e sua vizinhança 3x3 quando os IDs seguem o padrão tileado `...-z{z}-x{x}-y{y}`.
- A construção de índice visual a partir de MBTiles passa a gerar descritores multiescala `1x1`, `3x3` e `5x5`, sem modificar o MBTiles original.
- O modo `strict` usa por padrão todos os preprocessamentos (`gray`, `gray_clahe`, `gray_edges`, `gray_clahe_edges`) e mosaicos até `mosaic_7x7`.

### Situação dos itens a–j

| Item | Situação no Sprint 19.4 | Observação |
|---|---|---|
| a) `max_candidates` adaptativo por área e tamanho do lote | Já implementado no Sprint 19.2 | Mantido e documentado em `config_effective`. |
| b) Config efetiva no `job_report` | Já implementado no Sprint 19.2 | Inclui área, razão adaptativa e limites efetivos. |
| c) Índice visual multiescala 1x1, 3x3, 5x5 | Implementado neste Sprint 19.4 para MBTiles | O índice visual do MBTiles passa a conter patches base e mosaicos 3x3/5x5. |
| d) Busca baseada em múltiplas imagens-sonda | Já implementado desde Sprint 17 | `search_uploaded_batch` processa múltiplas imagens e exporta candidatos por imagem. |
| e) Consenso espacial por imagens aprovadas | Parcialmente já implementado | A busca provável já calcula clusters por múltiplas imagens; o Sprint 19.4 adiciona footprints aceitos do georreferenciamento final. |
| f) Retry de falhas priorizando vizinhança dos footprints aprovados | Implementado neste Sprint 19.4 | O retry usa patches aprovados anteriormente e vizinhança 3x3 como `preferred_patch_ids`. |
| g) GPKG de footprints aceitos como memória espacial | Implementado neste Sprint 19.4 | Gera `accepted_footprints.gpkg`. |
| h) Diagnóstico “candidato correto fora do top N por AOI ampla” | Já implementado no Sprint 19.2 | Diagnósticos recomendam AOI menor, `max_candidates` maior, zoom menor ou mosaico maior. |
| i) Modo rigoroso com `mosaic_7x7` e mais preprocessamentos | Consolidado neste Sprint 19.4 | `strict` agora usa `[0,1,2,3]` e todos os preprocessamentos. |
| j) Múltiplos preprocessamentos | Já implementado no Sprint 19 | Mantidos `gray`, `gray_clahe`, `gray_edges`, `gray_clahe_edges`. |

Endpoints adicionados/alterados:

```text
GET /api/v1/jobs/{job_id}/artifacts.zip
GET /api/v1/jobs/{job_id}/artifacts/{artifact_name}
```

Artefatos auxiliares novos em georreferenciamento em lote:

```text
image_001_result.json
image_002_result.json
...
accepted_footprints.gpkg
```

Validação rápida sugerida:

```powershell
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts
node --check app/web/static/app.js
python -m pytest tests/integration/test_jobs_api.py -vv
python -m pytest tests/unit/test_sprint19_2_batch_retry.py -vv
```

Observação: em ambiente local, os testes que carregam a aplicação exigem as dependências do projeto instaladas, incluindo `psycopg`.



## Patch Sprint 19.4e — Upload desacoplado, artefatos ZIP da busca, overlays no mapa, config avançada e JSON robusto no Windows

O Patch 19.4e consolida o fluxo de busca nacional antes do georreferenciamento final:

- adiciona botão **Enviar imagens sem criar job**, permitindo usar as etapas 3 e 4 sem disparar georreferenciamento;
- adiciona campo **Configuração avançada** em JSON para mesclar parâmetros em `config`, incluindo `max_candidates`, `retry_max_candidates`, `preprocess_modes`, `retry_preprocess_modes`, `mosaic_retry_radii`, `retry_mosaic_retry_radii`, `preferred_patch_ids`, `max_seconds_per_image` e `max_seconds_per_retry`;
- adiciona download único `artifacts.zip` para todos os artefatos de uma busca provável/consenso multi-imagem;
- corrige links de download da busca provável para usar nomes-base dos artefatos, evitando erro de "Nome de artefato inválido";
- adiciona barra de rolagem na lista de artefatos da busca provável para evitar expansão excessiva da página;
- adiciona overlays ativáveis/desativáveis no mapa para `candidate_points`, `candidates_by_image`, `consensus_clusters` e `outliers`;
- adiciona hover/tooltip com `rank`, imagem, `score`, `visual`, `cluster_id`, `mean_score` e suporte;
- adiciona botão lateral **Tutorial** com passo a passo da busca nacional, explicação dos arquivos gerados e atributos principais;
- preserva o nome original do arquivo de imagem em JSON/GeoJSON/GPKG por meio de `original_filename`/`image_name`, facilitando auditoria no QGIS;
- torna o repositório JSON local mais robusto em Windows com arquivo temporário único por gravação e retry/backoff em `repository.save()`, reduzindo `WinError 5`;
- ajusta a limpeza de runtime para remover uploads/artefatos sem apagar MBTiles, jobs, GPKGs prévios ou índices visuais por padrão.

Observação operacional: a escala/canvas da UI é visual. O georreferenciamento usa a geometria da AOI enviada no payload. A UI tenta preservar a escala aproximada de 1:60.000 durante jobs para evitar confusão visual, mas o fator decisivo para o processamento é a geometria da AOI.



## Patch Sprint 19.4f — overlays acima da AOI, tutorial expandido e persistência JSON tolerante a lock

O Sprint 19.4f refinou o fluxo de busca nacional e a experiência de análise no mapa.

Principais mudanças:

- As camadas geradas pelas etapas 3 e 4 agora ficam acima da AOI no mapa, com `zIndex` maior, permitindo manter a AOI visível enquanto o usuário inspeciona candidatos, pontos, clusters e outliers.
- O hover das camadas de busca foi corrigido para priorizar feições com informação operacional e exibir texto preto sobre fundo branco, com melhor contraste.
- As camadas de busca foram aproximadas do canvas/mapa em uma área de controles própria, facilitando ativar/desativar `Candidate by image`, `Candidate points`, `Consensus clusters` e `Outliers`.
- A etapa 3 agora altera o texto do botão para `Buscando regiões prováveis da 1ª imagem...` enquanto processa e restaura o texto original ao final.
- A etapa 4 agora altera o texto do botão para `Buscando consenso espacial multi-imagem...` enquanto processa e restaura o texto original ao final.
- Os artefatos da etapa 3 e da etapa 4 passaram a ter áreas separadas na UI, com downloads em ZIP separados para evitar mistura entre busca da primeira imagem e consenso multi-imagem.
- O Tutorial foi expandido com fluxo recomendado, exemplos de AOI refinada, explicação das camadas do mapa, descrição dos arquivos gerados e exemplo de JSON avançado com `preferred_patch_ids`.
- O callback de progresso do worker passou a usar salvamento tolerante a falhas transitórias do backend JSON: falha temporária em `repository.save()` durante progresso não aborta a imagem.
- O backend JSON reforçou `repository.save()` com arquivo temporário único por tentativa e retry/backoff mais longo para reduzir `WinError 5` em Windows.
- O campo de configuração avançada do georreferenciamento continua sendo mesclado em `config`, permitindo informar `preferred_patch_ids`, `max_candidates`, `retry_max_candidates`, `preprocess_modes`, `retry_preprocess_modes`, `mosaic_retry_radii`, `retry_mosaic_retry_radii`, `max_match_dimension`, `flann_checks` e tempos máximos.
- O botão `Enviar imagens sem criar job` continua sendo o caminho correto para liberar as etapas 3 e 4 sem iniciar georreferenciamento final.

Observação operacional:

- A AOI usada no georreferenciamento final é a geometria enviada no payload. O mapa/canvas é uma ferramenta de inspeção, mas os controles de job ficam bloqueados durante processamento para evitar alterações acidentais de contexto visual.
- Para QGIS, o arquivo principal da etapa 4 continua sendo `location_search_results.gpkg`, com camadas `candidates_by_image`, `candidate_points`, `consensus_clusters` e `outliers`.

## Sprint 20 — Consolidação 19.4g/19.5, guarda WMS e diagnóstico visual completo por tentativa

## Objetivo

Consolidar a versão mais recente do webservice após os patches 19.4e/19.4f, incorporando a guarda operacional pedida para o uso de WMS como referência final e adicionando a camada de diagnóstico visual/vetorial de baixo risco para tentativas de matching reprovadas.

## Escopo implementado

### Guarda WMS/MBTiles na UI

- Atualização da UI para identificar se a referência final é `MBTiles local` ou `WMS` no clique de **Criar job**.
- Confirmação explícita via janela nativa do navegador quando a referência final é WMS.
- Interrupção segura do fluxo quando o usuário cancela a confirmação WMS.
- Registro no payload/config do job de:
  - `final_reference_kind_reviewed_by_ui`;
  - `final_reference_wms_confirmed_by_user`.
- Atualização do cabeçalho da UI para Sprint 20.

### Diagnóstico visual/vetorial de matching

- `best_failed_attempts` agora é top 3 por imagem, ordenado por proximidade de aprovação geométrica: mais inliers, melhor razão de inliers, mais matches brutos, menor RMSE e maior score visual.
- Cada tentativa com matches passa a registrar `diagnostic_artifacts` no JSON da tentativa.
- Para cada tentativa diagnosticável, o pipeline grava em `attempt_diagnostics/`:
  - `*_matches.json` com coordenadas de todos os matches, inliers e rejeitados;
  - `*_matches.geojson` com todos os matches;
  - `*_inliers.geojson` com matches aceitos pelo verificador;
  - `*_rejected_inliers.geojson` com matches rejeitados/outliers;
  - `*_rejected_inliers.gpkg` quando Fiona/GPKG estiver disponível;
  - `*_visual.jpg` lado a lado, sem desenhar todos os matches quando houver excesso, com amostragem de linhas verdes/vermelhas, patch, métricas, status e razão de rejeição.
- O JPG diagnóstico usa verde para inliers/aceitos e vermelho para matches rejeitados/outliers.
- O diagnóstico não altera a decisão geométrica nem derruba o job: erro ao gerar artefato diagnóstico é registrado como `diagnostic_error` na tentativa.
- O worker empacota os diagnósticos em ZIP:
  - `attempt_diagnostics.zip` para job de imagem única;
  - `image_###_attempt_diagnostics.zip` para jobs em lote.
- O GeoJSON é o fallback obrigatório; o GPKG é best-effort e só aparece quando a dependência geoespacial está disponível.

## Justificativa operacional

WMS é útil para visualização e pode ser usado como referência externa, mas não tem a mesma reprodutibilidade operacional de um MBTiles local: a resposta depende do servidor, da disponibilidade, da escala solicitada, de políticas do provedor, de camadas publicadas e de eventuais mudanças no serviço. Por isso, o Sprint 20 força uma decisão explícita do usuário antes de criar jobs finais com WMS.

A camada de diagnóstico visual/vetorial acelera a análise de falhas sem mudar o algoritmo decisório: quando uma imagem não passa no verificador forte, o usuário consegue abrir rapidamente os três candidatos mais promissores e inspecionar se a falha veio de poucos matches, concentração espacial ruim, homografia implausível, candidato visual errado ou parâmetros conservadores demais.

## Arquivos alterados

- `app/web/static/app.js`
- `app/web/static/index.html`
- `app/core/georeferencing/candidate_pipeline.py`
- `app/workers/tasks.py`
- `README.md`
- `scripts/smoke_sprint20_ui_reference_guard.py`
- `scripts/smoke_sprint20_attempt_diagnostics.py`
- `docs/SPRINT_20.md`

## Validação

```powershell
node --check app/web/static/app.js
python scripts/smoke_sprint20_ui_reference_guard.py
python scripts/smoke_sprint20_attempt_diagnostics.py
python -m compileall -q app scripts
python -m ruff check .
python -m mypy app
```

## Observações

- A confirmação WMS é uma guarda de UX e auditoria operacional. A validação backend de termos/licença continua em `app.core.reference_sources.validate_reference_selection`.
- A referência MBTiles local continua sendo o caminho recomendado para jobs finais reprodutíveis quando o usuário já gerou ou possui cache local adequado.
- Os artefatos de diagnóstico são auxiliares de inspeção; não devem ser interpretados como evidência de georreferenciamento aprovado quando o status da tentativa ou da imagem for `rejected`, `needs_review` ou `failed`.


---

## Sprint 21 — modos Diagnóstico e Bootstrap intralote

O Sprint 21 adiciona dois modos ao processamento final:

```text
Modo de processamento:
[ Rápido ]
[ Balanceado ]
[ Estrito ]
[ Diagnóstico ]
[ Bootstrap intralote ]
```

### Diagnóstico

O modo diagnóstico tem foco em **entender**. Ele roda tentativas controladas com candidatos, zooms, mosaicos e pré-processamentos, salva evidências humanas e explica por que uma tentativa foi aceita ou rejeitada.

Ele ajuda a responder se a AOI está errada ou imprecisa, se o zoom está alto/baixo demais, se há matches mas poucos inliers, se os inliers estão concentrados, se o candidato correto foi rejeitado por threshold, se o algoritmo caiu em área parecida ou se é necessário tentar mosaico maior ou matcher de IA/local features mais robusto.

Artefatos por imagem:

```text
image_001/
  summary.json
  candidate_rankings.csv
  visual_report.html
  rejected_by_reason/
  attempt_diagnostics.zip
```

### Bootstrap intralote

O modo Bootstrap intralote roda o fluxo normal contra MBTiles/WMS, separa imagens com sucesso e imagens falhadas, transforma as imagens bem-sucedidas em referências temporárias internas e tenta recuperar as falhadas em ciclos iterativos.

O ciclo para quando todas georreferenciam, quando o número de imagens georreferenciadas para de subir, ou quando atinge os limites configurados.

Travas aceitas no JSON avançado:

```json
{
  "enable_batch_bootstrap": true,
  "max_bootstrap_iterations": 5,
  "min_seed_images": 2,
  "min_seed_confidence": 0.75,
  "max_reference_images_per_failed_image": 8,
  "accept_only_if_improves_confidence": true,
  "require_spatial_overlap": true,
  "export_bootstrap_graph": true
}
```

Artefatos novos:

```text
batch_bootstrap_report.json
batch_bootstrap_graph.geojson
```

Documento detalhado: `docs/SPRINT_21.md`.

### Patch Sprint 21.1 — Serviço puro de AOI automatizada por imagem

O Patch 21.1 inicia o bloco **Sprint 21.x — AOI automatizada por imagem**, ainda sem alterar UI nem worker de georreferenciamento. O objetivo deste patch é criar a lógica de domínio que transforma os resultados da busca provável em lote e do consenso espacial em uma decisão operacional de AOI por imagem.

A nova rotina fica isolada em `app/core/auto_aoi/`:

```text
app/core/auto_aoi/__init__.py
app/core/auto_aoi/types.py
app/core/auto_aoi/policy.py
app/core/auto_aoi/geometry.py
app/core/auto_aoi/service.py
```

A entrada esperada é compatível estruturalmente com `BatchLocationSearchResult`, mais a AOI original e uma `AutoAoiPolicy`. A saída é um `AutoAoiResult` com uma `AutoAoiDecision` por imagem.

Estratégias implementadas no 21.1:

```text
rank1_strong
consensus_candidate
topk_union
original_aoi_fallback
rejected_empty_geometry
rejected_low_score
rejected_large_union
```

Regras principais:

- `rank1_strong`: usa o melhor candidato quando score visual, score total, gap rank1-rank2 e ausência de outlier passam na política.
- `consensus_candidate`: quando o rank1 é fraco, ambíguo ou outlier, permite escolher o melhor candidato da própria imagem que esteja dentro de um cluster de consenso aceito.
- `topk_union`: quando rank1/rank2 são ambíguos e não há consenso confiável, usa a união dos top-k candidatos para reduzir a AOI sem apostar tudo em um único polígono.
- `original_aoi_fallback`: usado quando não há candidatos ou quando a política manda preservar a AOI original.
- `rejected_low_score`, `rejected_empty_geometry` e `rejected_large_union`: registram por que a AOI automatizada foi rejeitada e caem para a AOI original quando `fallback_to_original_aoi=true`.

Guardrails já presentes no 21.1:

- não usa `rank1` cegamente;
- calcula `rank_gap` entre rank1 e rank2;
- identifica candidatos outliers a partir da estrutura atual de `outliers`;
- infere suporte de cluster usando `supporting_images` + interseção/centro do candidato no bbox do cluster;
- aplica buffer percentual com piso mínimo em metros;
- limita a AOI automatizada à AOI original quando `clamp_to_original_aoi=true`;
- rejeita AOIs vazias ou grandes demais em relação à AOI original;
- mantém fallback explícito para a AOI original;
- não adiciona dependências pesadas nem pacotes de IA.

Políticas default:

```text
conservative: score_visual >= 0.85, score_total >= 0.82, gap >= 0.05, max_area_ratio = 0.40
balanced:     score_visual >= 0.80, score_total >= 0.78, gap >= 0.03, max_area_ratio = 0.60
aggressive:   score_visual >= 0.72, score_total >= 0.70, gap >= 0.01, max_area_ratio = 0.75
```

O 21.1 não muda o comportamento de produção por si só. A UI pós-consenso, o endpoint de prévia e o uso efetivo das AOIs no worker ficam para os patches seguintes do Sprint 21.x.

### Patch Sprint 21.2 — Endpoint de prévia das AOIs automatizadas

O Patch 21.2 expõe a decisão de AOI automatizada como uma prévia de backend após a busca provável em lote e o consenso espacial, antes de qualquer criação de job final de georreferenciamento.

Endpoint adicionado:

```http
POST /api/v1/location-search/batch-jobs/{job_id}/auto-aois/preview
```

O payload aceita os mesmos modos da política pura:

```json
{
  "mode": "balanced",
  "buffer_percent": 0.15,
  "min_buffer_m": 300,
  "top_k_union": 3,
  "clamp_to_original_aoi": true,
  "fallback_to_original_aoi": true,
  "export_artifacts": true,
  "artifact_formats": ["geojson", "gpkg"]
}
```

O campo `original_aoi` é opcional. Quando não é enviado, o backend deriva a AOI operacional a partir do footprint do índice visual e, se necessário, da união dos candidatos do batch. Isso permite usar a prévia imediatamente depois do `batch-jobs`, mesmo antes da UI do Patch 21.3 passar a controlar explicitamente essa AOI.

A resposta retorna uma decisão por imagem, resumo agregado e artefatos opcionais:

```text
summary.image_count
summary.auto_aoi_count
summary.consensus_candidate_count
summary.topk_union_count
summary.fallback_original_count
summary.high_confidence_count
summary.medium_confidence_count
summary.low_confidence_count
decisions[]
artifacts[]
```

Artefatos opcionais gerados no diretório do batch job:

```text
auto_aoi_preview_report.json
auto_image_aois_preview.geojson
auto_image_aois_preview.gpkg
```

Guardrails do 21.2:

- o endpoint apenas calcula prévia, não cria job final;
- cada imagem recebe uma decisão explícita, mesmo quando cair em fallback para a AOI original;
- a política é idempotente para o mesmo `job_id` e os mesmos parâmetros;
- a exportação de artefatos sobrescreve a prévia anterior do mesmo batch de forma determinística;
- não há dependência de IA nem alteração do worker de georreferenciamento.

Validação específica:

```powershell
python -m pytest tests/unit/test_sprint21_1_auto_aoi.py
python -m pytest tests/unit/test_sprint21_2_auto_aoi_policy_modes.py
python -m pytest tests/integration/test_sprint21_2_auto_aoi_preview_api.py
```

### Patch Sprint 21.3 — UI pós-consenso para AOIs automatizadas

O Patch 21.3 conecta a UI operacional ao endpoint do 21.2. Depois da etapa 4 de consenso espacial multi-imagem, a interface habilita o botão:

```text
5. Usar AOIs automatizadas por imagem
```

Esse botão abre o painel de prévia, onde o usuário escolhe:

```text
modo: conservative, balanced ou aggressive
buffer percentual
buffer mínimo em metros
limitar AOIs à AOI original
usar consenso como reforço
permitir fallback para AOI original
```

Ao gerar a prévia, a UI chama:

```http
POST /api/v1/location-search/batch-jobs/{job_id}/auto-aois/preview
```

A UI envia explicitamente a AOI desenhada como `original_aoi`, em EPSG:3857, e solicita artefatos de prévia em GeoJSON e GPKG. A resposta é renderizada em três lugares:

- painel resumo com contagens por estratégia/confiança/fallback;
- tabela por imagem com estratégia, confiança, score, gap, cluster e status;
- nova camada OpenLayers **AOIs automatizadas**, com tooltip por polígono.

A camada usa estilos distintos para alta confiança, média confiança e fallback. Ao passar o mouse sobre uma AOI automatizada, a UI mostra imagem, estratégia, scores, gap, cluster, buffer e motivo da decisão.

A ação **Aplicar AOIs ao job** não cria job automaticamente. Ela marca a prévia como aplicada e injeta no próximo payload de georreferenciamento:

```json
{
  "config": {
    "auto_aoi": {
      "enabled": true,
      "mode": "balanced",
      "policy": {},
      "summary": {},
      "decisions": [],
      "preview_job_id": "...",
      "preview_artifacts": [],
      "fallback": {
        "enabled": true,
        "levels": [
          {"name": "auto_aoi_30", "source": "selected", "buffer_percent": 0.30},
          {"name": "top3_union_15", "source": "topk", "top_k": 3, "buffer_percent": 0.15},
          {"name": "top5_union_20", "source": "topk", "top_k": 5, "buffer_percent": 0.20},
          {"name": "original_aoi", "source": "original"}
        ]
      }
    }
  }
}
```

Guardrails do 21.3:

- o botão fica desabilitado até existir resultado da etapa 4;
- a prévia é invalidada quando a AOI ou a lista de uploads muda;
- imagens em fallback para AOI original aparecem em aviso explícito;
- o usuário pode baixar o GPKG de prévia antes de criar o job;
- a UI deixa claro que a AOI automatizada é hipótese operacional, não validação geométrica;
- o worker ainda não usa as AOIs por imagem neste patch; isso fica para o 21.4.

Arquivos alterados no 21.3:

```text
app/web/static/index.html
app/web/static/app.js
app/web/static/styles.css
README.md
docs/SPRINT_21.md
```

Validação específica:

```powershell
node --check app/web/static/app.js
python -m ruff check .
python -m mypy app
python -m pytest
```

### Patch Sprint 21.4 — Worker com AOI operacional por imagem

O Patch 21.4 ativa o uso efetivo das decisões de `config.auto_aoi` no job de georreferenciamento em lote. Quando a UI aplica a prévia do 21.3, o worker passa a resolver, imagem por imagem, a decisão correspondente por `asset_uri`, `image_id` ou `image_index` e monta uma referência operacional com `bounds` individualizados.

Fluxo operacional do worker:

```text
1. Resolver a imagem atual do lote
2. Procurar a decisão `auto_aoi` correspondente
3. Se houver decisão selecionada e bounds válidos, usar esses bounds como AOI operacional
4. Se não houver decisão, ou se os bounds forem inválidos, usar a AOI original
5. Rodar o pipeline normal de georreferenciamento, sem relaxar o verificador forte
6. Se falhar e `fallback.enabled=true`, tentar níveis de fallback
7. Registrar a decisão, os bounds usados, tentativas e nível que obteve sucesso
```

O comportamento antigo fica preservado quando `config.auto_aoi.enabled` está ausente ou falso. O verificador geométrico forte continua sendo obrigatório; AOI automática só muda onde o sistema procura, não muda thresholds de qualidade.

Fallbacks suportados no 21.4:

```text
source=selected  -> expande/reusa a AOI selecionada da decisão
source=original  -> volta para a AOI original do job
source=topk      -> só é usado se o payload trouxer geometria top-k explícita no metadata; caso contrário fica registrado como skipped
```

Como o payload do 21.3 envia a AOI final escolhida, mas não todos os bboxes top-k originais, os níveis `top3_union_15` e `top5_union_20` são auditados como indisponíveis quando a geometria top-k não estiver no `metadata`. O fallback para `original_aoi` permanece garantido.

Cada resultado por imagem pode receber um bloco:

```json
{
  "auto_aoi": {
    "enabled": true,
    "decision_found": true,
    "strategy": "rank1_strong",
    "confidence": "high",
    "selected_bounds": {"minx": -43.8, "miny": -22.8, "maxx": -43.7, "maxy": -22.7, "crs": "EPSG:4326"},
    "effective_initial_bounds": {"minx": -43.8, "miny": -22.8, "maxx": -43.7, "maxy": -22.7, "crs": "EPSG:4326"},
    "successful_fallback_level": "initial",
    "attempt_count": 1,
    "attempts": []
  }
}
```

O relatório final do job também inclui `result.sprint21.auto_aoi`, com contagens de imagens com payload de AOI, sucessos na AOI inicial, sucessos após fallback e tentativas que voltaram para a AOI original.

Arquivos principais alterados no 21.4:

```text
app/workers/tasks.py
app/web/static/app.js
tests/unit/test_sprint21_4_auto_aoi_worker_helpers.py
README.md
docs/SPRINT_21.md
```

Validação específica:

```powershell
node --check app/web/static/app.js
python -m pytest tests/unit/test_sprint21_1_auto_aoi.py tests/unit/test_sprint21_2_auto_aoi_policy_modes.py tests/unit/test_sprint21_4_auto_aoi_worker_helpers.py -q
python -m ruff check .
python -m mypy app
python -m pytest
```

### Patch Sprint 21.5 — Filtro espacial para MBTiles local

O Patch 21.5 garante que as AOIs individualizadas do 21.4 também reduzam o espaço de busca quando a referência final é um **MBTiles local**. Antes deste patch, a rotina de leitura do MBTiles carregava tiles do zoom por `LIMIT`, sem restringir a consulta SQLite à faixa espacial da AOI operacional. Assim, uma AOI pequena por imagem nem sempre reduzia o universo de patches processados.

Agora `build_mbtiles_patch_inputs` aceita `bounds` opcional. Quando informado, o backend:

1. converte a AOI operacional para EPSG:4326;
2. converte o bbox para faixa inclusiva de tiles XYZ no zoom usado;
3. lê o metadado `scheme` do MBTiles, respeitando `tms` ou `xyz`;
4. converte `y` para `tile_row` armazenado quando o esquema é TMS;
5. consulta apenas tiles dentro da faixa `x/y`;
6. expande a faixa pelo maior raio de mosaico para permitir contextos 3x3/5x5 nas bordas;
7. filtra os patches finais por interseção com a AOI operacional.

O pipeline de georreferenciamento (`candidate_pipeline`) passa `reference.bounds` para a leitura do MBTiles. Como o 21.4 já troca `reference.bounds` por imagem quando `config.auto_aoi.enabled=true`, o MBTiles final passa a ser consultado por AOI individual.

Funções adicionadas em `app/core/search/mbtiles_index.py`:

```text
TileRange
bbox_to_tile_range(bounds, zoom)
mbtiles_query_tiles_in_range(connection, zoom, max_tiles, tile_range, scheme)
filter_patch_inputs_by_bounds(patches, bounds)
```

Guardrails do 21.5:

- sem `bounds`, o comportamento antigo de leitura por zoom e `LIMIT` permanece;
- sem metadado `scheme`, o leitor assume `tms`, preservando o comportamento anterior e o padrão MBTiles usado pelo writer do projeto;
- com `scheme=xyz`, o leitor não inverte o `tile_row`;
- se o filtro espacial não retornar tiles ou não gerar patches válidos, a rotina faz fallback controlado para leitura sem filtro e emite `RuntimeWarning`;
- se o caller desabilitar `fallback_to_full_scan_on_empty`, o retorno vazio vira erro controlado;
- a AOI menor não altera critérios de qualidade nem relaxa o verificador forte.

Arquivos alterados no 21.5:

```text
app/core/search/mbtiles_index.py
app/core/georeferencing/candidate_pipeline.py
tests/unit/test_sprint21_5_mbtiles_spatial_filter.py
README.md
docs/SPRINT_21.md
```

Validação específica:

```powershell
python -m pytest tests/unit/test_sprint21_5_mbtiles_spatial_filter.py -q
python -m pytest tests/unit/test_sprint21_1_auto_aoi.py tests/unit/test_sprint21_2_auto_aoi_policy_modes.py tests/unit/test_sprint21_4_auto_aoi_worker_helpers.py tests/unit/test_sprint21_5_mbtiles_spatial_filter.py -q
python -m ruff check .
python -m mypy app
python -m pytest
```

### Patch Sprint 21.6 — Exportação final e auditoria de AOI automatizada

O Patch 21.6 consolida as decisões de AOI automatizada e as tentativas de fallback do worker em artefatos finais auditáveis. O objetivo é permitir que o usuário abra o resultado no QGIS ou revise o JSON final para entender, imagem por imagem, qual AOI foi escolhida, quais bounds foram testados e qual tentativa passou ou falhou no verificador geométrico.

Artefatos finais adicionados quando `config.auto_aoi.enabled=true`:

```text
auto_aoi_report.json
auto_image_aois.geojson
auto_image_aois.gpkg
auto_image_aoi_attempts.gpkg
```

`auto_aoi_report.json` contém somente metadados leves: política usada, resumo agregado, decisões por imagem, bounds e tentativas. Ele não serializa imagens, descritores, arrays NumPy, pontos brutos de matching ou rasters intermediários.

Resumo agregado do relatório:

```json
{
  "enabled": true,
  "mode": "balanced",
  "summary": {
    "image_count": 20,
    "selected_count": 16,
    "fallback_original_count": 4,
    "succeeded_with_auto_aoi": 13,
    "succeeded_after_expansion": 2,
    "succeeded_with_original_aoi": 1,
    "failed_count": 4,
    "decision_count": 20,
    "attempt_count": 31
  }
}
```

`auto_image_aois.geojson` e `auto_image_aois.gpkg` representam a AOI escolhida inicialmente para cada imagem. A camada `auto_image_aois` inclui campos como:

```text
image_id
image_idx
filename
asset_uri
strategy
confidence
selected
rank
score
visual
geom
gap
cluster_id
outlier
buffer_pct
min_buf_m
fallback
status
reason
```

`auto_image_aoi_attempts.gpkg` registra uma feição por tentativa de AOI/fallback. A camada `auto_image_aoi_attempts` inclui:

```text
image_idx
filename
attempt_no
attempt
source
bounds_crs
status
quality
inliers
ratio
rmse_px
p95_px
reason
buffer_pct
```

O `job_report.json` também passa a incluir os nomes dos artefatos em `result.sprint21.auto_aoi.artifact_names` quando eles são gerados.

Arquivos alterados/adicionados no 21.6:

```text
app/core/auto_aoi/exports.py
app/core/auto_aoi/__init__.py
app/workers/tasks.py
tests/unit/test_sprint21_6_auto_aoi_final_exports.py
README.md
docs/SPRINT_21.md
```

Validação específica:

```powershell
python -m pytest tests/unit/test_sprint21_6_auto_aoi_final_exports.py -q
python -m pytest tests/unit/test_sprint21_1_auto_aoi.py tests/unit/test_sprint21_2_auto_aoi_policy_modes.py tests/unit/test_sprint21_4_auto_aoi_worker_helpers.py tests/unit/test_sprint21_5_mbtiles_spatial_filter.py tests/unit/test_sprint21_6_auto_aoi_final_exports.py -q
python -m ruff check .
python -m mypy app
python -m pytest
```

### Patch Sprint 21.7 — Documentação, smoke test e fechamento da AOI automatizada

O Patch 21.7 fecha o bloco **Sprint 21.x — AOI automatizada por imagem**. Ele consolida a documentação do recurso, adiciona o smoke test `scripts/smoke_sprint21_auto_aoi.py` e completa a metadata top-k necessária para que os fallbacks `top3_union_15` e `top5_union_20` tenham geometria disponível quando a prévia contiver candidatos suficientes.

Arquivos alterados/adicionados no 21.7:

```text
app/core/auto_aoi/service.py
tests/unit/test_sprint21_1_auto_aoi.py
scripts/smoke_sprint21_auto_aoi.py
README.md
docs/SPRINT_21.md
```

Validação específica:

```powershell
python scripts/smoke_sprint21_auto_aoi.py
python -m pytest tests/unit/test_sprint21_1_auto_aoi.py tests/unit/test_sprint21_2_auto_aoi_policy_modes.py tests/unit/test_sprint21_4_auto_aoi_worker_helpers.py tests/unit/test_sprint21_5_mbtiles_spatial_filter.py tests/unit/test_sprint21_6_auto_aoi_final_exports.py -q
python -m ruff check .
python -m mypy app
python -m pytest
```

## AOI automatizada por imagem

A **AOI automatizada por imagem** é uma etapa operacional do Sprint 21.x para reduzir a área de busca de cada imagem do lote depois da busca provável e do consenso espacial. Ela não substitui o georreferenciamento real. O objetivo é transformar os candidatos visuais em uma AOI individual mais eficiente para RootSIFT/RANSAC/StrongGeometricVerifier e, futuramente, para os matchers de IA do Sprint 22.

Fluxo resumido:

```text
índice visual
↓
busca provável por imagem
↓
consenso espacial
↓
prévia de AOIs automatizadas
↓
aplicação das AOIs ao job
↓
worker processa cada imagem com sua AOI operacional
↓
fallback progressivo quando necessário
↓
artefatos finais de auditoria
```

### Quando usar

Use quando:

- o lote tem várias imagens cobrindo regiões diferentes dentro de uma AOI ampla;
- a AOI desenhada pelo usuário precisa ser grande para não excluir nenhuma imagem;
- a busca provável gerou candidatos coerentes e/ou clusters de consenso;
- o objetivo é reduzir o número de tiles/patches avaliados por imagem;
- o georreferenciamento clássico ou os futuros matchers neurais precisam de uma janela de busca menor e mais relevante.

O caso típico é um lote com 10, 20 ou 200 imagens em que uma AOI única seria ampla demais, mas cada imagem tem um candidato provável relativamente localizado.

### Quando não usar ou usar com cautela

Use com cautela quando:

- os candidatos visuais têm scores baixos;
- `rank1` e `rank2` são muito próximos e não há consenso;
- a região é urbana muito repetitiva ou mudou drasticamente;
- a referência e a imagem antiga têm aparência muito diferente;
- a AOI original já é pequena e precisa.

Nesses casos, o sistema pode cair para `topk_union` ou `original_aoi_fallback`. O verificador geométrico forte continua obrigatório.

### Candidato visual não é validação geométrica

O candidato visual da busca provável é apenas uma hipótese operacional. Ele vem de score visual, score espacial e consenso. Ele não prova que a imagem foi georreferenciada corretamente.

A validação real continua sendo feita depois, no georreferenciamento final, por matching, homografia/RANSAC e `StrongGeometricVerifier`. Portanto:

```text
AOI automatizada escolhe onde procurar.
StrongGeometricVerifier decide se o resultado é aceitável.
```

A AOI automatizada nunca deve relaxar thresholds de inliers, RMSE, p95, distribuição espacial, hull ou condicionamento.

### Modos de política

A prévia aceita três modos:

- `conservative`: exige scores e gap mais altos, favorece precisão e reduz risco de rank1 errado;
- `balanced`: modo padrão da UI, combina rank1 forte, consenso e top-k com thresholds intermediários;
- `aggressive`: aceita scores/gaps menores, útil para datasets difíceis, mas depende mais dos fallbacks.

Valores iniciais de referência:

```text
conservative: visual >= 0.85, total >= 0.82, gap >= 0.05
balanced:     visual >= 0.80, total >= 0.78, gap >= 0.03
aggressive:   visual >= 0.72, total >= 0.70, gap >= 0.01
```

Além disso, a política controla `buffer_percent`, `min_buffer_m`, `top_k_union`, `max_auto_aoi_area_ratio`, `clamp_to_original_aoi`, `prefer_consensus_candidate` e `fallback_to_original_aoi`.

### Estratégias e fallbacks

As estratégias principais são:

```text
rank1_strong              usa rank1 + buffer quando score/gap/outlier passam
consensus_candidate       usa o melhor candidato da imagem dentro de consenso
topk_union                usa união top-k quando rank1 é ambíguo
original_aoi_fallback     mantém AOI original quando não há AOI confiável
rejected_low_score        rejeição por scores baixos
rejected_empty_geometry   rejeição por geometria vazia ou sem interseção
rejected_large_union      rejeição por união grande demais
```

No worker, quando `config.auto_aoi.enabled=true`, cada imagem recebe uma AOI operacional. Se a tentativa inicial falhar, o worker usa fallback progressivo, mantendo a AOI original como último recurso. Os níveis top-k só são executados quando a prévia fornece bounds top-k válidos no `metadata`; caso contrário, são registrados como `skipped`, sem quebrar o job.

### Como usar na UI

Depois da etapa de busca provável em lote e consenso espacial, a UI habilita:

```text
Usar AOIs automatizadas por imagem
```

O painel permite escolher modo, buffer, buffer mínimo, clamp pela AOI original, preferência por consenso e fallback para AOI original. Após gerar a prévia, a UI exibe:

- resumo agregado;
- tabela por imagem;
- camada `AOIs automatizadas` no mapa;
- tooltip com estratégia, scores, gap, cluster, buffer, status e motivo;
- links para artefatos de prévia;
- botão para aplicar as AOIs ao próximo job.

Quando aplicado, o payload do job recebe:

```json
{
  "config": {
    "auto_aoi": {
      "enabled": true,
      "mode": "balanced",
      "policy": {},
      "decisions": [],
      "fallback": {}
    }
  }
}
```

### Como interpretar `auto_image_aois.gpkg`

`auto_image_aois.gpkg` contém a camada `auto_image_aois`. Cada feição representa a AOI escolhida inicialmente para uma imagem.

Campos principais:

```text
image_id, image_idx, filename, asset_uri, strategy, confidence,
selected, rank, score, visual, geom, gap, cluster_id, outlier,
buffer_pct, min_buf_m, fallback, status, reason
```

Interpretação:

- `strategy` mostra como a AOI foi escolhida;
- `confidence` indica alta, média, baixa ou fallback;
- `rank`, `score`, `visual`, `geom` e `gap` explicam a força da hipótese visual;
- `cluster_id` indica suporte de consenso quando disponível;
- `fallback` informa se algum fallback foi suficiente;
- `reason` registra o motivo operacional.

### Como interpretar `auto_image_aoi_attempts.gpkg`

`auto_image_aoi_attempts.gpkg` contém a camada `auto_image_aoi_attempts`. Cada feição representa uma tentativa real ou fallback de AOI para uma imagem.

Campos principais:

```text
image_idx, filename, attempt_no, attempt, source, bounds_crs,
status, quality, inliers, ratio, rmse_px, p95_px, reason, buffer_pct
```

Essa camada permite auditar se a imagem passou na primeira AOI, precisou expandir, caiu para top-k ou voltou para a AOI original.

### Como interpretar `auto_aoi_report.json`

`auto_aoi_report.json` é o relatório final leve da AOI automatizada. Ele contém:

- `enabled`, `mode` e `policy`;
- `summary` agregado;
- `decisions` por imagem;
- `attempts` por fallback/tentativa;
- bounds, scores, status, motivos e warnings.

O relatório não inclui imagens, descritores, arrays NumPy, rasters ou pontos brutos de matching. Isso mantém o JSON pequeno e seguro para auditoria.

Resumo típico:

```json
{
  "enabled": true,
  "mode": "balanced",
  "summary": {
    "image_count": 20,
    "selected_count": 16,
    "fallback_original_count": 4,
    "succeeded_with_auto_aoi": 13,
    "succeeded_after_expansion": 2,
    "succeeded_with_original_aoi": 1,
    "failed_count": 4,
    "decision_count": 20,
    "attempt_count": 31
  }
}
```

### Filtro espacial MBTiles

Quando a referência final é MBTiles local, a AOI operacional por imagem também reduz a leitura de tiles. O Sprint 21.5 converte a AOI para faixa `z/x/y`, respeita `scheme=tms|xyz`, expande a faixa para mosaicos 3x3/5x5 e filtra os patches finais por interseção com a AOI.

Sem AOI, o comportamento antigo permanece.

### Smoke test do fluxo

O smoke dedicado é:

```powershell
python scripts/smoke_sprint21_auto_aoi.py
```

Ele valida os contratos principais do fluxo: serviço, metadata top-k, prévia, payload, artefatos finais, GPKGs, JSON leve, UI, endpoint, worker e filtro MBTiles.


## Sprint 22 — IA para matching: orquestração e contrato diagnóstico

O Sprint 22 cria a infraestrutura interna para matchers de IA sem exigir modelos reais pesados. A IA passa a ser tratada como **geradora de correspondências candidatas**, e não como georreferenciador. O aceite final continua sendo responsabilidade do `StrongGeometricVerifier`.

### Objetivo do sprint

- definir contratos internos de entrada e saída para matchers IA;
- registrar matchers disponíveis sem carregar dependências pesadas;
- executar um runner/orquestrador IA controlado por política;
- parsear configurações `ai_*` com defaults seguros;
- criar um matcher fake determinístico para testes e diagnósticos;
- gerar artefatos diagnósticos IA separados dos artefatos clássicos;
- permitir retry diagnóstico sobre candidatos clássicos rejeitados;
- manter o comportamento anterior quando `ai_enabled=false`.

### Pacote criado

```text
app/core/ai_matching/
  __init__.py
  config.py
  contracts.py
  registry.py
  runner.py
  fake.py
  diagnostics.py
```

O pacote não importa PyTorch, CUDA, LightGlue, EfficientLoFTR, MatchAnything ou bibliotecas equivalentes no caminho padrão do backend.

### Configuração IA

Configuração mínima para diagnóstico com o matcher fake:

```json
{
  "mode": "diagnostic",
  "ai_enabled": true,
  "ai_policy": "diagnostic_only",
  "ai_matchers": ["fake_ai"],
  "ai_min_classical_score_visual": 0.0,
  "ai_save_diagnostics": true
}
```

Configuração segura padrão:

```json
{
  "ai_enabled": false,
  "ai_policy": "off"
}
```

Campos aceitos:

| Campo | Papel |
|---|---|
| `ai_enabled` | liga/desliga a infraestrutura IA; padrão `false`. |
| `ai_policy` | política de execução: `off`, `diagnostic_only`, `failed_candidates_only`, `cascade` ou `force_ai`. |
| `ai_matchers` | lista de matchers solicitados. `fake_ai` é apenas contrato/CI; matchers operacionais ficam em LightGlue, EfficientLoFTR e MatchAnything quando instalados. |
| `ai_top_failed_attempts` | limite de tentativas clássicas rejeitadas que podem disparar IA. |
| `ai_max_candidates` | maior rank de candidato em que IA pode rodar. |
| `ai_max_pairs_per_image` | limite de pares imagem/patch por imagem. |
| `ai_max_seconds_per_pair` | orçamento por par, já registrado no contrato. |
| `ai_max_image_side` | limite conceitual de dimensão para adaptadores futuros. |
| `ai_max_matches` | limite de correspondências retornadas. |
| `ai_device` | `auto`, `cpu` ou `cuda`; no Sprint 22 o fake não usa GPU. |
| `ai_fallback_device` | device usado quando `ai_device=auto`; padrão `cpu`. |
| `ai_min_classical_score_visual` | score visual mínimo para permitir retry IA. |
| `ai_run_after_reasons` | motivos clássicos que autorizam retry IA. |
| `ai_skip_after_reasons` | motivos que bloqueiam IA. |
| `ai_save_diagnostics` | controla escrita de artefatos IA. |
| `ai_acceptance_requires_strong_verifier` | sempre forçado para `true`. |
| `ai_fake_mode` | modo do fake para smoke: `success`, `failure`, `timeout` ou `unavailable`. |

Valores inválidos são normalizados para defaults seguros e registrados em `warnings`; não devem derrubar o job.

### Políticas

| Política | Comportamento no Sprint 22 |
|---|---|
| `off` | IA desligada. |
| `diagnostic_only` | Roda IA, salva tentativa e artefatos, mas nunca produz COG final por IA. |
| `failed_candidates_only` | Pode enviar matches IA ao verificador forte; o fake continua bloqueado como não-produtivo. |
| `cascade` | Reservada para sprints futuros; aceita pelo parser, mas sem matchers reais pesados neste sprint. |
| `force_ai` | Reservada para testes controlados; não recomendada para produção. |

O modo `fast` desliga IA mesmo que `ai_enabled=true`, registrando warning `ai_disabled_in_fast_mode`.

### Matcher fake determinístico

`fake_ai` existe apenas para smoke tests, CI e diagnóstico de contrato. Ele não aparece mais na UI operacional. Ele:

- gera matches previsíveis sobre uma grade sintética;
- simula sucesso, falha, timeout e indisponibilidade;
- não depende de PyTorch;
- sempre marca `production_safe=false`;
- nunca deve ser confundido com matcher real de produção.

Mesmo quando os matches fake passam geometricamente, o pipeline marca a tentativa como `needs_review` ou diagnóstico, impedindo aceite produtivo pelo matcher fake.

### Quando a IA roda

A IA só é avaliada após uma tentativa clássica rejeitada quando todos os critérios abaixo são verdadeiros:

```text
attempt.status == rejected
reason compatível com ai_run_after_reasons
reason não compatível com ai_skip_after_reasons
rank <= ai_max_candidates
score_visual >= ai_min_classical_score_visual
ai_enabled == true
ai_policy != off
modo != fast
limites top-K / pares por imagem ainda não esgotados
```

### Saídas no `job_report.json`

Quando a IA foi solicitada ou gerou tentativas, o relatório inclui:

```json
{
  "sprint22_ai": {
    "enabled": true,
    "policy": "diagnostic_only",
    "matchers_requested": ["fake_ai"],
    "matchers_available": ["fake_ai"],
    "attempt_count": 1,
    "accepted_count": 0,
    "unavailable_count": 0,
    "diagnostic_only_count": 1,
    "warnings": [],
    "acceptance_requires_strong_verifier": true
  }
}
```

Cada tentativa IA também aparece em `attempts` com campos como:

```json
{
  "matcher_family": "ai",
  "matcher_name": "fake_ai",
  "model_name": "fake_ai_matcher",
  "ai_status": "succeeded",
  "ai_production_safe": false,
  "verifier_status": "succeeded",
  "reason": "ai_diagnostic_only"
}
```

### Artefatos diagnósticos IA

Com `ai_save_diagnostics=true`, são gerados arquivos separados em `attempt_diagnostics/`:

```text
attempt_XXX_ai_fake_matches.json
attempt_XXX_ai_fake_matches.geojson
attempt_XXX_ai_fake_visual.jpg
attempt_XXX_ai_fake_metadata.json
```

Como interpretar:

- `*_matches.json`: lista de correspondências em pixel da imagem, pixel da referência e coordenadas do patch;
- `*_matches.geojson`: pontos das correspondências no CRS do patch de referência;
- `*_visual.jpg`: painel visual com linhas entre imagem fonte e patch de referência;
- `*_metadata.json`: contrato executado, shape das imagens, status do matcher, device, modelo, warnings e guardrails.

Os nomes sempre incluem `ai_*` para não serem confundidos com RootSIFT/FLANN.

### Matchers reais futuros

LightGlue, EfficientLoFTR e MatchAnything ainda **não** são executados neste sprint. Eles entram em sprints posteriores como adaptadores opcionais, com imports lazy, pesos locais explícitos e sem download automático durante jobs.

### Dependências opcionais

O backend principal não recebe dependência pesada obrigatória. Dependências IA devem permanecer em extras ou arquivos separados, por exemplo:

```text
requirements-ai-lightglue.txt
requirements-ai-efficientloftr.txt
requirements-ai-matchanything.txt
```

ou extras de instalação:

```powershell
pip install -e .[ai]
```

O Sprint 22 funciona sem instalar esse extra.

### Guardrails do Sprint 22

- IA desligada por padrão.
- Nenhum import de PyTorch no caminho padrão.
- Nenhum peso é baixado implicitamente.
- `diagnostic_only` nunca gera COG final por IA.
- `mode=fast` não executa IA.
- `fake_ai` é sempre marcado como não produtivo.
- Matchers ausentes retornam `ai_unavailable`, sem quebrar o job.
- Aceite produtivo por IA exige `StrongGeometricVerifier` e matcher marcado como seguro para produção.
- Quando `ai_enabled=false`, o pipeline clássico mantém o comportamento anterior.

### Smoke test

```powershell
python scripts/smoke_sprint22_ai_contract.py
```

O smoke valida:

- parser `ai_*` tolerante a valores inválidos;
- bloqueio de IA no modo `fast`;
- execução determinística do `fake_ai`;
- retorno `ai_unavailable` para matcher não registrado;
- tentativa IA em `diagnostic_only` sem COG final;
- geração de JSON, GeoJSON, JPG e metadata diagnósticos.

### Checklist recomendado

```powershell
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts
node --check app/web/static/app.js
python scripts/smoke_sprint20_ui_reference_guard.py
python scripts/smoke_sprint20_attempt_diagnostics.py
python scripts/smoke_sprint21_modes.py
python scripts/smoke_sprint22_ai_contract.py
```


## Sprint 23 — LightGlue Real Adapter

O Sprint 23 adiciona o primeiro matcher IA real ao contrato criado no Sprint 22: `lightglue`. Ele continua sendo tratado apenas como **gerador de correspondências candidatas**. O aceite final permanece obrigatório pelo `StrongGeometricVerifier`; LightGlue não substitui RootSIFT, não roda no modo `fast` e não vira default de produção.

### Objetivo do sprint

- registrar `lightglue` no `AIMatcherRegistry` sem importar PyTorch no caminho padrão;
- adicionar `app/core/ai_matching/lightglue_adapter.py` com imports lazy;
- detectar disponibilidade via `app/core/ai_matching/install_check.py`;
- converter matches LightGlue para `MatchCandidate`;
- preservar os limites `ai_max_image_side`, `ai_max_matches`, `ai_max_seconds_per_pair`, `lightglue_max_keypoints` e `lightglue_filter_threshold`;
- gerar artefatos diagnósticos com prefixo `ai_lightglue`;
- manter smoke tests que passam sem LightGlue instalado.

### Arquivos principais

```text
app/core/ai_matching/lightglue_adapter.py
app/core/ai_matching/install_check.py
scripts/check_ai_matchers.py
scripts/smoke_sprint23_lightglue_adapter.py
docs/SPRINT_23.md
```

### Configuração LightGlue

Exemplo diagnóstico recomendado:

```json
{
  "mode": "diagnostic",
  "ai_enabled": true,
  "ai_policy": "diagnostic_only",
  "ai_matchers": ["lightglue"],
  "lightglue_extractor": "superpoint",
  "lightglue_max_keypoints": 2048,
  "lightglue_filter_threshold": 0.1,
  "ai_device": "auto",
  "ai_max_image_side": 1600,
  "ai_max_matches": 5000,
  "ai_max_seconds_per_pair": 30,
  "ai_max_pairs_per_image": 3,
  "ai_acceptance_requires_strong_verifier": true
}
```

Campos novos:

| Campo | Papel |
|---|---|
| `lightglue_extractor` | extractor usado pelo LightGlue: `superpoint`, `disk` ou `aliked`. Valor inválido cai para `superpoint` com warning. |
| `lightglue_max_keypoints` | limite de keypoints por imagem antes do matching; padrão `2048`. |
| `lightglue_filter_threshold` | threshold interno do matcher LightGlue; padrão `0.1`. |
| `lightglue_weights_path` | caminho opcional para pesos locais. Se informado e inexistente, o matcher retorna `ai_unavailable`. |

### Verificação de instalação

O comando abaixo não executa inferência e não carrega modelo pesado; ele só reporta dependências e disponibilidade:

```powershell
python scripts/check_ai_matchers.py
```

Saída esperada em ambiente sem LightGlue/PyTorch:

```json
{
  "matchers_available": ["fake_ai"],
  "matchers": [
    {"name": "fake_ai", "available": true},
    {"name": "lightglue", "available": false}
  ]
}
```

### Artefatos diagnósticos LightGlue

Quando `ai_save_diagnostics=true`, uma tentativa LightGlue gera nomes como:

```text
attempt_diagnostics/
  attempt_XXX_ai_lightglue_matches.json
  attempt_XXX_ai_lightglue_matches.geojson
  attempt_XXX_ai_lightglue_visual.jpg
  attempt_XXX_ai_lightglue_metadata.json
```

O `metadata.json` inclui, quando disponível:

```json
{
  "matcher": "lightglue",
  "extractor": "superpoint",
  "device": "cuda",
  "model_path": null,
  "model_version": null,
  "inference_seconds": 4.82,
  "max_keypoints": 2048,
  "input_resize": {
    "source_scale": 0.64,
    "reference_scale": 0.72
  }
}
```

### Saídas no relatório

As tentativas LightGlue aparecem em `attempts` com:

```json
{
  "matcher_family": "ai",
  "matcher_name": "lightglue",
  "model_name": "lightglue_superpoint",
  "ai_status": "succeeded|failed|timeout|ai_unavailable",
  "verifier_status": "...",
  "reason": "ai_diagnostic_only|ai_unavailable|..."
}
```

Quando LightGlue é solicitado, o `job_report.json` também inclui `sprint23_lightglue` com disponibilidade, extractor, limites e contagem de tentativas.

### Guardrails do Sprint 23

- PyTorch e LightGlue só são importados dentro do adapter, no momento da inferência.
- Sem dependências, o status é `ai_unavailable`; o job não quebra.
- `ai_enabled=false` mantém o comportamento clássico.
- `mode=fast` continua desabilitando IA.
- LightGlue só roda em candidatos já delimitados por busca/AOI/patch.
- `diagnostic_only` não produz COG final por IA.
- `failed_candidates_only` só aceita se o `StrongGeometricVerifier` aprovar.
- O sistema não adiciona PyTorch, CUDA ou LightGlue ao `requirements` principal.
- Pesos de modelo não são baixados explicitamente pelo backend durante um job.

### Smoke tests

Sem LightGlue instalado:

```powershell
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts
python scripts/check_ai_matchers.py
python scripts/smoke_sprint23_lightglue_adapter.py --expect-unavailable
```

Com LightGlue instalado e configurado:

```powershell
python scripts/check_ai_matchers.py
python scripts/smoke_sprint23_lightglue_adapter.py --run-real-lightglue
```


## Sprint 24 — EfficientLoFTR Adapter and Semi-Dense Matching

O Sprint 24 adiciona `efficientloftr` como matcher IA semi-denso opcional. Ele é indicado para diagnóstico e retry controlado quando RootSIFT/FLANN e LightGlue não produzem correspondências suficientes ou estáveis. Assim como os demais matchers IA, EfficientLoFTR **não georreferencia sozinho**: ele só gera `MatchCandidate`; o aceite final continua obrigatório pelo `StrongGeometricVerifier`.

### Objetivo do sprint

- registrar `efficientloftr` no `AIMatcherRegistry`;
- adicionar `app/core/ai_matching/efficientloftr_adapter.py` com imports lazy;
- exigir `efficientloftr_weights_path` local, sem download automático de pesos;
- normalizar entrada em grayscale/tensor apenas dentro do adapter;
- filtrar matches por confiança, limite total e NMS espacial;
- gerar `density_grid.json` para auditar concentração espacial;
- manter smoke test que passa sem dependências/pesos reais.

### Arquivos principais

```text
app/core/ai_matching/efficientloftr_adapter.py
app/core/ai_matching/install_check.py
app/core/ai_matching/diagnostics.py
scripts/check_ai_matchers.py
scripts/smoke_sprint24_efficientloftr_adapter.py
docs/SPRINT_24.md
```

### Configuração EfficientLoFTR

```json
{
  "mode": "diagnostic",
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

Campos novos:

| Campo | Papel |
|---|---|
| `efficientloftr_weights_path` | caminho local obrigatório para pesos. Se ausente/inexistente, retorna `ai_unavailable`. |
| `efficientloftr_max_image_side` | limite próprio de redimensionamento antes da inferência; padrão `1280`. |
| `efficientloftr_max_matches` | limite de matches filtrados enviados ao verificador; padrão `3000`. |
| `efficientloftr_confidence_threshold` | confiança mínima para manter correspondência; padrão `0.2`. |
| `efficientloftr_spatial_nms_px` | NMS espacial em pixels na imagem fonte; padrão `12`. |

### Verificação de instalação

```powershell
python scripts/check_ai_matchers.py
```

O comando reporta `fake_ai`, `lightglue` e `efficientloftr`, incluindo dependências ausentes, device, caminho de pesos e disponibilidade. Ele não executa inferência nem carrega pesos.

### Artefatos diagnósticos EfficientLoFTR

Quando `ai_save_diagnostics=true`, uma tentativa EfficientLoFTR gera nomes como:

```text
attempt_diagnostics/
  attempt_XXX_ai_efficientloftr_matches.json
  attempt_XXX_ai_efficientloftr_matches.geojson
  attempt_XXX_ai_efficientloftr_visual.jpg
  attempt_XXX_ai_efficientloftr_density_grid.json
  attempt_XXX_ai_efficientloftr_metadata.json
```

O `density_grid.json` informa distribuição espacial dos matches filtrados em grid 8x8, com `total`, `max_cell_count`, `max_cell_ratio` e `occupied_cells`. Se os matches ficarem concentrados demais, a tentativa recebe warning `spatially_clustered_matches`.

### Saídas no relatório

Quando EfficientLoFTR é solicitado, o `job_report.json` inclui `sprint24_efficientloftr` com:

```json
{
  "requested": true,
  "registered": true,
  "available": false,
  "weights_path": "models/efficientloftr/outdoor.ckpt",
  "max_image_side": 1280,
  "max_matches": 3000,
  "confidence_threshold": 0.2,
  "spatial_nms_px": 12,
  "attempt_count": 1,
  "unavailable_count": 1
}
```

### Guardrails do Sprint 24

- EfficientLoFTR não roda por padrão.
- Sem pesos locais explícitos, retorna `ai_unavailable`.
- Não há download automático de pesos.
- Imports pesados ocorrem somente dentro do adapter.
- `mode=fast` continua desabilitando IA.
- O matcher só recebe pares já delimitados: imagem fonte + patch/mosaico candidato.
- Matches semi-densos são filtrados antes de qualquer verificação geométrica.
- Aceite produtivo exige `StrongGeometricVerifier`.
- O backend principal não recebe PyTorch/CUDA/EfficientLoFTR como dependência obrigatória.

### Smoke tests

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

---

## Sprint 25 — MatchAnything experimental em modo diagnóstico

O Sprint 25 adiciona o MatchAnything como matcher IA experimental para avaliar correspondências em imagens antigas, urbanas, multimodais ou muito modificadas. O modelo é tratado apenas como produtor de correspondências candidatas; o aceite geométrico continua sendo responsabilidade do `StrongGeometricVerifier`.

### Configuração mínima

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
  "ai_max_image_side": 1280,
  "ai_save_diagnostics": true
}
```

### Guardrails

- MatchAnything não roda por padrão.
- `matchanything_weights_path` é obrigatório.
- Não há download automático de pesos.
- PyTorch/Transformers/MatchAnything são importados apenas dentro do adapter.
- `matchanything_allow_auto_accept=false` por padrão.
- Mesmo com auto-accept explicitamente liberado, o `StrongGeometricVerifier` continua obrigatório.
- O modo `diagnostic_only` nunca gera COG final por MatchAnything.



### Patch 25.1 — MatchAnything via Hugging Face/Transformers

O Patch 25.1 adiciona suporte ao modelo Hugging Face `zju-community/matchanything_eloftr`
por meio de `AutoImageProcessor` e `AutoModelForKeypointMatching`. Essa rota usa o
diretório local do modelo, sem download durante o job. A estrutura esperada é:

```text
models/matchanything_eloftr/
  config.json
  model.safetensors
  preprocessor_config.json
```

O `matchanything_weights_path` pode apontar para o arquivo `model.safetensors` ou para o
diretório do modelo. O caminho recomendado no projeto é:

```json
{
  "matchanything_weights_path": "models/matchanything_eloftr/model.safetensors"
}
```

Para verificar a instalação local sem carregar modelo pesado no job:

```powershell
python scripts/check_ai_matchers.py --config ai_check_matchanything.json
```

O matcher será considerado disponível quando existirem os arquivos locais acima e os módulos
`torch`, `transformers` e `safetensors` estiverem instalados. Mesmo disponível,
MatchAnything continua experimental, roda em `diagnostic_only` por padrão e não aceita
automaticamente sem configuração explícita; o `StrongGeometricVerifier` segue obrigatório.

### Artefatos

Tentativas MatchAnything gravam:

```text
attempt_diagnostics/
  attempt_XXX_ai_matchanything_matches.json
  attempt_XXX_ai_matchanything_matches.geojson
  attempt_XXX_ai_matchanything_visual.jpg
  attempt_XXX_ai_matchanything_metadata.json
```

O Sprint 25 também grava relatório comparativo:

```text
ai_comparison_report.json
ai_comparison_report.html
attempt_diagnostics/ai_comparison_report.json
attempt_diagnostics/ai_comparison_report.html
```

Esse relatório compara RootSIFT, LightGlue, EfficientLoFTR e MatchAnything quando essas tentativas existem no mesmo retry, com `raw_matches`, `inliers`, `inlier_ratio`, `rmse`, `p95`, status do verificador e observação.

### Campos no `job_report.json`

Quando MatchAnything é solicitado ou executado, o relatório inclui:

```json
{
  "sprint25_matchanything": {
    "requested": true,
    "registered": true,
    "available": false,
    "weights_path": "models/matchanything_eloftr/model.safetensors",
    "experimental": true,
    "auto_accept_allowed": false,
    "attempt_count": 1,
    "needs_review_count": 0,
    "unavailable_count": 1,
    "comparison_report_generated": true
  }
}
```

Cada tentativa MatchAnything também aparece em `attempts` com:

```json
{
  "matcher_family": "ai",
  "matcher_name": "matchanything",
  "ai_experimental": true,
  "ai_auto_accept_allowed": false,
  "ai_recommended_action": "manual_review"
}
```

### Verificação

Sem modelo real instalado:

```powershell
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts
python scripts/check_ai_matchers.py
python scripts/smoke_sprint25_matchanything_adapter.py --expect-unavailable
```

Com modelo instalado localmente:

```powershell
python scripts/smoke_sprint25_matchanything_adapter.py --run-real-matchanything --weights-path models/matchanything_eloftr/model.safetensors
```
