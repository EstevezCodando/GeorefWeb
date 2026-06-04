# Patch Sprint 18.1 — UI/UX de referência local, AOI e escala final

Este patch melhora a clareza operacional do frontend antes da próxima etapa de integração pesada de IA.

## Correções implementadas

- Renomeia `Referência de teste local` para `Demo/fixture interno (não usar em produção)`.
- Explicita que essa fonte não representa um arquivo local do usuário.
- Adiciona seleção de `MBTiles local existente` na seção de busca provável, carregada de `GEORREF_MBTILES_DIR` via API.
- Adiciona botão `Atualizar MBTiles`.
- Adiciona tooltips por hover para modos de processamento final e parâmetros da busca provável.
- Troca rótulos da busca provável para nomes mais operacionais:
  - baixar/retomar referência local;
  - criar índice visual;
  - buscar candidatos da primeira imagem;
  - buscar consenso multi-imagem.
- Ao criar job final, fixa a visualização na AOI em escala aproximada 1:60.000 e bloqueia interação com o mapa durante a criação.
- Registra no payload que a AOI vem do polígono desenhado, não do canvas visível.

## Limites mantidos

- O navegador não seleciona caminhos arbitrários do disco local; o backend lista apenas arquivos `.mbtiles` dentro de `GEORREF_MBTILES_DIR`.
- A busca provável continua sendo pré-processamento: ela exporta candidatos/clusters, mas não gera COG.
- O georreferenciamento final só gera COG quando matching e verificação geométrica aprovam.

## Testes sugeridos

```powershell
python -m ruff check .
python -m mypy app
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=70
```
