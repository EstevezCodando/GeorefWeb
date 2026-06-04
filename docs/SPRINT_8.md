# Sprint 8 — Mosaico não georreferenciado v2

## Objetivo

Corrigir a abordagem de mosaico não georreferenciado para que ela seja diagnóstica, conservadora e auditável, evitando a fusão gulosa par-a-par que acumula distorção e pode criar mosaicos visualmente plausíveis, mas geometricamente enganosos.

Este sprint **não** transforma mosaico em prova de georreferenciamento. O mosaico produzido é explicitamente marcado como diagnóstico e precisa passar por validação geoespacial posterior antes de qualquer aprovação automática.

## Entregas implementadas

- Grafo de imagens por confiança de matching.
- Decisão de arestas aceitas/rejeitadas com motivo explícito.
- Estimação global de layout por imagem âncora e árvore de maior confiança.
- Warps controlados por métricas de distorção.
- Blend por máscara com feathering.
- Relatório JSON de distorção, grafo e decisões.
- PNG de mosaico diagnóstico quando o layout é aceito.
- Rejeição conservadora quando o canvas excede limite de memória.
- Rejeição de risco de falso positivo urbano repetitivo.
- Smoke test manual específico do sprint.

## Componentes principais

```text
app/core/mosaic/types.py
app/core/mosaic/diagnostic.py
tests/unit/test_sprint8_mosaic.py
scripts/smoke_sprint8_mosaic.py
```

## Modelo implementado

A entrada principal é composta por:

- `MosaicImage`: imagem não georreferenciada em memória;
- `PairMatch`: candidato de conexão entre duas imagens;
- homografia `source_id -> target_id`;
- métricas de confiança: `confidence`, `inliers`, `rmse_px`, `overlap_ratio`, `repetitive_score`.

O pipeline executa:

```text
pares candidatos
  ↓
avaliação de qualidade e distorção
  ↓
grafo de arestas aceitas/rejeitadas
  ↓
escolha de imagem âncora
  ↓
estimação global de layout
  ↓
validação de canvas/memória
  ↓
warp controlado + blend com feathering
  ↓
relatório diagnóstico + PNG opcional
```

## Critérios de rejeição

Uma aresta pode ser rejeitada por:

- baixa confiança;
- poucos inliers;
- RMSE alto;
- baixa sobreposição;
- risco de falso positivo em padrão urbano repetitivo;
- escala implausível;
- shear excessivo;
- alteração de área implausível;
- homografia mal condicionada;
- IDs desconhecidos ou homografia inválida.

O mosaico completo pode ser rejeitado por:

- nenhum par aprovado;
- grafo desconectado;
- canvas inválido;
- canvas acima do limite de memória.

## Modo diagnóstico

Todo relatório exportado contém:

```text
mode = diagnostic_mosaic_not_georeferencing_evidence
```

E um aviso explícito de que o mosaico não deve ser usado como evidência única de georreferenciamento automático.

## Testes implementados

```bash
python -m pytest tests/unit/test_sprint8_mosaic.py
```

Cobre:

- par com homografia conhecida;
- imagens sem sobreposição confiável;
- falso positivo urbano repetitivo;
- canvas/memória excedida;
- rejeição de escala implausível.

## Smoke test

```bash
python scripts/smoke_sprint8_mosaic.py
python scripts/smoke_sprint8_mosaic_rejections.py
```

Saída esperada:

```json
{
  "status": "ok",
  "accepted": true,
  "accepted_edges": 2,
  "rejected_edges": 1,
  "canvas": [390, 120]
}
```

O caminho exato do relatório e do PNG muda porque o smoke usa diretório temporário. O segundo smoke valida rejeições conservadoras para ausência de sobreposição, falso positivo urbano repetitivo e canvas acima do limite configurado.

## Limitações conhecidas

- O sprint recebe `PairMatch` já estimado. A detecção/matching automático completo entre imagens do lote será integrado em sprint posterior.
- O layout usa árvore de maior confiança; refinamento global não linear ainda não foi implementado.
- O blend é suficiente para diagnóstico, mas ainda não possui seamline avançado.
- O mosaico não é exposto na UI do Sprint 7; a execução atual é via core e smoke script.
- O mosaico não substitui COG/GeoJSON/GPKG de georreferenciamento real.
