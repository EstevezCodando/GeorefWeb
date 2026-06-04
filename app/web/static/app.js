const state = {
  uploads: [],
  activeJobId: null,
  aoi: null,
  referenceIndexId: null,
  referenceIndexIsReal: false,
  activeMbtilesName: null,
  finalReferenceMbtilesName: null,
  finalReferenceMbtilesMetadata: null,
  sources: [],
  map: null,
  draw: null,
  modify: null,
  aoiSource: null,
  candidateSource: null,
  candidatePointSource: null,
  consensusClusterSource: null,
  outlierSource: null,
  autoAoiSource: null,
  autoAoiPreview: null,
  autoAoiApplied: false,
  locationLayers: {},
  baseLayer: null,
  referenceLayer: null,
  mbtilesLayer: null,
  miGridLayer: null,
  miGridSource: null,
  processingLocked: false,
  searchControlsLocked: false,
  mbtilesCatalog: [],
  priorGpkgCatalog: [],
  referenceIndexCatalog: [],
  locationSearchArtifacts: [],
  locationSearchStep3Artifacts: [],
  locationSearchStep4Artifacts: [],
  activeLocationSearchJobId: null,
  activeLocationSearchStep3JobId: null,
  activeLocationSearchStep4JobId: null,
  activeTileCacheJobId: null,
  tileCacheProgressTimer: null,
  jobProgressTimer: null,
  jobControlsLocked: false,
  finalScaleLockActive: false,
  mapInteractionsLocked: false,
  capabilities: {
    synthetic_demo_enabled: false,
    demo_indexes_enabled: false,
    aoi_fallback_enabled: false,
    production_hardening_enabled: true,
  },
};

const $ = (selector) => document.querySelector(selector);
const message = (text) => { $('#message').textContent = text; };

const FINAL_SCALE_DENOMINATOR = 60000;
const FINAL_REFERENCE_ZOOM = 13;
const WEB_MERCATOR_INITIAL_RESOLUTION = 156543.03392804097;
const STANDARD_PIXEL_SIZE_M = 0.00028;

const CANDIDATE_COLORS = [
  '#2563eb', '#dc2626', '#16a34a', '#9333ea',
  '#ea580c', '#0891b2', '#be123c', '#4f46e5',
];

function colorForImage(imageId) {
  const value = String(imageId || 'imagem');
  let hash = 0;
  for (const char of value) hash += char.charCodeAt(0);
  return CANDIDATE_COLORS[hash % CANDIDATE_COLORS.length];
}

function rgbaFromHex(hex, alpha) {
  const value = hex.replace('#', '');
  const r = parseInt(value.slice(0, 2), 16);
  const g = parseInt(value.slice(2, 4), 16);
  const b = parseInt(value.slice(4, 6), 16);
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

function info(text) {
  message(text);
}

function setUiBusy(busy, text = '') {
  state.processingLocked = busy;
  document.body.classList.toggle('is-busy', busy);
  $('#submit-job').disabled = busy;
  $('#draw-aoi').disabled = busy;
  $('#clear-aoi').disabled = busy;
  $('#fit-brazil').disabled = busy;
  if (text) info(text);
  setMapInteractionsLocked(busy || state.jobControlsLocked);
}


function jobControlElements() {
  return [
    '#submit-job', '#image-input', '#reference-source', '#custom-reference-url',
    '#final-reference-mbtiles', '#reference-terms', '#draw-aoi', '#clear-aoi'
  ].map((selector) => $(selector)).filter(Boolean);
}

function setJobControlsLocked(locked) {
  state.jobControlsLocked = locked;
  for (const element of jobControlElements()) element.disabled = locked;
  const cancel = $('#cancel-job');
  if (cancel) {
    cancel.classList.toggle('hidden', !locked || !state.activeJobId);
    cancel.disabled = !locked || !state.activeJobId;
    if (!locked || !state.activeJobId) cancel.textContent = 'Cancelar job';
  }
  setMapInteractionsLocked(locked);
}

function ensureMapLayerHealth() {
  if (!state.map || !window.ol) return;
  if (!state.baseLayer || !state.baseLayer.getSource()) resetBaseLayerToDefaultMap();
  state.baseLayer?.setVisible(true);
  state.map.updateSize();
  state.baseLayer?.getSource()?.refresh?.();
  state.referenceLayer?.getSource()?.refresh?.();
  state.mbtilesLayer?.getSource()?.refresh?.();
}

function enforceFinalScaleLock() {
  if (!state.finalScaleLockActive || !state.map || !state.aoiSource) return;
  const features = state.aoiSource.getFeatures();
  if (!features.length) return;
  const extent = state.aoiSource.getExtent();
  const center = ol.extent.getCenter(extent);
  const view = state.map.getView();
  view.setCenter(center);
  view.setZoom(targetZoomForScale());
}

function setMapInteractionsLocked(locked) {
  state.mapInteractionsLocked = locked;
  document.body.classList.toggle('map-locked', locked);
  if (!state.map) return;
  state.map.getInteractions().forEach((interaction) => interaction.setActive(!locked));
  if (locked) enforceFinalScaleLock();
}

function finalReferenceZoom() {
  const value = Number($('#final-reference-zoom')?.value || FINAL_REFERENCE_ZOOM);
  if (!Number.isFinite(value)) return FINAL_REFERENCE_ZOOM;
  return Math.max(0, Math.min(22, Math.round(value)));
}

function updateFinalScaleStatus() {
  const zoom = finalReferenceZoom();
  const output = $('#final-scale-status');
  if (output) {
    output.textContent = `Zoom final fixo: z${zoom} · escala aprox. 1:60.000`;
  }
}

function searchControlElements() {
  return [
    '#mbtiles-name', '#existing-mbtiles', '#tile-cache-min-zoom', '#tile-cache-max-zoom',
    '#location-index-max-tiles', '#tile-cache-max-mb', '#prior-gpkg-input', '#prior-gpkg-select',
    '#prior-gpkg-mode', '#upload-prior-gpkg', '#cache-mbtiles', '#build-index',
    '#existing-reference-index', '#refresh-reference-indexes',
    '#run-location-search', '#run-batch-location-search', '#open-auto-aoi-panel', '#run-auto-aoi-preview'
  ].map((selector) => $(selector)).filter(Boolean);
}

function setSearchControlsLocked(locked) {
  state.searchControlsLocked = locked;
  for (const element of searchControlElements()) element.disabled = locked;
  const cancelButton = $('#cancel-mbtiles');
  if (cancelButton) cancelButton.disabled = !locked || !state.activeTileCacheJobId;
  document.body.classList.toggle('search-locked', locked);
  updateSearchActionState();
}

function updateSearchActionState() {
  const uploadCount = state.uploads.filter((upload) => Boolean(upload.asset_uri)).length;
  const hasIndex = Boolean(state.referenceIndexId);
  const locked = state.searchControlsLocked;
  const singleButton = $('#run-location-search');
  if (singleButton) {
    singleButton.disabled = locked || !hasIndex || uploadCount < 1;
    singleButton.title = hasIndex
      ? 'Busca candidatos para a imagem principal e exporta GeoJSON/GPKG. Não limita a busca do lote.'
      : 'Crie primeiro o índice de busca visual.';
  }
  const batchButton = $('#run-batch-location-search');
  if (batchButton) {
    batchButton.disabled = locked || !hasIndex || uploadCount < 2;
    batchButton.title = uploadCount < 2
      ? 'Consenso do lote exige pelo menos 2 imagens enviadas.'
      : 'Busca candidatos para todas as imagens, gera múltiplos clusters de consenso, outliers e GPKG consolidado.';
  }
  updateAutoAoiActionState();
}

function targetZoomForScale(scaleDenominator = FINAL_SCALE_DENOMINATOR) {
  const targetResolution = scaleDenominator * STANDARD_PIXEL_SIZE_M;
  return Math.log2(WEB_MERCATOR_INITIAL_RESOLUTION / targetResolution);
}

function lockMapToAoiForFinalProcessing() {
  if (!state.map || !state.aoiSource || !state.aoiSource.getFeatures().length) return;
  state.finalScaleLockActive = true;
  const extent = state.aoiSource.getExtent();
  const view = state.map.getView();
  view.fit(extent, { padding: [80, 80, 80, 80], duration: 150 });
  window.setTimeout(() => {
    enforceFinalScaleLock();
    ensureMapLayerHealth();
  }, 180);
}


function aoiFallbackAllowed() {
  return state.capabilities.aoi_fallback_enabled || navigator.webdriver === true;
}

function setRuntimeBanner() {
  const banner = $('#runtime-banner');
  if (!banner) return;
  const hardening = state.capabilities.production_hardening_enabled;
  banner.className = hardening ? 'runtime-banner production' : 'runtime-banner demo';
  banner.textContent = hardening
    ? 'Modo produção: artefatos sintéticos, índices demo e AOI fallback ficam bloqueados salvo configuração explícita.'
    : 'Modo demo: recursos sintéticos podem estar habilitados. Não use resultados demo como evidência operacional.';
}

async function loadRuntimeCapabilities() {
  try {
    const response = await fetch('/api/v1/runtime/capabilities');
    if (!response.ok) throw new Error(await responseDetail(response));
    const payload = await response.json();
    state.capabilities = payload.capabilities ?? state.capabilities;
    setRuntimeBanner();
  } catch {
    setRuntimeBanner();
  }
}

function modeValue() {
  return document.querySelector('input[name="mode"]:checked')?.value ?? 'balanced';
}

async function responseDetail(response) {
  const fallback = `HTTP ${response.status} ${response.statusText}`;

  try {
    const payload = await response.clone().json();
    if (typeof payload?.detail === 'string') return payload.detail;
    if (payload?.detail) return JSON.stringify(payload.detail);
    return JSON.stringify(payload);
  } catch {
    try {
      return await response.clone().text();
    } catch {
      return fallback;
    }
  }
}

function webMercatorPolygonFromExtent(extent) {
  const bottomLeft = [extent[0], extent[1]];
  const bottomRight = [extent[2], extent[1]];
  const topRight = [extent[2], extent[3]];
  const topLeft = [extent[0], extent[3]];
  return [[bottomLeft, bottomRight, topRight, topLeft, bottomLeft]];
}

function lonLatPolygonFromExtent(extent) {
  const bottomLeft = ol.proj.toLonLat([extent[0], extent[1]]);
  const bottomRight = ol.proj.toLonLat([extent[2], extent[1]]);
  const topRight = ol.proj.toLonLat([extent[2], extent[3]]);
  const topLeft = ol.proj.toLonLat([extent[0], extent[3]]);
  return [[bottomLeft, bottomRight, topRight, topLeft, bottomLeft]];
}

function boundsFromAoi() {
  if (!state.aoi?.geometry?.coordinates?.[0]) return null;
  const ring = state.aoi.geometry.coordinates[0];
  const xs = ring.map((point) => point[0]);
  const ys = ring.map((point) => point[1]);
  return {
    minx: Math.min(...xs),
    miny: Math.min(...ys),
    maxx: Math.max(...xs),
    maxy: Math.max(...ys),
    crs: state.aoi.crs || 'EPSG:3857',
  };
}

function aoiAreaKm2() {
  const bounds = boundsFromAoi();
  if (!bounds) return null;
  if ((bounds.crs || '').toUpperCase() === 'EPSG:3857') {
    return Math.abs((bounds.maxx - bounds.minx) * (bounds.maxy - bounds.miny)) / 1_000_000;
  }
  const transformed = ol.proj.transformExtent(
    [bounds.minx, bounds.miny, bounds.maxx, bounds.maxy],
    bounds.crs || 'EPSG:4326',
    'EPSG:3857',
  );
  return Math.abs((transformed[2] - transformed[0]) * (transformed[3] - transformed[1])) / 1_000_000;
}

function updateAoiAreaOutput() {
  const output = $('#aoi-area-output');
  if (!output) return;
  const area = aoiAreaKm2();
  if (area === null) {
    output.textContent = 'Área da AOI: não calculada.';
    return;
  }
  const formatted = area >= 1000 ? area.toLocaleString('pt-BR', { maximumFractionDigits: 0 }) : area.toLocaleString('pt-BR', { maximumFractionDigits: 2 });
  const advisory = area >= 3000 && area <= 5000
    ? 'Faixa grande adequada para cache MBTiles local; evite georreferenciamento final online direto.'
    : area > 5000
      ? 'AOI muito grande; use MBTiles local, max_tiles/max_MB altos e considere subdividir para georreferenciamento final.'
      : 'AOI operacional em metros; para grandes áreas, prefira cache MBTiles local.';
  output.textContent = `Área da AOI: ${formatted} km² (EPSG:3857). ${advisory}`;
}

async function ensureUploadsForLocationSearch() {
  const files = Array.from($('#image-input').files ?? []);
  if (files.length === 0 && state.uploads.length === 0) {
    throw new Error('Selecione ao menos uma imagem para buscar localização provável.');
  }
  if (state.uploads.length === 0) {
    $('#search-status').textContent = 'Enviando imagens para busca provável...';
    state.uploads = await uploadFiles(files);
    renderUploads();
    updateSearchActionState();
  }
}

async function loadMbtilesCatalog() {
  const searchSelect = $('#existing-mbtiles');
  const finalSelect = $('#final-reference-mbtiles');
  if (!searchSelect && !finalSelect) return;
  const populate = (select, placeholder) => {
    if (!select) return;
    const currentValue = select.value;
    select.innerHTML = `<option value="">${placeholder}</option>`;
    for (const item of state.mbtilesCatalog) {
      const option = document.createElement('option');
      option.value = item.name;
      const sizeMb = item.size_bytes ? (Number(item.size_bytes) / (1024 * 1024)).toFixed(1) : '0.0';
      option.textContent = `${item.name} — ${sizeMb} MB`;
      select.appendChild(option);
    }
    if (currentValue && state.mbtilesCatalog.some((item) => item.name === currentValue)) select.value = currentValue;
  };
  try {
    const response = await fetch('/api/v1/tile-cache/mbtiles');
    if (!response.ok) throw new Error(await responseDetail(response));
    const payload = await response.json();
    state.mbtilesCatalog = payload.mbtiles ?? [];
    populate(searchSelect, 'Selecionar MBTiles para busca nacional...');
    populate(finalSelect, 'Selecionar MBTiles para georreferenciamento final...');
    if (state.activeMbtilesName && searchSelect) searchSelect.value = state.activeMbtilesName;
    if (state.finalReferenceMbtilesName && finalSelect) finalSelect.value = state.finalReferenceMbtilesName;
  } catch (error) {
    if (searchSelect) searchSelect.innerHTML = '<option value="">Falha ao listar MBTiles</option>';
    if (finalSelect) finalSelect.innerHTML = '<option value="">Falha ao listar MBTiles</option>';
  }
}

function selectExistingMbtiles() {
  const name = $('#existing-mbtiles')?.value ?? '';
  if (!name) return;
  state.activeMbtilesName = name;
  $('#mbtiles-name').value = name;
  $('#search-status').textContent =
    `MBTiles local selecionado para busca nacional: ${name}. Próximo passo: criar índice visual antes da busca provável.`;
}

async function selectFinalReferenceMbtiles() {
  const name = $('#final-reference-mbtiles')?.value ?? '';
  state.finalReferenceMbtilesName = name || null;
  const output = $('#final-mbtiles-metadata');

  if (!name) {
    state.finalReferenceMbtilesMetadata = null;
    clearMbtilesLayer();
    if (selectedSource()?.kind === 'mbtiles') {
      resetBaseLayerToDefaultMap();
    }
    if (output) output.textContent = 'Nenhum MBTiles final selecionado.';
    return;
  }

  const metadata = await loadMbtilesAsMapLayer(name);
  state.finalReferenceMbtilesMetadata = metadata;
  const zooms = metadata.zooms?.length
    ? metadata.zooms.join(', ')
    : `${metadata.minzoom ?? '?'}–${metadata.maxzoom ?? '?'}`;
  const operationalBounds = Array.isArray(metadata.operational_bounds)
    ? metadata.operational_bounds
    : metadata.bounds_epsg3857;
  const bounds3857 = Array.isArray(operationalBounds)
    ? operationalBounds.map((v) => Number(v).toFixed(1)).join(', ')
    : 'sem bounds operacional';

  if (output) {
    output.innerHTML =
      `<strong>MBTiles final carregado</strong><br>` +
      `CRS operacional: EPSG:3857 · zooms ${zooms} · formato ${metadata.format ?? 'desconhecido'}<br>` +
      `Cobertura operacional EPSG:3857: ${bounds3857}`;
  }
  message(`MBTiles local selecionado e carregado no mapa como referência final: ${name}.`);
}


async function loadPriorGpkgCatalog() {
  const select = $('#prior-gpkg-select');
  if (!select) return;
  try {
    const response = await fetch('/api/v1/location-search/prior-gpkg');
    if (!response.ok) throw new Error(await responseDetail(response));
    const payload = await response.json();
    state.priorGpkgCatalog = payload.items ?? [];
    select.innerHTML = '<option value="">Nenhum GPKG prévio</option>';
    for (const item of state.priorGpkgCatalog) {
      const option = document.createElement('option');
      option.value = item.name;
      option.textContent = `${item.name} — ${formatBytes(item.size_bytes)}`;
      select.appendChild(option);
    }
  } catch {
    select.innerHTML = '<option value="">Falha ao listar GPKG</option>';
  }
}

async function loadReferenceIndexCatalog() {
  const select = $('#existing-reference-index');
  if (!select) return;
  try {
    const response = await fetch('/api/v1/location-search/indexes');
    if (!response.ok) throw new Error(await responseDetail(response));
    const payload = await response.json();
    state.referenceIndexCatalog = payload.items ?? [];
    select.innerHTML = '<option value="">Nenhum índice visual existente</option>';
    for (const item of state.referenceIndexCatalog) {
      const option = document.createElement('option');
      option.value = item.index_id;
      option.textContent = `${item.index_id} — ${item.patch_count} patches — ${item.index_kind}`;
      select.appendChild(option);
    }
    if (!state.referenceIndexId && state.referenceIndexCatalog.length === 1) {
      state.referenceIndexId = state.referenceIndexCatalog[0].index_id;
      state.referenceIndexIsReal = Boolean(state.referenceIndexCatalog[0].real_reference_index);
      renderIndexArtifacts(state.referenceIndexId, state.referenceIndexCatalog[0].artifacts || []);
    }
    if (state.referenceIndexId) select.value = state.referenceIndexId;
    updateSearchActionState();
  } catch {
    select.innerHTML = '<option value="">Falha ao listar índices</option>';
  }
}

function selectExistingReferenceIndex() {
  const select = $('#existing-reference-index');
  const indexId = select?.value || '';
  if (!indexId) {
    state.referenceIndexId = null;
    state.referenceIndexIsReal = false;
    $('#search-status').textContent =
      'Nenhum índice visual selecionado. Crie um índice ou selecione um índice existente antes das buscas de candidatos e consensos.';
    updateSearchActionState();
    return;
  }
  const item = state.referenceIndexCatalog.find((candidate) => candidate.index_id === indexId);
  state.referenceIndexId = indexId;
  state.referenceIndexIsReal = Boolean(item?.real_reference_index);
  renderIndexArtifacts(indexId, item?.artifacts || []);
  $('#search-status').textContent =
    `Índice visual existente selecionado: ${indexId}. ` +
    'Agora é possível buscar regiões prováveis da imagem principal ou consenso do lote.';
  updateSearchActionState();
}

async function uploadPriorGpkg() {
  const input = $('#prior-gpkg-input');
  const file = input?.files?.[0];
  if (!file) throw new Error('Selecione um arquivo .gpkg prévio.');
  const form = new FormData();
  form.append('file', file);
  const response = await fetch('/api/v1/location-search/prior-gpkg', { method: 'POST', body: form });
  if (!response.ok) throw new Error(await responseDetail(response));
  const payload = await response.json();
  await loadPriorGpkgCatalog();
  $('#prior-gpkg-select').value = payload.name;
  const isVisualIndexFootprint = String(payload.name || '').toLowerCase().includes('visual_index_footprints');
  $('#search-status').textContent = isVisualIndexFootprint
    ? `GPKG importado: ${payload.name}. Atenção: este arquivo é auditoria dos footprints do índice; para as buscas de candidatos e consensos selecione o índice visual existente na lista de índices.`
    : `GPKG prévio importado: ${payload.name}. Ele pode ser reutilizado/anexado em novas buscas, mas não substitui o índice visual.`;
}

function formatBytes(bytes) {
  const value = Number(bytes || 0);
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${(value / (1024 * 1024)).toFixed(1)} MB`;
}

function renderLocationSearchArtifacts(jobId, artifacts, stage = 'generic') {
  const safeArtifacts = artifacts || [];
  if (stage === 'step3') {
    state.activeLocationSearchStep3JobId = jobId || null;
    state.locationSearchStep3Artifacts = safeArtifacts;
  } else if (stage === 'step4') {
    state.activeLocationSearchStep4JobId = jobId || null;
    state.locationSearchStep4Artifacts = safeArtifacts;
  }
  state.activeLocationSearchJobId = jobId || null;
  state.locationSearchArtifacts = safeArtifacts;

  const targets = stage === 'step4'
    ? [{
        box: $('#location-artifacts-step4'),
        list: $('#location-artifact-list-step4'),
        zip: $('#download-location-artifacts-zip-step4'),
        artifacts: state.locationSearchStep4Artifacts,
        currentJobId: state.activeLocationSearchStep4JobId,
      }]
    : stage === 'step3'
      ? [{
          box: $('#location-artifacts-step3'),
          list: $('#location-artifact-list-step3'),
          zip: $('#download-location-artifacts-zip-step3'),
          artifacts: state.locationSearchStep3Artifacts,
          currentJobId: state.activeLocationSearchStep3JobId,
        }]
      : [{
          box: $('#location-artifacts'),
          list: $('#location-artifact-list'),
          zip: $('#download-location-artifacts-zip'),
          artifacts: safeArtifacts,
          currentJobId: jobId,
        }];

  for (const target of targets) {
    const { box, list, zip, artifacts: targetArtifacts, currentJobId } = target;
    if (!list || !box) continue;
    list.innerHTML = '';
    if (!currentJobId || !targetArtifacts.length) {
      box.classList.add('hidden');
      if (zip) zip.classList.add('hidden');
      continue;
    }
    box.classList.remove('hidden');
    if (zip) {
      zip.href = `/api/v1/location-search/batch-jobs/${encodeURIComponent(currentJobId)}/artifacts.zip`;
      zip.classList.remove('hidden');
    }
    for (const artifact of targetArtifacts) {
      const name = String(artifact).split(/[\\/]/).pop();
      if (!name) continue;
      const item = document.createElement('li');
      const link = document.createElement('a');
      link.href = `/api/v1/location-search/batch-jobs/${encodeURIComponent(currentJobId)}/artifacts/${encodeURIComponent(name)}`;
      link.textContent = name;
      item.appendChild(link);
      list.appendChild(item);
    }
  }
}

function renderIndexArtifacts(indexId, artifacts) {
  const list = $('#location-index-artifact-list');
  const box = $('#location-index-artifacts');
  if (!list || !box) return;
  list.innerHTML = '';
  if (!indexId || !artifacts || !artifacts.length) {
    box.classList.add('hidden');
    return;
  }
  box.classList.remove('hidden');
  for (const name of artifacts) {
    const item = document.createElement('li');
    const link = document.createElement('a');
    link.href = `/api/v1/location-search/indexes/${encodeURIComponent(indexId)}/artifacts/${encodeURIComponent(name)}`;
    link.textContent = name;
    item.appendChild(link);
    list.appendChild(item);
  }
}

function renderTileCacheProgress(progress) {
  const percent = Number(progress.percent_complete || 0);
  $('#tile-cache-progress').value = percent;
  $('#tile-cache-progress-percent').textContent = `${percent.toFixed(2)}%`;
  $('#tile-cache-progress-title').textContent = progress.complete
    ? 'Cache MBTiles concluído'
    : progress.running
      ? 'Baixando referência local...'
      : 'Cache MBTiles aguardando/retomável';
  $('#tile-cache-progress-detail').textContent =
    `${progress.downloaded_tiles}/${progress.requested_tiles} tiles baixados · ` +
    `pendentes: ${progress.pending_tiles} · falhados: ${progress.failed_tiles} · ` +
    `ignorados: ${progress.skipped_tiles} · tamanho: ${formatBytes(progress.size_bytes)}.`;
}

async function pollTileCacheProgress(jobId, mbtilesName) {
  const params = new URLSearchParams({ mbtiles_name: mbtilesName });
  const response = await fetch(`/api/v1/tile-cache/jobs/${jobId}/progress?${params.toString()}`);
  if (!response.ok) throw new Error(await responseDetail(response));
  const progress = await response.json();
  renderTileCacheProgress(progress);
  if (progress.complete || (!progress.running && progress.requested_tiles > 0)) {
    window.clearInterval(state.tileCacheProgressTimer);
    state.tileCacheProgressTimer = null;
    await loadMbtilesCatalog();
    setSearchControlsLocked(false);
    $('#search-status').textContent = progress.complete
      ? `MBTiles ${mbtilesName} concluído. Próximo passo: criar índice de busca visual.`
      : `MBTiles ${mbtilesName} pausado/retomável. Falhas: ${progress.failed_tiles}. Clique novamente em baixar/retomar para continuar.`;
  }
}

function startTileCachePolling(jobId, mbtilesName) {
  if (state.tileCacheProgressTimer) window.clearInterval(state.tileCacheProgressTimer);
  state.tileCacheProgressTimer = window.setInterval(() => {
    pollTileCacheProgress(jobId, mbtilesName).catch((error) => {
      window.clearInterval(state.tileCacheProgressTimer);
      state.tileCacheProgressTimer = null;
      message(error instanceof Error ? error.message : 'Erro ao consultar progresso MBTiles.');
    });
  }, 1500);
}

function setAoiFromFeature(feature) {
  const extent = feature.getGeometry().getExtent();
  const coordinates3857 = webMercatorPolygonFromExtent(extent);
  const coordinates4326 = lonLatPolygonFromExtent(extent);
  state.aoi = {
    crs: 'EPSG:3857',
    geometry: { type: 'Polygon', coordinates: coordinates3857 },
    geometry_epsg4326: { type: 'Polygon', coordinates: coordinates4326 },
  };
  const xs = coordinates3857[0].map((point) => point[0]);
  const ys = coordinates3857[0].map((point) => point[1]);
  $('#aoi-output').textContent =
    `AOI EPSG:3857 bbox (${Math.min(...xs).toFixed(1)}, ${Math.min(...ys).toFixed(1)}, ` +
    `${Math.max(...xs).toFixed(1)}, ${Math.max(...ys).toFixed(1)}) m.`;
  updateAoiAreaOutput();
  if (state.autoAoiPreview) clearAutoAoiPreview(false);
}

function clearAoi() {
  state.aoi = null;
  state.aoiSource?.clear();
  $('#aoi-output').textContent = 'Nenhuma AOI desenhada. Use o mapa à direita.';
  updateAoiAreaOutput();
  if (state.autoAoiPreview) clearAutoAoiPreview(false);
}

function normalizeTileY(rawY, z) {
  const max = 2 ** z;
  const xyzY = rawY < 0 ? -rawY - 1 : rawY;
  if (xyzY < 0 || xyzY >= max) return null;
  return xyzY;
}

function normalizeTileX(rawX, z) {
  const max = 2 ** z;
  return ((rawX % max) + max) % max;
}

function tileXYToQuadKey(x, y, z) {
  let quadkey = '';
  for (let level = z; level > 0; level -= 1) {
    let digit = 0;
    const mask = 1 << (level - 1);
    if ((x & mask) !== 0) digit += 1;
    if ((y & mask) !== 0) digit += 2;
    quadkey += String(digit);
  }
  return quadkey;
}

function tileUrlFunctionForQuadkey(template) {
  return (tileCoord) => {
    if (!tileCoord) return undefined;
    const z = tileCoord[0];
    const x = normalizeTileX(tileCoord[1], z);
    const y = normalizeTileY(tileCoord[2], z);
    if (y === null) return undefined;
    const quadkey = tileXYToQuadKey(x, y, z);
    return template.replace('{q}', quadkey).replace('{z}', z).replace('{x}', x).replace('{y}', y);
  };
}

function mbtilesTileUrl(name) {
  return `/api/v1/tile-cache/mbtiles/${encodeURIComponent(name)}/tiles/{z}/{x}/{y}`;
}

function resetBaseLayerToDefaultMap() {
  if (!state.baseLayer) return;

  state.baseLayer.setSource(new ol.source.OSM());
  state.baseLayer.setVisible(true);
  state.baseLayer.setOpacity(1);
}

function clearMbtilesLayer() {
  if (!state.mbtilesLayer) return;

  state.mbtilesLayer.setSource(null);
  state.mbtilesLayer.setVisible(false);
}

function clearReferenceLayer() {
  if (!state.referenceLayer) return;

  state.referenceLayer.setSource(null);
  state.referenceLayer.setVisible(false);
}

function wmsBooleanParam(params, upperName, lowerName, fallback) {
  const value = params.get(upperName) ?? params.get(lowerName);
  if (value === null || value === undefined || value === '') return fallback;
  return String(value).toUpperCase() === 'FALSE' ? 'FALSE' : 'TRUE';
}

function wmsOptionsFromUrl(rawUrl) {
  const parsed = new URL(rawUrl, window.location.origin);
  const params = parsed.searchParams;

  const layers = params.get('LAYERS') || params.get('layers');
  if (!layers) {
    throw new Error('URL WMS customizada precisa conter o parâmetro LAYERS.');
  }

  const ignoredParams = new Set([
    'BBOX',
    'CRS',
    'EXCEPTIONS',
    'HEIGHT',
    'REQUEST',
    'SERVICE',
    'SRS',
    'WIDTH',
  ]);

  const wmsParams = {};
  for (const [key, value] of params.entries()) {
    const upperKey = key.toUpperCase();
    if (!ignoredParams.has(upperKey)) {
      wmsParams[upperKey] = value;
    }
  }

  wmsParams.LAYERS = layers;
  wmsParams.FORMAT = params.get('FORMAT') || params.get('format') || 'image/png';
  wmsParams.TRANSPARENT = wmsBooleanParam(params, 'TRANSPARENT', 'transparent', 'TRUE');
  wmsParams.VERSION = params.get('VERSION') || params.get('version') || '1.3.0';
  wmsParams.STYLES = params.get('STYLES') || params.get('styles') || '';
  wmsParams.TILED = wmsBooleanParam(params, 'TILED', 'tiled', 'TRUE');

  return {
    url: `${parsed.origin}${parsed.pathname}`,
    params: wmsParams,
  };
}

function wmsSourceFromCustomUrl(rawUrl) {
  const options = wmsOptionsFromUrl(rawUrl);

  return new ol.source.TileWMS({
    url: options.url,
    params: options.params,
    serverType: 'geoserver',
    crossOrigin: 'anonymous',
  });
}

async function loadMbtilesAsMapLayer(name) {
  resetBaseLayerToDefaultMap();
  clearReferenceLayer();
  
  const response = await fetch(`/api/v1/tile-cache/mbtiles/${encodeURIComponent(name)}/metadata`);
  if (!response.ok) throw new Error(await responseDetail(response));

  const metadata = await response.json();
  const minZoom = Number(metadata.minzoom ?? (metadata.zooms?.[0] ?? 0));
  const maxZoom = Number(metadata.maxzoom ?? (metadata.zooms?.[metadata.zooms.length - 1] ?? 22));

  if (state.mbtilesLayer) {
    state.mbtilesLayer.setSource(new ol.source.XYZ({
      url: mbtilesTileUrl(name),
      minZoom,
      maxZoom,
      crossOrigin: 'anonymous',
    }));
    state.mbtilesLayer.setVisible(true);
  }

  if (state.map) {
    const operationalBounds = Array.isArray(metadata.operational_bounds)
      ? metadata.operational_bounds
      : metadata.bounds_epsg3857;
    if (Array.isArray(operationalBounds) && operationalBounds.length === 4) {
      state.map.getView().fit(operationalBounds, { padding: [50, 50, 50, 50], duration: 250 });
    } else if (Array.isArray(metadata.metadata_bounds) && metadata.metadata_bounds.length === 4) {
      const extent = ol.proj.transformExtent(metadata.metadata_bounds, 'EPSG:4326', 'EPSG:3857');
      state.map.getView().fit(extent, { padding: [50, 50, 50, 50], duration: 250 });
    }
  }

  return metadata;
}

async function loadMiGridLayer() {
  if (!state.map || !state.miGridSource) return;
  if (state.miGridSource.getFeatures().length > 0) return;

  const response = await fetch('/api/v1/reference-grid/mi-100k');
  if (!response.ok) throw new Error(await responseDetail(response));

  const geojson = await response.json();
  const dataProjection = geojson?.crs?.properties?.name || 'EPSG:3857';

  const features = new ol.format.GeoJSON().readFeatures(geojson, {
    dataProjection,
    featureProjection: 'EPSG:3857',
  });

  state.miGridSource.addFeatures(features);
}

async function toggleMiGrid() {
  const checked = Boolean($('#toggle-mi-grid')?.checked);
  if (!state.miGridLayer) return;
  state.miGridLayer.setVisible(checked);
  if (checked) await loadMiGridLayer();
}

function selectedSource() {
  const sourceId = $('#reference-source')?.value || '';
  if (!sourceId) return null;
  return state.sources.find((source) => source.id === sourceId) ?? null;
}

function selectedReference() {
  const source = selectedSource();
  if (!source) throw new Error('Selecione uma referência real.');
  if (source.id === 'local_mbtiles' || source.kind === 'mbtiles') {
    const mbtilesName = $('#final-reference-mbtiles')?.value || '';
    if (!mbtilesName) throw new Error('Selecione um MBTiles local para o georreferenciamento final na seção Referência.');
    return {
      type: 'mbtiles',
      kind: 'mbtiles',
      source_id: 'local_mbtiles',
      uri: `mbtiles://${mbtilesName}`,
      mbtiles_name: mbtilesName,
      mbtiles_path: mbtilesName,
      provider: 'MBTiles local',
      accepted_terms: true,
    };
  }
  const customUrl = $('#custom-reference-url').value.trim();
  const uri = source.id.startsWith('custom_') ? customUrl : source.uri;
  return {
    type: source.kind,
    kind: source.kind,
    source_id: source.id,
    uri,
    url_template: source.url_template ?? customUrl,
    provider: source.provider,
    accepted_terms: $('#reference-terms').checked,
  };
}

function updateBaseLayerForSource() {
  const source = selectedSource();

  $('#custom-url-wrap').classList.toggle('hidden', !source?.id.startsWith('custom_'));
  $('#final-mbtiles-wrap')?.classList.toggle(
    'hidden',
    !(source?.id === 'local_mbtiles' || source?.kind === 'mbtiles'),
  );

  const localDemoWarning = source?.id === 'reference_smoke'
    ? 'Demo/fixture interno: não representa um arquivo local do usuário e não deve ser usado como referência operacional.'
    : source?.id === 'local_mbtiles'
      ? 'Referência local real: selecione explicitamente o MBTiles final nesta seção. O MBTiles da busca nacional não será usado automaticamente.'
      : '';

  const warningText = source?.license_warning ?? localDemoWarning;
  const resolvedWarning = source ? warningText : 'Selecione uma referência real.';
  $('#source-warning').classList.toggle('hidden', !resolvedWarning);
  $('#source-warning').textContent = resolvedWarning;

  if (source?.requires_terms_acceptance) {
    $('#reference-terms').checked = false;
  }

  if (!state.map || !state.baseLayer || !state.referenceLayer) return;
  if (!source) {
    resetBaseLayerToDefaultMap();
    clearReferenceLayer();
    clearMbtilesLayer();
    return;
  }

  if (source.kind === 'mbtiles') {
    resetBaseLayerToDefaultMap();
    clearReferenceLayer();

    if ($('#final-reference-mbtiles')?.value) {
      selectFinalReferenceMbtiles().catch((error) => message(error.message));
    } else {
      clearMbtilesLayer();
    }
    return;
  }

  clearMbtilesLayer();
  resetBaseLayerToDefaultMap();

  const template = source.id.startsWith('custom_')
    ? $('#custom-reference-url').value.trim()
    : source.url_template;

  if (source.kind === 'wms') {
    const rawUrl = source.id.startsWith('custom_')
      ? $('#custom-reference-url').value.trim()
      : (source.url_template || source.uri || '');

    if (!rawUrl) {
      resetBaseLayerToDefaultMap();
      return;
    }

    state.referenceLayer.setSource(wmsSourceFromCustomUrl(rawUrl));
    state.referenceLayer.setVisible(true);
    state.referenceLayer.setOpacity(1);
    return;
  }

  if (!template) {
    resetBaseLayerToDefaultMap();
    return;
  }

  if (source.kind === 'quadkey') {
    state.referenceLayer.setSource(new ol.source.XYZ({
      tileUrlFunction: tileUrlFunctionForQuadkey(template),
      crossOrigin: 'anonymous',
    }));
    state.referenceLayer.setVisible(true);
    state.referenceLayer.setOpacity(1);
    return;
  }

  if (source.kind === 'xyz' || source.kind === 'wmts') {
    state.referenceLayer.setSource(new ol.source.XYZ({
      url: template,
      crossOrigin: 'anonymous',
    }));
    state.referenceLayer.setVisible(true);
    state.referenceLayer.setOpacity(1);
    return;
  }

  clearReferenceLayer();
  resetBaseLayerToDefaultMap();
}

function miGridLabel(feature) {
  const raw = String(feature.get('mi') ?? '').trim();

  if (!raw) return '';

  return raw
    .replace(/^MI[-_\s]*100K[-_\s]*/i, '')
    .replace(/^MI[-_\s]*/i, '')
    .trim();
}

function initMap() {
  if (!window.ol) {
    $('#map').textContent = 'OpenLayers não carregou. Verifique conexão com CDN.';
    if (aoiFallbackAllowed()) {
      $('#map').addEventListener('click', () => {
        const fallbackExtent = ol.proj.transformExtent(
          [-47.95, -15.95, -47.75, -15.75],
          'EPSG:4326',
          'EPSG:3857',
        );
        state.aoi = {
          crs: 'EPSG:3857',
          geometry: { type: 'Polygon', coordinates: webMercatorPolygonFromExtent(fallbackExtent) },
          geometry_epsg4326: {
            type: 'Polygon',
            coordinates: [[[-47.95, -15.95], [-47.75, -15.95], [-47.75, -15.75], [-47.95, -15.75], [-47.95, -15.95]]],
          },
        };
        $('#aoi-output').textContent = 'AOI fallback EPSG:3857 em Brasília habilitada para teste.';
        updateAoiAreaOutput();
      });
    }
    return;
  }
  state.baseLayer = new ol.layer.Tile({ source: new ol.source.OSM() });
  state.referenceLayer = new ol.layer.Tile({
    source: null,
    visible: false,
    opacity: 1,
  });
  state.mbtilesLayer = new ol.layer.Tile({
    source: null,
    visible: false,
    opacity: 0.85,
  });
  state.aoiSource = new ol.source.Vector();
  state.candidateSource = new ol.source.Vector();
  state.candidatePointSource = new ol.source.Vector();
  state.consensusClusterSource = new ol.source.Vector();
  state.outlierSource = new ol.source.Vector();
  state.autoAoiSource = new ol.source.Vector();
  state.miGridSource = new ol.source.Vector();
  const aoiLayer = new ol.layer.Vector({
    source: state.aoiSource,
    zIndex: 300,
    style: new ol.style.Style({
      stroke: new ol.style.Stroke({ color: '#2563eb', width: 3 }),
      fill: new ol.style.Fill({ color: 'rgba(37, 99, 235, 0.12)' }),
    }),
  });
  const candidateLayer = new ol.layer.Vector({
    source: state.candidateSource,
    zIndex: 700,
    style: (feature) => {
      const color = feature.get('style_color') || '#f97316';
      return new ol.style.Style({
        stroke: new ol.style.Stroke({ color, width: 2 }),
        fill: new ol.style.Fill({ color: rgbaFromHex(color, 0.18) }),
      });
    },
  });
  const candidatePointLayer = new ol.layer.Vector({
    source: state.candidatePointSource,
    visible: true,
    zIndex: 760,
    style: (feature) => {
      const color = feature.get('style_color') || '#2563eb';
      return new ol.style.Style({
        image: new ol.style.Circle({
          radius: 5,
          fill: new ol.style.Fill({ color }),
          stroke: new ol.style.Stroke({ color: '#ffffff', width: 1 }),
        }),
      });
    },
  });
  const consensusClusterLayer = new ol.layer.Vector({
    source: state.consensusClusterSource,
    visible: true,
    zIndex: 720,
    style: (feature) => {
      const color = feature.get('style_color') || '#7c3aed';
      return new ol.style.Style({
        stroke: new ol.style.Stroke({ color, width: 3 }),
        fill: new ol.style.Fill({ color: rgbaFromHex(color, 0.16) }),
      });
    },
  });
  const outlierLayer = new ol.layer.Vector({
    source: state.outlierSource,
    visible: true,
    zIndex: 740,
    style: (feature) => {
      const color = feature.get('style_color') || '#ef4444';
      return new ol.style.Style({
        stroke: new ol.style.Stroke({ color, width: 2, lineDash: [6, 6] }),
        fill: new ol.style.Fill({ color: rgbaFromHex(color, 0.10) }),
      });
    },
  });
  const autoAoiLayer = new ol.layer.Vector({
    source: state.autoAoiSource,
    visible: true,
    zIndex: 780,
    style: (feature) => {
      const confidence = feature.get('confidence') || 'medium';
      const selected = Boolean(feature.get('selected'));
      const color = confidence === 'fallback' || !selected
        ? '#64748b'
        : confidence === 'high'
          ? '#0f766e'
          : '#ca8a04';
      const lineDash = confidence === 'high' ? undefined : confidence === 'fallback' ? [3, 7] : [9, 5];
      return new ol.style.Style({
        stroke: new ol.style.Stroke({ color, width: confidence === 'high' ? 4 : 3, lineDash }),
        fill: new ol.style.Fill({ color: rgbaFromHex(color, confidence === 'fallback' ? 0.08 : 0.12) }),
      });
    },
  });
  state.locationLayers = {
    candidatePolygons: candidateLayer,
    candidatePoints: candidatePointLayer,
    consensusClusters: consensusClusterLayer,
    outliers: outlierLayer,
    autoAois: autoAoiLayer,
  };
  state.miGridLayer = new ol.layer.Vector({
    source: state.miGridSource,
    visible: false,
    declutter: true,
    style: (feature) => new ol.style.Style({
      stroke: new ol.style.Stroke({ color: '#111827', width: 1 }),
      fill: new ol.style.Fill({ color: 'rgba(255, 255, 255, 0.02)' }),
      text: new ol.style.Text({
        text: miGridLabel(feature),
        font: '11px sans-serif',
        fill: new ol.style.Fill({ color: '#111827' }),
        stroke: new ol.style.Stroke({ color: '#ffffff', width: 3 }),
        overflow: true,
      }),
    }),
  });
  state.map = new ol.Map({
    target: 'map',
    layers: [
      state.baseLayer,
      state.referenceLayer,
      state.mbtilesLayer,
      state.miGridLayer,
      aoiLayer,
      candidateLayer,
      consensusClusterLayer,
      outlierLayer,
      candidatePointLayer,
      autoAoiLayer,
    ],
    view: new ol.View({ center: ol.proj.fromLonLat([-52.5, -14.2]), zoom: 4 }),
  });
  const tooltip = document.createElement('div');
  tooltip.id = 'candidate-hover-tooltip';
  tooltip.className = 'map-hover-tooltip hidden';
  document.body.appendChild(tooltip);
  state.map.on('pointermove', (event) => {
    let featureWithTip = null;
    state.map.forEachFeatureAtPixel(event.pixel, (item) => {
      if (item?.get('map_tip')) {
        featureWithTip = item;
        return true;
      }
      return false;
    }, { hitTolerance: 4 });
    const feature = featureWithTip;
    const tip = feature?.get('map_tip');
    if (!feature || !tip) {
      tooltip.classList.add('hidden');
      return;
    }
    tooltip.classList.remove('hidden');
    tooltip.style.left = `${event.originalEvent.pageX + 12}px`;
    tooltip.style.top = `${event.originalEvent.pageY + 12}px`;
    tooltip.textContent = tip;
  });
  state.modify = new ol.interaction.Modify({ source: state.aoiSource });
  state.map.addInteraction(state.modify);
  state.modify.on('modifyend', (event) => {
    const feature = event.features.item(0);
    if (feature) setAoiFromFeature(feature);
  });
}

function enableAoiDraw() {
  if (!state.map || !state.aoiSource) return;
  if (!state.aoi && aoiFallbackAllowed()) {
    const fallbackExtent = ol.proj.transformExtent(
      [-48.2, -16.1, -47.7, -15.6],
      'EPSG:4326',
      'EPSG:3857',
    );
    state.aoi = {
      crs: 'EPSG:3857',
      geometry: { type: 'Polygon', coordinates: webMercatorPolygonFromExtent(fallbackExtent) },
      geometry_epsg4326: {
        type: 'Polygon',
        coordinates: [[
          [-48.2, -16.1],
          [-47.7, -16.1],
          [-47.7, -15.6],
          [-48.2, -15.6],
          [-48.2, -16.1],
        ]],
      },
    };
    $('#aoi-output').textContent = 'AOI fallback EPSG:3857 habilitada para teste/headless; desenhe no mapa para substituir.';
    updateAoiAreaOutput();
  }
  if (state.draw) state.map.removeInteraction(state.draw);
  state.draw = new ol.interaction.Draw({ source: state.aoiSource, type: 'Circle', geometryFunction: ol.interaction.Draw.createBox() });
  state.draw.on('drawstart', () => state.aoiSource.clear());
  state.draw.on('drawend', (event) => {
    setAoiFromFeature(event.feature);
    state.map.removeInteraction(state.draw);
    state.draw = null;
  });
  state.map.addInteraction(state.draw);
  message('Arraste no mapa para desenhar a AOI.');
}

async function loadReferenceSources() {
  const response = await fetch('/api/v1/reference-sources');
  if (!response.ok) throw new Error(await responseDetail(response));
  const payload = await response.json();
  state.sources = payload.sources;
  const select = $('#reference-source');
  select.innerHTML = '';
  const placeholder = document.createElement('option');
  placeholder.value = '';
  placeholder.textContent = 'Selecione uma referência real';
  select.appendChild(placeholder);
  for (const source of state.sources) {
    const option = document.createElement('option');
    option.value = source.id;
    option.textContent = source.name;
    select.appendChild(option);
  }
  select.value = '';
  updateBaseLayerForSource();
}

async function uploadFiles(files) {
  const uploaded = [];
  for (const file of files) {
    const form = new FormData();
    form.append('file', file);
    const response = await fetch('/api/v1/uploads/images', { method: 'POST', body: form });
    if (!response.ok) throw new Error(`Falha no upload de ${file.name}: ${await responseDetail(response)}`);
    uploaded.push(await response.json());
    renderImageStatuses(uploaded, files);
  }
  return uploaded;
}

function renderUploadsPending(files) {
  const list = $('#upload-list');
  list.innerHTML = '';
  for (const [index, file] of files.entries()) {
    const item = document.createElement('li');
    item.innerHTML = `<strong>${index + 1}. ${file.name}</strong><span class="image-status">aguardando envio — ${Math.round(file.size / 1024)} KB</span>`;
    list.appendChild(item);
  }
  $('#batch-summary').textContent = `${files.length} imagem(ns) selecionada(s) para upload em lote.`;
}

function renderUploads() {
  const list = $('#upload-list');
  list.innerHTML = '';
  for (const [index, upload] of state.uploads.entries()) {
    const item = document.createElement('li');
    item.innerHTML = `<strong>${index + 1}. ${upload.filename}</strong><span class="image-status">enviado — ${Math.round(upload.size_bytes / 1024)} KB</span>`;
    list.appendChild(item);
  }
  $('#batch-summary').textContent = `${state.uploads.length} imagem(ns) pronta(s) para processamento em lote.`;
  renderImageStatuses(state.uploads);
}

function renderImageStatuses(uploads) {
  const panel = $('#image-status-list');
  if (!uploads.length) {
    panel.textContent = 'Nenhuma imagem enviada.';
    return;
  }
  panel.innerHTML = '<table><thead><tr><th>#</th><th>Imagem</th><th>Status</th></tr></thead><tbody></tbody></table>';
  const tbody = panel.querySelector('tbody');
  for (const [index, upload] of uploads.entries()) {
    const tr = document.createElement('tr');
    tr.innerHTML = `<td>${index + 1}</td><td>${upload.filename}</td><td>${upload.asset_uri ? 'upload ok' : 'selecionada'}</td>`;
    tbody.appendChild(tr);
  }
}

function validateFinalMbtilesZoom() {
  const source = selectedSource();
  if (!(source?.id === 'local_mbtiles' || source?.kind === 'mbtiles')) return;

  const metadata = state.finalReferenceMbtilesMetadata;
  const zoom = finalReferenceZoom();
  const available = Array.isArray(metadata?.zooms) ? metadata.zooms.map(Number) : [];
  if (available.length > 0 && !available.includes(zoom)) {
    throw new Error(
      `MBTiles final contém zooms [${available.join(', ')}], mas o job final pediu z${zoom}. ` +
      'Ajuste o campo “Zoom final da referência” para um zoom existente no MBTiles selecionado.',
    );
  }
}

function finalReferenceKindForReview() {
  const source = selectedSource();
  if (!source) return 'unknown';
  if (source.id === 'local_mbtiles' || source.kind === 'mbtiles') return 'local_mbtiles';
  if (source.kind === 'wms') return 'wms';
  return source.kind || 'unknown';
}

function confirmWmsReferenceBeforeJob() {
  const referenceKind = finalReferenceKindForReview();
  if (referenceKind !== 'wms') return true;

  const source = selectedSource();
  const sourceName = source?.name || source?.id || 'WMS selecionado';
  const ok = window.confirm(
    `A referência final selecionada é WMS (${sourceName}).\n\n` +
    'WMS pode funcionar para inspeção visual, mas costuma ser menos reprodutível para o georreferenciamento final que um MBTiles local, pois depende do servidor, escala, disponibilidade, política de cache e resposta dinâmica do serviço.\n\n' +
    'Deseja prosseguir com WMS mesmo assim?\n\n' +
    'OK: prosseguir criando o job com WMS.\n' +
    'Cancelar: voltar e modificar a referência, por exemplo para MBTiles local existente.',
  );

  if (!ok) {
    message('Criação do job interrompida. Modifique a referência para MBTiles local ou confirme o uso de WMS ao criar o job.');
  }
  return ok;
}


function validateBeforeJob() {
  if (state.uploads.length === 0) throw new Error('Envie pelo menos uma imagem.');
  if (!state.aoi) throw new Error('Desenhe uma AOI real no mapa antes de criar o job.');
  const source = selectedSource();
  if (!source) throw new Error('Selecione uma fonte de referência.');
  if (source.requires_terms_acceptance && !$('#reference-terms').checked) {
    throw new Error('Aceite a responsabilidade de uso/licença da fonte selecionada.');
  }
  if (source.id.startsWith('custom_') && !$('#custom-reference-url').value.trim()) {
    throw new Error('Informe a URL template da fonte customizada.');
  }
  if (source.id === 'local_mbtiles' && !$('#final-reference-mbtiles')?.value) {
    throw new Error('Selecione um MBTiles local explícito para o georreferenciamento final.');
  }
  validateFinalMbtilesZoom();
}



function applySprint21ModeDefaults(config) {
  if (config.mode === 'diagnostic') {
    config.diagnostic_artifacts = config.diagnostic_artifacts ?? true;
    config.diagnostic_max_drawn_matches = config.diagnostic_max_drawn_matches ?? 120;
    config.max_candidates = config.max_candidates ?? 12;
    config.retry_max_candidates = config.retry_max_candidates ?? 40;
    config.mosaic_retry_radii = config.mosaic_retry_radii ?? [0, 1, 2, 3];
    config.retry_mosaic_retry_radii = config.retry_mosaic_retry_radii ?? [0, 1, 2, 3];
    config.preprocess_modes = config.preprocess_modes ?? [
      'gray',
      'gray_clahe',
      'gray_edges',
      'gray_clahe_edges',
    ];
    config.retry_preprocess_modes = config.retry_preprocess_modes ?? config.preprocess_modes;
  }
  if (config.mode === 'bootstrap_intralote') {
    config.enable_batch_bootstrap = config.enable_batch_bootstrap ?? true;
    config.max_bootstrap_iterations = config.max_bootstrap_iterations ?? 5;
    config.min_seed_images = config.min_seed_images ?? 2;
    config.min_seed_confidence = config.min_seed_confidence ?? 0.75;
    config.max_reference_images_per_failed_image =
      config.max_reference_images_per_failed_image ?? 8;
    config.accept_only_if_improves_confidence =
      config.accept_only_if_improves_confidence ?? true;
    config.require_spatial_overlap = config.require_spatial_overlap ?? true;
    config.export_bootstrap_graph = config.export_bootstrap_graph ?? true;
    config.diagnostic_artifacts = config.diagnostic_artifacts ?? true;
  }
}


const AI_PRESET_CONFIGS = {
  off: {
    enabled: false,
    policy: 'off',
    device: 'auto',
    matchers: ['lightglue'],
    payload: {},
  },
  diagnostic_cpu: {
    enabled: true,
    policy: 'diagnostic_only',
    device: 'cpu',
    matchers: ['lightglue'],
    payload: {
      ai_max_pairs_per_image: 1,
      ai_max_seconds_per_pair: 60,
      ai_max_image_side: 768,
      ai_max_matches: 1000,
    },
  },
  lightglue_only: {
    enabled: true,
    policy: 'diagnostic_only',
    device: 'auto',
    matchers: ['lightglue'],
    payload: {
      ai_max_pairs_per_image: 1,
      ai_max_seconds_per_pair: 60,
      ai_max_image_side: 1024,
      ai_max_matches: 1500,
    },
  },
  cascade_restricted: {
    enabled: true,
    policy: 'cascade',
    device: 'auto',
    matchers: ['lightglue', 'efficientloftr'],
    payload: {
      ai_max_pairs_per_image: 2,
      ai_max_seconds_per_pair: 90,
      ai_max_image_side: 1024,
      ai_max_matches: 2000,
    },
  },
  matchanything_experimental: {
    enabled: true,
    policy: 'diagnostic_only',
    device: 'auto',
    matchers: ['matchanything'],
    payload: {
      ai_max_pairs_per_image: 1,
      ai_max_seconds_per_pair: 90,
      ai_max_image_side: 768,
      ai_max_matches: 2000,
    },
  },
};

function selectedAiPreset() {
  return AI_PRESET_CONFIGS[$('#ai-preset')?.value || 'off'] || AI_PRESET_CONFIGS.off;
}

function setAiMatcherSelection(matchers) {
  const selected = new Set(matchers);
  if ($('#ai-matcher-lightglue')) {
    $('#ai-matcher-lightglue').checked = selected.has('lightglue');
  }
  if ($('#ai-matcher-efficientloftr')) {
    $('#ai-matcher-efficientloftr').checked = selected.has('efficientloftr');
  }
  if ($('#ai-matcher-matchanything')) {
    $('#ai-matcher-matchanything').checked = selected.has('matchanything');
  }
}

function applyAiPreset() {
  const preset = selectedAiPreset();
  if ($('#ai-enabled')) $('#ai-enabled').value = preset.enabled ? 'true' : 'false';
  if ($('#ai-policy')) $('#ai-policy').value = preset.policy;
  if ($('#ai-device')) $('#ai-device').value = preset.device;
  setAiMatcherSelection(preset.matchers);
  updateAiOptionsState();
}

function confirmRiskyAiPolicyChange() {
  const policySelect = $('#ai-policy');
  if (!policySelect || policySelect.value !== 'failed_candidates_only') return;
  const confirmed = window.confirm(
    'failed_candidates_only permite que IA tente recuperar candidatos falhos. ' +
    'O COG final ainda exige StrongGeometricVerifier. Prosseguir?'
  );
  if (!confirmed) policySelect.value = 'diagnostic_only';
}

function aiConfigPayload() {
  const enabled = $('#ai-enabled')?.value === 'true';
  if (!enabled) return {};
  const preset = selectedAiPreset();
  const matchers = [];
  if ($('#ai-matcher-lightglue')?.checked) matchers.push('lightglue');
  if ($('#ai-matcher-efficientloftr')?.checked) matchers.push('efficientloftr');
  if ($('#ai-matcher-matchanything')?.checked) matchers.push('matchanything');
  return {
    ...preset.payload,
    ai_enabled: true,
    ai_policy: $('#ai-policy')?.value || 'diagnostic_only',
    ai_matchers: matchers.length ? matchers : ['lightglue'],
    ai_device: $('#ai-device')?.value || 'auto',
    lightglue_extractor: $('#lightglue-extractor')?.value || 'superpoint',
    lightglue_max_keypoints: 2048,
    lightglue_filter_threshold: 0.1,
    lightglue_allow_download: Boolean($('#lightglue-allow-download')?.checked),
    efficientloftr_weights_path: $('#efficientloftr-weights-path')?.value?.trim() || 'models/efficientloftr/eloftr_outdoor.ckpt',
    matchanything_weights_path: $('#matchanything-weights-path')?.value?.trim() || 'models/matchanything_eloftr/model.safetensors',
    efficientloftr_max_image_side: 1280,
    efficientloftr_max_matches: 3000,
    efficientloftr_confidence_threshold: 0.2,
    efficientloftr_spatial_nms_px: 12,
    matchanything_experimental: true,
    matchanything_allow_auto_accept: false,
  };
}

function currentAiStatusConfig() {
  const config = aiConfigPayload();
  const advanced = advancedConfigPayload();
  return {
    ...config,
    ...advanced,
    lightglue_allow_download: Object.prototype.hasOwnProperty.call(advanced, 'lightglue_allow_download')
      ? Boolean(advanced.lightglue_allow_download)
      : Boolean(config.lightglue_allow_download),
  };
}

function appendAiStatusLine(container, item) {
  const row = document.createElement('div');
  row.className = `ai-status-row ${item.available ? 'available' : 'unavailable'}`;

  const title = document.createElement('strong');
  title.textContent = item.available ? `${item.name}: disponível` : `${item.name}: indisponível`;
  row.appendChild(title);

  const details = document.createElement('p');
  const missing = Array.isArray(item.missing_modules) && item.missing_modules.length
    ? ` Módulos faltando: ${item.missing_modules.join(', ')}.`
    : '';
  const required = Array.isArray(item.required_modules) && item.required_modules.length
    ? ` Requer: ${item.required_modules.join(', ')}.`
    : '';
  const pathStatus = item.model_path
    ? ` Pesos: ${item.model_path} (${item.model_path_exists ? 'encontrado' : 'não encontrado'}).`
    : ' Pesos: não exigidos ou não informados.';
  details.textContent = `${item.note || 'Sem observação.'}${missing}${required}${pathStatus}`;
  row.appendChild(details);

  container.appendChild(row);
}

function renderAiStatus(payload) {
  const panel = $('#ai-status-panel');
  const summary = $('#ai-status-summary');
  if (!panel || !summary) return;
  panel.replaceChildren();
  panel.classList.remove('hidden');

  const runtime = document.createElement('p');
  runtime.className = 'muted small';
  const device = payload.device_name || (payload.cuda_available ? 'CUDA disponível' : 'CPU');
  runtime.textContent = `Runtime: torch ${payload.torch_version || 'não instalado'}; device: ${device}.`;
  panel.appendChild(runtime);

  const matchers = Array.isArray(payload.matchers) ? payload.matchers : [];
  const visibleMatchers = matchers.filter((item) => item.name !== 'fake_ai');
  for (const item of visibleMatchers) appendAiStatusLine(panel, item);

  const available = visibleMatchers.filter((item) => item.available).map((item) => item.name);
  summary.textContent = available.length
    ? `Disponíveis: ${available.join(', ')}.`
    : 'Nenhum matcher IA real disponível com a configuração atual.';
}

async function checkAiStatus() {
  const button = $('#check-ai-status');
  const originalText = button?.textContent || 'Verificar IA';
  if (button) {
    button.disabled = true;
    button.textContent = 'Verificando IA...';
  }
  try {
    const response = await fetch('/api/v1/ai-matching/status', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ config: currentAiStatusConfig() }),
    });
    if (!response.ok) throw new Error(await responseDetail(response));
    renderAiStatus(await response.json());
    message('Disponibilidade IA verificada.');
  } finally {
    if (button) {
      button.disabled = false;
      button.textContent = originalText;
    }
  }
}

function updateAiOptionsState() {
  const enabled = $('#ai-enabled')?.value === 'true';

  const controls = [
    '#ai-policy',
    '#ai-device',
    '#ai-matcher-lightglue',
    '#ai-matcher-efficientloftr',
    '#ai-matcher-matchanything',
    '#lightglue-extractor',
  ];

  for (const selector of controls) {
    const element = $(selector);
    if (element) element.disabled = !enabled;
  }

  $('#ai-options-panel')?.classList.toggle('is-disabled', !enabled);

  if (enabled) {
    const anyChecked = [
        '#ai-matcher-lightglue',
      '#ai-matcher-efficientloftr',
      '#ai-matcher-matchanything',
    ].some((selector) => Boolean($(selector)?.checked));

    if (!anyChecked && $('#ai-matcher-lightglue')) {
      $('#ai-matcher-lightglue').checked = true;
    }

    if ($('#ai-policy')?.value === 'off') {
      $('#ai-policy').value = 'diagnostic_only';
    }
  }
}

function advancedConfigPayload() {
  const textarea = $('#advanced-config-json');
  const raw = textarea?.value?.trim() || '';
  if (!raw) return {};
  try {
    const payload = JSON.parse(raw);
    if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
      throw new Error('Configuração avançada deve ser um objeto JSON.');
    }
    return payload;
  } catch (error) {
    throw new Error(`JSON de configuração avançada inválido: ${error.message}`);
  }
}

async function uploadSelectedImagesOnly() {
  const files = Array.from($('#image-input').files ?? []);
  if (!files.length) throw new Error('Selecione uma ou mais imagens antes de enviar.');
  const button = $('#upload-images');
  if (button) {
    button.disabled = true;
    button.textContent = 'Enviando imagens...';
  }
  try {
    state.uploads = await uploadFiles(files);
    renderUploads();
    updateSearchActionState();
    message(`${state.uploads.length} imagem(ns) enviada(s). As buscas de candidatos e consensos podem usar esses uploads sem criar job.`);
  } finally {
    if (button) {
      button.disabled = false;
      button.textContent = 'Enviar imagens sem criar job';
    }
  }
}

async function createJob(event) {
  event.preventDefault();
  if (state.jobControlsLocked) {
    message('Já existe job em processamento. Cancele ou aguarde terminar antes de criar outro.');
    return;
  }
  try {
    message('Preparando upload e criando job...');
    if (!confirmWmsReferenceBeforeJob()) return;
    const files = Array.from($('#image-input').files ?? []);
    if (files.length > 0 && state.uploads.length === 0) {
      state.uploads = await uploadFiles(files);
      renderUploads();
    }
    validateBeforeJob();
    lockMapToAoiForFinalProcessing();
    setUiBusy(true, 'Mapa fixado em escala aproximada 1:60.000; criando job com a área interna do polígono AOI...');
    setJobControlsLocked(true);
    const finalReference = selectedReference();
    const usesFinalMbtiles = finalReference.source_id === 'local_mbtiles' || finalReference.kind === 'mbtiles';
    const config = {
      mode: modeValue(),
      ui: 'operational-ui',
      image_count: state.uploads.length,
      accepted_reference_terms: $('#reference-terms').checked,
      aoi_source: 'drawn_polygon',
      aoi_calculation_crs: 'EPSG:3857',
      aoi_area_km2_epsg3857: aoiAreaKm2(),
      aoi_web_mercator: state.aoi,
      aoi_geographic: state.aoi?.geometry_epsg4326 ?? null,
      final_reference_mode: usesFinalMbtiles ? 'local_mbtiles' : 'online_or_custom_source',
      final_reference_kind_reviewed_by_ui: finalReferenceKindForReview(),
      final_reference_wms_confirmed_by_user: finalReference.kind === 'wms',
      final_map_scale_denominator: FINAL_SCALE_DENOMINATOR,
      final_reference_zoom_locked: true,
      final_reference_zoom_source: 'ui_final_reference_zoom',
      candidate_zoom: finalReferenceZoom(),
      max_tiles: Number($('#location-index-max-tiles')?.value || 64),
      ...aiConfigPayload(),
      ...advancedConfigPayload(),
    };
    applySprint21ModeDefaults(config);
    if (usesFinalMbtiles) {
      config.mbtiles_name = finalReference.mbtiles_name;
      config.reference_mbtiles = finalReference.mbtiles_name;
    }
    if (state.autoAoiApplied && state.autoAoiPreview) {
      config.auto_aoi = {
        enabled: true,
        mode: state.autoAoiPreview.mode,
        policy: state.autoAoiPreview.policy,
        summary: state.autoAoiPreview.summary,
        decisions: state.autoAoiPreview.decisions,
        preview_job_id: state.autoAoiPreview.job_id,
        preview_artifacts: state.autoAoiPreview.artifacts || [],
        fallback: {
          enabled: true,
          max_levels: 1,
          only_if_near_miss: true,
          levels: [
            { name: 'auto_aoi_30', source: 'selected', buffer_percent: 0.30 },
          ],
        },
        note: 'Worker usa AOI operacional por imagem e registra fallbacks auditáveis.',
      };
    }
    const payload = {
      idempotency_key: `ui-${Date.now()}`,
      images: state.uploads.map((upload) => upload.asset_uri),
      reference: finalReference,
      aoi: state.aoi,
      config,
    };
    const response = await fetch('/api/v1/georeferencing/jobs', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
    if (!response.ok) throw new Error(`Falha ao criar job: ${await responseDetail(response)}`);
    const job = await response.json();
    state.activeJobId = job.job_id;
    setJobControlsLocked(true);
    message('Job criado com sucesso. O botão Criar job ficará bloqueado até finalizar ou cancelar.');
    addJobCard(job);
    try {
      await loadJob(job.job_id);
    } catch (error) {
      message('Job criado com sucesso.');
    }
  } catch (error) {
    if (!state.activeJobId) {
      setJobControlsLocked(false);
      state.finalScaleLockActive = false;
    }
    message(error instanceof Error ? error.message : 'Erro inesperado.');
  } finally {
    document.body.classList.remove('is-busy');
    $('#fit-brazil').disabled = state.jobControlsLocked;
    setMapInteractionsLocked(state.jobControlsLocked);
    enforceFinalScaleLock();
    ensureMapLayerHealth();
  }
}

function addJobCard(job) {
  const jobs = $('#jobs');
  const card = document.createElement('article');
  card.className = 'job-card';
  card.dataset.jobId = job.job_id;
  card.innerHTML = `<strong>${job.job_id}</strong><br><span>Status: ${job.status}</span><br><button type="button">Visualizar resultado</button>`;
  card.querySelector('button').addEventListener('click', () => loadJob(job.job_id));
  jobs.prepend(card);
}


function renderJobProgress(job) {
  const card = $('#job-progress-card');
  if (!card) return;
  const progress = job.result_payload?.progress;
  const perImage = job.result_payload?.per_image_results ?? [];
  if (!progress && (!Array.isArray(perImage) || perImage.length === 0)) {
    card.classList.add('hidden');
    return;
  }
  card.classList.remove('hidden');
  const total = Number(progress?.total_images ?? perImage.length ?? 0);
  const current = Number(progress?.current_image_index ?? total ?? 0);
  const percent = Number(progress?.percent_complete ?? (total > 0 ? (current / total) * 100 : 0));
  $('#job-progress').value = Math.max(0, Math.min(100, percent));
  $('#job-progress-percent').textContent = `${Math.max(0, Math.min(100, percent)).toFixed(1)}%`;
  const phase = progress?.phase ?? job.status;
  $('#job-progress-title').textContent = job.status === 'running'
    ? `Georreferenciamento em andamento — ${phase}`
    : `Georreferenciamento ${job.status}`;
  const successes = Array.isArray(perImage) ? perImage.filter((item) => item.status === 'succeeded').length : 0;
  const failures = Array.isArray(perImage) ? perImage.filter((item) => item.status === 'failed').length : 0;
  const sub = progress?.attempt_index
    ? ` · tentativa ${progress.attempt_index}/${progress.estimated_attempts_total ?? '?'} · ` +
      `candidato ${progress.candidate_index ?? '?'}/${progress.candidates_total ?? '?'} · ` +
      `${progress.reference_context ?? 'contexto ?'} · ${progress.preprocess_mode ?? 'preprocess ?'}`
    : '';
  $('#job-progress-detail').textContent = total > 0
    ? `Imagem ${Math.min(current, total)}/${total}. Atual: ${progress?.current_asset_uri ?? 'não informado'}${sub}. Sucessos: ${successes}. Falhas: ${failures}.`
    : 'Aguardando atualização de progresso do worker.';
  renderPerImageStatuses(perImage);
}

function renderPerImageStatuses(perImage) {
  if (!Array.isArray(perImage) || perImage.length === 0 || state.uploads.length === 0) return;
  const panel = $('#image-status-list');
  panel.innerHTML = '<table><thead><tr><th>#</th><th>Imagem</th><th>Status</th><th>Diagnóstico</th></tr></thead><tbody></tbody></table>';
  const tbody = panel.querySelector('tbody');
  for (const [index, upload] of state.uploads.entries()) {
    const result = perImage.find((item) => Number(item.image_index) === index + 1);
    const status = result?.status ?? 'em processamento/pendente';
    const hint = result?.diagnostic_hint ?? result?.reason ?? '';
    const tr = document.createElement('tr');
    tr.innerHTML = `<td>${index + 1}</td><td>${upload.filename}</td><td>${status}</td><td>${hint}</td>`;
    tbody.appendChild(tr);
  }
}

function startJobPolling(jobId) {
  if (state.jobProgressTimer) window.clearInterval(state.jobProgressTimer);
  state.jobProgressTimer = window.setInterval(() => {
    loadJob(jobId).catch((error) => { ensureMapLayerHealth(); message(error instanceof Error ? error.message : 'Erro ao atualizar job.'); });
  }, 1500);
}

function stopJobPolling() {
  if (state.jobProgressTimer) window.clearInterval(state.jobProgressTimer);
  state.jobProgressTimer = null;
}

function recoveryAvailableForJob(job) {
  const images = Array.isArray(job.request_payload?.images) ? job.request_payload.images : [];
  if (images.length <= 1) return false;
  if (!['failed', 'succeeded'].includes(job.status)) return false;
  const result = job.result_payload || {};
  const perImage = Array.isArray(result.per_image_results) ? result.per_image_results : [];
  const successCount = perImage.length
    ? perImage.filter((item) => item.status === 'succeeded').length
    : Number(result.success_count || 0);
  const failureCount = perImage.length
    ? perImage.filter((item) => item.status === 'failed').length
    : Number(result.failure_count || 0);
  return successCount > 0 && failureCount > 0;
}


function clearJobsList() {
  stopJobPolling();
  state.activeJobId = null;
  const jobs = $('#jobs');
  if (jobs) jobs.innerHTML = '';
  const result = $('#result');
  const resultEmpty = $('#result-empty');
  if (result) result.classList.add('hidden');
  if (resultEmpty) resultEmpty.classList.remove('hidden');
  const artifactList = $('#artifact-list');
  if (artifactList) artifactList.innerHTML = '';
  const zipLink = $('#download-all-artifacts');
  if (zipLink) {
    zipLink.classList.add('hidden');
    zipLink.removeAttribute('href');
  }
  const statusList = $('#image-status-list');
  if (statusList) statusList.textContent = state.uploads.length
    ? `${state.uploads.length} imagem(ns) enviada(s), sem jobs ativos na lista.`
    : 'Nenhuma imagem enviada.';
  setJobControlsLocked(false);
  state.finalScaleLockActive = false;
  ensureMapLayerHealth();
  message('Lista de lotes e jobs limpa na UI. Os registros no backend não foram apagados.');
}

async function clearRuntimeData() {
  const confirmed = window.confirm(
    'Remover uploads, artefatos e índices visuais temporários do servidor? '
    + 'MBTiles, jobs, índices visuais e GPKGs prévios serão preservados.'
  );
  if (!confirmed) return;
  const button = $('#clear-runtime-data');
  if (button) button.disabled = true;
  try {
    const response = await fetch('/api/v1/runtime/cleanup', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ uploads: true, artifacts: true, reference_indexes: false }),
    });
    if (!response.ok) throw new Error(await responseDetail(response));
    const payload = await response.json();
    state.uploads = [];
    state.referenceIndexId = null;
    state.referenceIndexIsReal = false;
    state.locationSearchArtifacts = [];
    state.activeLocationSearchJobId = null;
    renderUploadsPending([]);
    renderIndexArtifacts(null, []);
    renderLocationSearchArtifacts(null, []);
    renderCandidates([]);
    updateSearchActionState();
    message(
      `Limpeza concluída: ${payload.removed_files} arquivo(s), `
      + `${formatBytes(payload.removed_bytes)} removidos.`
    );
    $('#search-status').textContent =
      'Uploads, artefatos e índices visuais temporários foram removidos. '
      + 'MBTiles e GPKGs prévios foram preservados.';
  } finally {
    if (button) button.disabled = false;
  }
}

async function loadJob(jobId) {
  state.activeJobId = jobId;
  const response = await fetch(`/api/v1/jobs/${jobId}`);
  if (!response.ok) throw new Error(await responseDetail(response));
  const job = await response.json();
  $('#result-empty').classList.add('hidden');
  $('#result').classList.remove('hidden');
  $('#result-job-id').textContent = job.job_id;
  $('#result-status').textContent = job.status;
  const zipLink = $('#download-all-artifacts');
  if (zipLink) {
    zipLink.href = `/api/v1/jobs/${job.job_id}/artifacts.zip`;
    zipLink.classList.remove('hidden');
  }
  $('#review-warning').classList.toggle('hidden', job.status !== 'needs_review');
  renderJobProgress(job);
  if (['queued', 'running', 'cancel_requested'].includes(job.status)) {
    state.finalScaleLockActive = true;
    setJobControlsLocked(true);
    enforceFinalScaleLock();
    startJobPolling(job.job_id);
  } else {
    stopJobPolling();
    setJobControlsLocked(false);
    state.finalScaleLockActive = false;
    ensureMapLayerHealth();
  }
  const canRecover = recoveryAvailableForJob(job);
  $('#recover-failures').classList.toggle('hidden', !canRecover);
  $('#recover-unavailable').classList.toggle('hidden', canRecover);

  await loadArtifacts(jobId);
}

async function loadArtifacts(jobId) {
  const list = $('#artifact-list');
  list.innerHTML = '';
  const response = await fetch(`/api/v1/jobs/${jobId}/artifacts`);
  if (!response.ok) {
    const item = document.createElement('li');
    item.textContent = 'Artefatos ainda indisponíveis.';
    list.appendChild(item);
    return;
  }
  const payload = await response.json();
  const zipLink = $('#download-all-artifacts');
  if (zipLink) zipLink.classList.toggle('hidden', !payload.artifacts || payload.artifacts.length === 0);
  if (!payload.artifacts || payload.artifacts.length === 0) {
    const item = document.createElement('li');
    item.textContent = 'Nenhum artefato registrado até o momento.';
    list.appendChild(item);
    return;
  }
  for (const artifact of payload.artifacts) {
    const item = document.createElement('li');
    const link = document.createElement('a');
    link.href = `/api/v1/jobs/${jobId}/artifacts/${encodeURIComponent(artifact.name)}`;
    link.textContent = `${artifact.name} (${Math.round(artifact.size_bytes / 1024)} KB)`;
    item.appendChild(link);
    list.appendChild(item);
  }
}

async function cacheMbtiles() {
  const source = selectedSource();
  if (!source) throw new Error('Selecione uma fonte para cache MBTiles.');
  if (source.kind === 'mbtiles') throw new Error('MBTiles local já é cache; selecione Google/Bing/XYZ/WMS para baixar novo MBTiles.');
  if (!state.aoi) throw new Error('Desenhe uma AOI antes de gerar o MBTiles.');
  if (source.requires_terms_acceptance && !$('#reference-terms').checked) {
    throw new Error('Aceite a responsabilidade de uso/licença antes de gerar MBTiles.');
  }
  const template = source.id.startsWith('custom_')
    ? $('#custom-reference-url').value.trim()
    : source.url_template;
  if (!template) throw new Error('A fonte selecionada não possui URL template.');
  const mbtilesName = $('#mbtiles-name').value || `referencia-${Date.now()}.mbtiles`;
  const response = await fetch('/api/v1/tile-cache/jobs', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      source_id: source.id,
      accepted_terms: $('#reference-terms').checked,
      bounds: boundsFromAoi(),
      min_zoom: Number($('#tile-cache-min-zoom').value || 13),
      max_zoom: Number($('#tile-cache-max-zoom').value || 13),
      mbtiles_name: mbtilesName,
      url_template: template,
      kind: source.kind,
      provider: source.provider,
      max_tiles: Number($('#location-index-max-tiles').value || 10000),
      max_mb: Number($('#tile-cache-max-mb')?.value || 4096),
      retries: 2,
      retry_until_complete: true,
      rate_limit_per_second: 2,
      run_async: true,
    }),
  });
  if (!response.ok) throw new Error(await responseDetail(response));
  const progress = await response.json();
  state.activeMbtilesName = mbtilesName;
  state.activeTileCacheJobId = progress.job_id;
  setSearchControlsLocked(true);
  renderTileCacheProgress(progress);
  startTileCachePolling(progress.job_id, mbtilesName);
  $('#search-status').textContent =
    `Download/retomada do MBTiles ${mbtilesName} iniciado. ` +
    'A barra de progresso será atualizada automaticamente; use “Atualizar MBTiles” apenas para recarregar a lista de arquivos locais.';
}

async function cancelMbtilesDownload() {
  const jobId = state.activeTileCacheJobId;
  const mbtilesName = state.activeMbtilesName || $('#mbtiles-name')?.value;
  if (!jobId || !mbtilesName) throw new Error('Nenhum download MBTiles em andamento para cancelar.');
  const params = new URLSearchParams({ mbtiles_name: mbtilesName });
  const response = await fetch(`/api/v1/tile-cache/jobs/${jobId}/cancel?${params.toString()}`, { method: 'POST' });
  if (!response.ok) throw new Error(await responseDetail(response));
  const progress = await response.json();
  renderTileCacheProgress(progress);
  if (state.tileCacheProgressTimer) window.clearInterval(state.tileCacheProgressTimer);
  state.tileCacheProgressTimer = null;
  setSearchControlsLocked(false);
  $('#search-status').textContent = `Download MBTiles cancelado. O arquivo parcial ${mbtilesName} foi preservado para retomada.`;
}

async function buildIndexFromMbtiles() {
  const mbtilesName = state.activeMbtilesName || $('#existing-mbtiles')?.value || $('#mbtiles-name').value;
  if (!mbtilesName) throw new Error('Informe ou gere um MBTiles antes de indexar.');

  const buildButton = $('#build-index');
  const originalText = buildButton?.textContent || '2. Criar índice de busca visual';
  if (buildButton) {
    buildButton.disabled = true;
    buildButton.textContent = '2. Criando índice visual...';
  }
  setSearchControlsLocked(true);
  $('#search-status').textContent =
    `Criação do índice visual iniciada a partir de ${mbtilesName}. `
    + 'Esta operação pode levar alguns minutos; aguarde a confirmação antes de buscar regiões.';
  message('Criando índice de busca visual. Aguarde...');

  try {
    const response = await fetch('/api/v1/location-search/indexes/from-mbtiles', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        index_id: `ui-mbtiles-index-${Date.now()}`,
        mbtiles_name: mbtilesName,
        zoom: Number($('#tile-cache-max-zoom').value || 13),
        source_id: `mbtiles:${mbtilesName}`,
        max_patches: Number($('#location-index-max-tiles').value || 10000),
      }),
    });
    if (!response.ok) throw new Error(await responseDetail(response));
    const result = await response.json();
    state.referenceIndexId = result.index_id;
    state.referenceIndexIsReal = result.real_reference_index;
    $('#search-status').textContent =
      `Índice de busca visual ${result.index_id} pronto com ` +
      `${result.patch_count} patches 1x1/3x3/5x5. ` +
      'O índice pode ser usado para buscar candidatos por imagem e consensos por lote.';
    renderIndexArtifacts(result.index_id, result.artifacts || []);
    await loadReferenceIndexCatalog();
    const indexSelect = $('#existing-reference-index');
    if (indexSelect) indexSelect.value = result.index_id;
    updateSearchActionState();
  } catch (error) {
    $('#search-status').textContent =
      'Falha ao criar índice visual. Reduza a AOI, o limite de patches ou confira o MBTiles/zoom.';
    throw error;
  } finally {
    setSearchControlsLocked(false);
    if (buildButton) {
      buildButton.disabled = false;
      buildButton.textContent = originalText;
    }
  }
}

async function buildReferenceIndex() {
  const source = selectedSource();
  if (!source) throw new Error('Selecione uma fonte de referência para indexar.');
  if (!state.aoi) throw new Error('Desenhe uma AOI antes de preparar o índice real.');
  if (source.requires_terms_acceptance && !$('#reference-terms').checked) {
    throw new Error('Aceite a responsabilidade de uso/licença da fonte antes de indexar.');
  }
  const template = source.id.startsWith('custom_')
    ? $('#custom-reference-url').value.trim()
    : source.url_template;
  if (!template) throw new Error('A fonte selecionada não possui URL template tileada.');
  const bounds = boundsFromAoi();
  if (!bounds) throw new Error('AOI inválida para preparar índice real.');

  const payload = {
    index_id: `ui-real-index-${Date.now()}`,
    mode: 'real',
    source_id: source.id,
    kind: source.kind,
    url_template: template,
    provider: source.provider,
    accepted_terms: $('#reference-terms').checked,
    bounds,
    zoom: Number($('#tile-cache-max-zoom').value || 13),
    max_tiles: Number($('#location-index-max-tiles').value || 128),
  };
  const response = await fetch('/api/v1/location-search/indexes', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error(await responseDetail(response));
  const result = await response.json();
  state.referenceIndexId = result.index_id;
  state.referenceIndexIsReal = result.real_reference_index;
  $('#search-status').textContent =
    `Índice real ${result.index_id} pronto com ${result.patch_count} patches. ` +
    `${result.cost_estimate}. Candidatos serão visuais e ainda exigem verificação geométrica.`;
  renderIndexArtifacts(result.index_id, result.artifacts || []);
  updateSearchActionState();
}


function rankColor(rank) {
  const colors = ['#2563eb', '#16a34a', '#f97316', '#9333ea', '#dc2626', '#0891b2'];
  return colors[Math.max(0, (Number(rank) || 1) - 1) % colors.length];
}

function clearLocationSearchLayers() {
  state.candidateSource?.clear();
  state.candidatePointSource?.clear();
  state.consensusClusterSource?.clear();
  state.outlierSource?.clear();
  state.autoAoiSource?.clear();
}

function addPolygonFeature(source, extent, properties) {
  if (!source || !extent) return null;
  const feature = new ol.Feature(ol.geom.Polygon.fromExtent(extent));
  for (const [key, value] of Object.entries(properties)) feature.set(key, value);
  source.addFeature(feature);
  return feature;
}

function addPointFeature(source, extent, properties) {
  if (!source || !extent) return null;
  const center = ol.extent.getCenter(extent);
  const feature = new ol.Feature(new ol.geom.Point(center));
  for (const [key, value] of Object.entries(properties)) feature.set(key, value);
  source.addFeature(feature);
  return feature;
}

function renderLocationSearchLayers(payload) {
  clearLocationSearchLayers();
  if (!payload) return;
  const candidatesByKey = new Map();
  for (const image of payload.images || []) {
    const imageName = image.original_filename || image.image_label || image.image_id;
    for (const candidate of image.candidates || []) {
      const extent = candidateExtent3857(candidate);
      const color = rankColor(candidate.rank);
      const common = {
        candidate: candidate.patch_id,
        image_id: image.image_id,
        image_label: imageName,
        style_color: color,
        point_count: candidate.point_count ?? candidate.inliers ?? 0,
        rank: candidate.rank,
        map_tip: [
          `Candidate by image`,
          `imagem: ${imageName}`,
          `rank: ${candidate.rank}`,
          `patch: ${candidate.patch_id}`,
          `score: ${candidate.score_total ?? ''}`,
          `visual: ${candidate.score_visual ?? ''}`,
          `pontos: ${candidate.point_count ?? candidate.inliers ?? 0}`,
        ].join('\n'),
      };
      candidatesByKey.set(`${image.image_id}|${candidate.rank}`, { candidate, extent, common });
      addPolygonFeature(state.candidateSource, extent, common);
      addPointFeature(state.candidatePointSource, extent, {
        ...common,
        map_tip: [`Candidate point`, `imagem: ${imageName}`, `rank: ${candidate.rank}`, `pontos: ${candidate.point_count ?? candidate.inliers ?? 0}`].join('\n'),
      });
    }
  }
  for (const cluster of payload.clusters || []) {
    const extent = Array.isArray(cluster.bbox_epsg3857) ? cluster.bbox_epsg3857 : cluster.bbox;
    addPolygonFeature(state.consensusClusterSource, extent, {
      candidate: cluster.cluster_id,
      style_color: colorForImage(cluster.cluster_id),
      point_count: cluster.point_count ?? cluster.supporting_image_count ?? 0,
      map_tip: [`Consensus cluster`, `cluster: ${cluster.cluster_id}`, `mean_score: ${cluster.mean_score}`, `suporte: ${cluster.supporting_image_count}`, `pontos: ${cluster.point_count ?? cluster.supporting_image_count ?? 0}`].join('\n'),
    });
  }
  for (const outlier of payload.outliers || []) {
    const item = candidatesByKey.get(`${outlier.image_id}|${outlier.candidate_rank}`);
    if (!item) continue;
    addPolygonFeature(state.outlierSource, item.extent, {
      ...item.common,
      style_color: '#ef4444',
      map_tip: [`Outlier`, `rank: ${outlier.candidate_rank}`, `imagem: ${item.common.image_label || outlier.image_id}`, `motivo: ${outlier.reason || ''}`].join('\n'),
    });
  }
  $('#location-layer-controls')?.classList.remove('hidden');
  updateLocationLayerVisibility();
}

function updateLocationLayerVisibility() {
  state.locationLayers?.candidatePolygons?.setVisible(Boolean($('#toggle-candidate-polygons')?.checked));
  state.locationLayers?.candidatePoints?.setVisible(Boolean($('#toggle-candidate-points')?.checked));
  state.locationLayers?.consensusClusters?.setVisible(Boolean($('#toggle-consensus-clusters')?.checked));
  state.locationLayers?.outliers?.setVisible(Boolean($('#toggle-outliers')?.checked));
  state.locationLayers?.autoAois?.setVisible(Boolean($('#toggle-auto-aois')?.checked));
}


function updateAutoAoiActionState() {
  const hasStep4 = Boolean(state.activeLocationSearchStep4JobId);
  const locked = state.searchControlsLocked;
  for (const button of [$('#open-auto-aoi-panel'), $('#run-auto-aoi-preview')].filter(Boolean)) {
    button.disabled = locked || !hasStep4;
    button.title = hasStep4
      ? 'Gera AOIs operacionais por imagem a partir de candidatos do lote e consensos por cluster.'
      : 'Rode primeiro a busca do lote com consenso espacial.';
  }
}

function openAutoAoiPanel() {
  if (!state.activeLocationSearchStep4JobId) {
    message('Rode primeiro a busca do lote com consenso espacial.');
    return;
  }
  $('#auto-aoi-control-panel')?.classList.remove('hidden');
  updateAutoAoiActionState();
  message('Painel de AOIs por imagem/cluster aberto. Ajuste a política e gere a prévia.');
}

function autoAoiPolicyPayload() {
  const bufferPercentInput = Number($('#auto-aoi-buffer-percent')?.value || 15);
  const minBufferM = Number($('#auto-aoi-min-buffer-m')?.value || 300);
  const payload = {
    mode: $('#auto-aoi-mode')?.value || 'balanced',
    buffer_percent: Math.max(0, bufferPercentInput) / 100,
    min_buffer_m: Math.max(0, minBufferM),
    clamp_to_original_aoi: Boolean($('#auto-aoi-clamp-original')?.checked),
    prefer_consensus_candidate: Boolean($('#auto-aoi-prefer-consensus')?.checked),
    fallback_to_original_aoi: Boolean($('#auto-aoi-fallback-original')?.checked),
    export_artifacts: true,
    artifact_formats: ['geojson', 'gpkg'],
  };
  const originalAoi = boundsFromAoi();
  if (originalAoi) payload.original_aoi = originalAoi;
  return payload;
}

function confidenceLabel(confidence) {
  if (confidence === 'high') return 'alta';
  if (confidence === 'medium') return 'média';
  if (confidence === 'low') return 'baixa';
  if (confidence === 'fallback') return 'fallback';
  return confidence || '-';
}

function strategyLabel(strategy) {
  const labels = {
    rank1_strong: 'rank1 + buffer',
    consensus_candidate: 'candidato do consenso',
    topk_union: 'união top-k',
    original_aoi_fallback: 'AOI original',
    rejected_empty_geometry: 'AOI original',
    rejected_low_score: 'AOI original',
    rejected_large_union: 'AOI original',
  };
  return labels[strategy] || strategy || '-';
}

function formatNumber(value, digits = 2) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '-';
  return Number(value).toLocaleString('pt-BR', { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

function autoAoiExtent3857(decision) {
  const bounds = decision?.bounds;
  if (!bounds) return null;
  const extent = [Number(bounds.minx), Number(bounds.miny), Number(bounds.maxx), Number(bounds.maxy)];
  if (extent.some((value) => Number.isNaN(value))) return null;
  const crs = bounds.crs || 'EPSG:3857';
  return crs === 'EPSG:3857' ? extent : ol.proj.transformExtent(extent, crs, 'EPSG:3857');
}

function autoAoiTooltip(decision) {
  const policy = state.autoAoiPreview?.policy || {};
  const bufferPct = policy.buffer_percent !== undefined ? `${formatNumber(Number(policy.buffer_percent) * 100, 0)}%` : '-';
  const minBuffer = policy.min_buffer_m !== undefined ? `${formatNumber(policy.min_buffer_m, 0)} m` : '-';
  return [
    'AOI automatizada por imagem',
    `Imagem: ${decision.filename || decision.image_id || decision.asset_uri}`,
    `Estratégia: ${decision.strategy}`,
    `Confiança: ${confidenceLabel(decision.confidence)}`,
    `Score visual: ${formatNumber(decision.score_visual)}`,
    `Score total: ${formatNumber(decision.score_total)}`,
    `Gap rank1-rank2: ${formatNumber(decision.rank_gap)}`,
    `Cluster: ${decision.cluster_id || '-'}`,
    `Buffer: ${bufferPct}, mínimo ${minBuffer}`,
    `Status: ${decision.selected ? 'selecionada' : 'não selecionada'}`,
    `Motivo: ${decision.reason || '-'}`,
  ].join('\n');
}

function renderAutoAoiLayer(decisions) {
  state.autoAoiSource?.clear();
  if (!state.autoAoiSource || !Array.isArray(decisions)) return;
  for (const decision of decisions) {
    const extent = autoAoiExtent3857(decision);
    if (!extent) continue;
    addPolygonFeature(state.autoAoiSource, extent, {
      auto_aoi: true,
      image_id: decision.image_id,
      image_label: decision.filename || decision.image_id || decision.asset_uri,
      strategy: decision.strategy,
      confidence: decision.confidence,
      selected: decision.selected,
      map_tip: autoAoiTooltip(decision),
    });
  }
  $('#location-layer-controls')?.classList.remove('hidden');
  const toggle = $('#toggle-auto-aois');
  if (toggle) toggle.checked = true;
  updateLocationLayerVisibility();
}

function renderAutoAoiArtifacts(jobId, artifacts) {
  const list = $('#auto-aoi-artifact-list');
  const box = $('#auto-aoi-artifacts');
  const gpkg = $('#download-auto-aoi-gpkg');
  if (!list || !box) return;
  list.innerHTML = '';
  const names = artifacts || [];
  if (!jobId || !names.length) {
    box.classList.add('hidden');
    if (gpkg) gpkg.classList.add('hidden');
    return;
  }
  box.classList.remove('hidden');
  let gpkgName = null;
  for (const artifact of names) {
    const name = String(artifact).split(/[\\/]/).pop();
    if (!name) continue;
    if (name.toLowerCase().endsWith('.gpkg')) gpkgName = name;
    const item = document.createElement('li');
    const link = document.createElement('a');
    link.href = `/api/v1/location-search/batch-jobs/${encodeURIComponent(jobId)}/artifacts/${encodeURIComponent(name)}`;
    link.textContent = name;
    item.appendChild(link);
    list.appendChild(item);
  }
  if (gpkg && gpkgName) {
    gpkg.href = `/api/v1/location-search/batch-jobs/${encodeURIComponent(jobId)}/artifacts/${encodeURIComponent(gpkgName)}`;
    gpkg.classList.remove('hidden');
  } else if (gpkg) {
    gpkg.classList.add('hidden');
  }
}

function renderAutoAoiPreview(payload) {
  state.autoAoiPreview = payload;
  state.autoAoiApplied = false;
  const summary = payload.summary || {};
  const decisions = payload.decisions || [];
  const clusterCount = Number(summary.consensus_cluster_count ?? 0);
  const multiClusterText = summary.multiple_consensus_clusters
    ? '; múltiplos consensos espaciais detectados'
    : '';
  $('#auto-aoi-summary').textContent =
    `${summary.image_count ?? decisions.length} imagem(ns) analisada(s); ` +
    `${summary.auto_aoi_count ?? 0} AOI(s) individualizada(s); ` +
    `${summary.fallback_original_count ?? 0} fallback(s) para AOI original; ` +
    `${clusterCount} cluster(s) de consenso usados${multiClusterText}; ` +
    `${summary.high_confidence_count ?? 0} alta confiança; ` +
    `${summary.medium_confidence_count ?? 0} média; ` +
    `${summary.low_confidence_count ?? 0} baixa.`;

  const warning = $('#auto-aoi-warning');
  const fallbackCount = Number(summary.fallback_original_count ?? summary.fallback_count ?? 0);
  if (warning) {
    warning.classList.toggle('hidden', fallbackCount === 0);
    warning.textContent = fallbackCount === 0
      ? ''
      : `${fallbackCount} imagem(ns) usarão fallback para a AOI original. A prévia é uma hipótese operacional; a validação geométrica final continua obrigatória.`;
  }

  const tbody = $('#auto-aoi-decision-table-body');
  if (tbody) {
    tbody.innerHTML = '';
    for (const decision of decisions) {
      const row = document.createElement('tr');
      row.innerHTML = [
        `<td>${decision.filename || decision.image_id || decision.asset_uri || '-'}</td>`,
        `<td>${strategyLabel(decision.strategy)}</td>`,
        `<td>${confidenceLabel(decision.confidence)}</td>`,
        `<td>${formatNumber(decision.score_total)}</td>`,
        `<td>${formatNumber(decision.rank_gap)}</td>`,
        `<td>${decision.cluster_id || '-'}</td>`,
        `<td>${decision.confidence === 'fallback' ? 'fallback' : decision.selected ? 'OK' : 'não selecionada'}</td>`,
      ].join('');
      row.title = decision.reason || '';
      tbody.appendChild(row);
    }
  }

  $('#auto-aoi-preview-panel')?.classList.remove('hidden');
  $('#apply-auto-aoi-preview')?.removeAttribute('disabled');
  $('#auto-aoi-apply-status').textContent = 'Prévia gerada, ainda não aplicada ao próximo job.';
  renderAutoAoiLayer(decisions);
  renderAutoAoiArtifacts(payload.job_id, payload.artifacts || []);
  message('Prévia de AOIs por imagem/cluster gerada. Revise tabela/mapa e clique em “Aplicar AOIs ao job” para anexar ao payload do próximo job.');
}

function clearAutoAoiPreview(showMessage) {
  state.autoAoiPreview = null;
  state.autoAoiApplied = false;
  state.autoAoiSource?.clear();
  $('#auto-aoi-preview-panel')?.classList.add('hidden');
  $('#auto-aoi-summary').textContent = 'Nenhuma prévia gerada.';
  $('#auto-aoi-decision-table-body') && ($('#auto-aoi-decision-table-body').innerHTML = '');
  $('#apply-auto-aoi-preview')?.setAttribute('disabled', 'disabled');
  $('#auto-aoi-apply-status').textContent = 'Nenhuma AOI automatizada aplicada ao próximo job.';
  renderAutoAoiArtifacts(null, []);
  if (showMessage) message('Prévia de AOI por imagem/cluster descartada.');
}

async function generateAutoAoiPreview() {
  const jobId = state.activeLocationSearchStep4JobId;
  if (!jobId) throw new Error('Rode primeiro a busca do lote com consenso espacial.');
  const button = $('#run-auto-aoi-preview');
  const originalText = button?.textContent || 'Gerar prévia de AOIs por imagem/cluster';
  if (button) {
    button.disabled = true;
    button.textContent = 'Gerando prévia de AOIs...';
  }
  try {
    const response = await fetch(`/api/v1/location-search/batch-jobs/${encodeURIComponent(jobId)}/auto-aois/preview`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(autoAoiPolicyPayload()),
    });
    if (!response.ok) throw new Error(await responseDetail(response));
    const payload = await response.json();
    renderAutoAoiPreview(payload);
  } finally {
    if (button) {
      button.textContent = originalText;
    }
    updateAutoAoiActionState();
  }
}

function applyAutoAoiPreviewToJob() {
  if (!state.autoAoiPreview) {
    message('Gere a prévia de AOIs por imagem/cluster antes de aplicar ao job.');
    return;
  }
  state.autoAoiApplied = true;
  $('#auto-aoi-apply-status').textContent =
    `AOIs por imagem/cluster aplicadas ao próximo job: ${state.autoAoiPreview.decisions?.length || 0} decisão(ões).`;
  message('AOIs por imagem/cluster aplicadas ao payload do próximo job. O worker usará a AOI operacional por imagem com fallback auditável.');
}

function toggleTutorial(show) {
  $('#tutorial-panel')?.classList.toggle('hidden', !show);
  document.body.classList.toggle('tutorial-open', show);
}

async function runLocationSearch() {
  const button = $('#run-location-search');
  const originalText = button?.textContent || '3. Testar candidatos da imagem principal';
  if (button) {
    button.disabled = true;
    button.textContent = 'Buscando candidatos da imagem principal...';
  }
  try {
    if (!state.referenceIndexId) await buildIndexFromMbtiles();
    await ensureUploadsForLocationSearch();
    if (!boundsFromAoi()) {
      throw new Error('Desenhe uma AOI antes de buscar candidatos.');
    }
    const queryAsset = state.uploads[0]?.asset_uri;
    if (!queryAsset) throw new Error('Nenhuma imagem enviada para a busca.');
    const response = await fetch('/api/v1/location-search/batch-jobs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        index_id: state.referenceIndexId,
        query_asset_uris: [queryAsset],
        max_candidates_per_image: 10,
        cluster_distance_meters: 5000,
        min_images_supporting_cluster: 1,
        search_bounds: boundsFromAoi(),
        previous_gpkg_name: $('#prior-gpkg-select')?.value || null,
        previous_gpkg_mode: $('#prior-gpkg-mode')?.value || 'ignore',
      }),
    });
    if (!response.ok) throw new Error(await responseDetail(response));
    const payload = await response.json();
    const image = payload.images?.[0] || { candidates: [] };
    $('#search-status').textContent =
      `Candidatos da imagem principal prontos — ${image.candidates.length} região(ões) provável(is). ` +
      'GeoJSON e GPKG exportados para revisão. Isso não limita a busca posterior do lote e não gera COG.';
    renderLocationSearchArtifacts(payload.job_id, payload.artifacts || [], 'step3');
    renderCandidates(
      (image.candidates || []).map((candidate) => ({
        ...candidate,
        image_id: queryAsset,
        image_label: state.uploads[0]?.filename ?? queryAsset,
      }))
    );
    renderLocationSearchLayers(payload);
  } finally {
    if (button) {
      button.textContent = originalText;
    }
    updateSearchActionState();
  }
}

async function runBatchLocationSearch() {
  const button = $('#run-batch-location-search');
  const originalText = button?.textContent || '4. Buscar candidatos do lote + consensos';
  if (button) {
    button.disabled = true;
    button.textContent = 'Buscando candidatos do lote e consensos...';
  }
  try {
    if (state.uploads.filter((upload) => Boolean(upload.asset_uri)).length < 2) {
      throw new Error('Busca do lote com consenso exige pelo menos 2 imagens enviadas.');
    }
    if (!state.referenceIndexId) await buildIndexFromMbtiles();
    await ensureUploadsForLocationSearch();
    if (!boundsFromAoi()) {
      throw new Error('Desenhe uma AOI antes de buscar candidatos do lote.');
    }
    const response = await fetch('/api/v1/location-search/batch-jobs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        index_id: state.referenceIndexId,
        query_asset_uris: state.uploads.map((upload) => upload.asset_uri),
        max_candidates_per_image: 20,
        cluster_distance_meters: 5000,
        min_images_supporting_cluster: 2,
        search_bounds: boundsFromAoi(),
        previous_gpkg_name: $('#prior-gpkg-select')?.value || null,
        previous_gpkg_mode: $('#prior-gpkg-mode')?.value || 'ignore',
      }),
    });
    if (!response.ok) throw new Error(await responseDetail(response));
    const payload = await response.json();
    $('#search-status').textContent =
      `Busca do lote concluída — ${payload.images.length} imagem(ns), ` +
      `${payload.clusters.length} cluster(s) de consenso, ${payload.outliers.length} outlier(s). ` +
      'Cada imagem mantém candidatos próprios; múltiplos clusters podem gerar AOIs diferentes. Este fluxo não gera COG.';
    renderLocationSearchArtifacts(payload.job_id, payload.artifacts || [], 'step4');
    const candidates = payload.images.flatMap((image) =>
      (image.candidates || []).map((candidate) => ({
        ...candidate,
        image_id: image.image_id,
        image_label: image.original_filename || image.image_label || image.image_id,
      }))
    );
    renderCandidates(candidates);
    renderLocationSearchLayers(payload);
    clearAutoAoiPreview(false);
    updateAutoAoiActionState();
  } finally {
    if (button) {
      button.textContent = originalText;
    }
    updateSearchActionState();
  }
}

function candidateExtent(candidate) {
  const bbox3857 = candidate.bbox_epsg3857;
  if (Array.isArray(bbox3857) && bbox3857.length >= 4) {
    return { extent: bbox3857, crs: 'EPSG:3857' };
  }
  const bbox = candidate.bounds ?? candidate.bbox;
  if (Array.isArray(bbox) && bbox.length >= 4) {
    return { extent: bbox, crs: candidate.crs || 'EPSG:4326' };
  }
  return {
    extent: [
      -48.2 + candidate.rank * 0.08,
      -16.05 + candidate.rank * 0.04,
      -47.8 + candidate.rank * 0.08,
      -15.75 + candidate.rank * 0.04,
    ],
    crs: 'EPSG:4326',
  };
}

function candidateExtent3857(candidate) {
  const { extent, crs } = candidateExtent(candidate);
  return crs === 'EPSG:3857'
    ? extent
    : ol.proj.transformExtent(extent, crs, 'EPSG:3857');
}

function renderCandidates(candidates) {
  const list = $('#candidate-list');
  list.innerHTML = '';
  state.candidateSource?.clear();
  for (const candidate of candidates) {
    const imageId = candidate.image_id || candidate.image_label || 'imagem';
    const color = candidate.style_color || colorForImage(imageId);
    const item = document.createElement('li');
    const button = document.createElement('button');
    button.type = 'button';
    button.style.borderLeft = `6px solid ${color}`;
    button.title = `Imagem: ${candidate.image_label || imageId}. Polígono candidato; pontos/feições estimados: ${candidate.point_count ?? candidate.inliers ?? 0}.`;
    button.textContent =
      `#${candidate.rank} ${candidate.patch_id} — imagem ${candidate.image_label || imageId} — ` +
      `score ${candidate.score_total} visual ${candidate.score_visual} geom ${candidate.score_geom} ` +
      `pontos ${candidate.point_count ?? candidate.inliers ?? 0} (${candidate.status})`;
    button.addEventListener('click', () => useCandidateAsAoi(candidate));
    item.appendChild(button);
    list.appendChild(item);
    if (state.candidateSource) {
      const extent = candidateExtent3857(candidate);
      const feature = new ol.Feature(ol.geom.Polygon.fromExtent(extent));
      feature.set('candidate', candidate.patch_id);
      feature.set('image_id', imageId);
      feature.set('image_label', candidate.image_label || imageId);
      feature.set('style_color', color);
      feature.set('point_count', candidate.point_count ?? candidate.inliers ?? 0);
      state.candidateSource.addFeature(feature);
    }
  }
}

function useCandidateAsAoi(candidate) {
  if (!state.aoiSource) return;
  const extent = candidateExtent3857(candidate);
  state.aoiSource.clear();
  const feature = new ol.Feature(ol.geom.Polygon.fromExtent(extent));
  state.aoiSource.addFeature(feature);
  setAoiFromFeature(feature);
  state.map?.getView().fit(extent, { padding: [60, 60, 60, 60], duration: 300 });
}

async function cancelGeoreferencingJob() {
  if (!state.activeJobId) throw new Error('Nenhum job ativo para cancelar.');
  const button = $('#cancel-job');
  if (button) {
    button.disabled = true;
    button.textContent = 'Cancelando...';
  }
  try {
    const response = await fetch(`/api/v1/jobs/${state.activeJobId}/cancel`, { method: 'POST' });
    if (!response.ok) throw new Error(await responseDetail(response));
    const job = await response.json();
    message('Cancelamento solicitado. O worker interromperá na próxima verificação segura.');
    startJobPolling(job.job_id);
    await loadJob(job.job_id);
  } finally {
    if (button) button.textContent = 'Cancelar job';
  }
}

async function recoverFailures() {
  if (!state.activeJobId) return;
  const response = await fetch(`/api/v1/jobs/${state.activeJobId}/recover-failures`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ config: {} }) });
  if (!response.ok) throw new Error(await responseDetail(response));
  const job = await response.json();
  addJobCard(job);
  await loadJob(job.job_id);
  message(job.status === 'failed'
    ? 'Recuperação indisponível: não há sementes elegíveis no lote.'
    : 'Job derivado de recuperação criado.');
}

$('#image-input').addEventListener('change', () => {
  state.uploads = [];
  clearAutoAoiPreview(false);
  renderUploadsPending(Array.from($('#image-input').files ?? []));
  updateSearchActionState();
});
$('#upload-images')?.addEventListener('click', () => uploadSelectedImagesOnly().catch((error) => message(error instanceof Error ? error.message : 'Erro ao enviar imagens.')));
$('#job-form').addEventListener('submit', createJob);
$('#refresh-job').addEventListener('click', () => { if (state.activeJobId) loadJob(state.activeJobId).catch((error) => message(error.message)); });
$('#draw-aoi').addEventListener('click', enableAoiDraw);
$('#clear-aoi').addEventListener('click', clearAoi);
$('#fit-brazil').addEventListener('click', () => state.map?.getView().fit(ol.proj.transformExtent([-74, -34, -34, 6], 'EPSG:4326', 'EPSG:3857'), { padding: [20, 20, 20, 20], duration: 300 }));
$('#reference-source').addEventListener('change', updateBaseLayerForSource);
$('#custom-reference-url').addEventListener('change', updateBaseLayerForSource);
$('#final-reference-zoom')?.addEventListener('change', updateFinalScaleStatus);
$('#final-reference-zoom')?.addEventListener('input', updateFinalScaleStatus);
$('#cache-mbtiles').addEventListener('click', () => cacheMbtiles().catch((error) => { setSearchControlsLocked(false); message(error instanceof Error ? error.message : 'Erro ao gerar MBTiles.'); }));
$('#refresh-mbtiles').addEventListener('click', () => loadMbtilesCatalog().then(() => message('Lista de MBTiles atualizada.')).catch((error) => message(error instanceof Error ? error.message : 'Erro ao listar MBTiles.')));
$('#existing-mbtiles').addEventListener('change', selectExistingMbtiles);
$('#final-reference-mbtiles')?.addEventListener('change', () => selectFinalReferenceMbtiles().catch((error) => message(error instanceof Error ? error.message : 'Erro ao carregar MBTiles final no mapa.')));
$('#cancel-mbtiles')?.addEventListener('click', () => cancelMbtilesDownload().catch((error) => message(error instanceof Error ? error.message : 'Erro ao cancelar MBTiles.')));
$('#toggle-mi-grid')?.addEventListener('change', () => toggleMiGrid().catch((error) => message(error instanceof Error ? error.message : 'Erro ao carregar grade MI 100k.')));
$('#build-index').addEventListener('click', () => buildIndexFromMbtiles().catch((error) => message(error instanceof Error ? error.message : 'Erro ao indexar MBTiles.')));
$('#existing-reference-index')?.addEventListener('change', selectExistingReferenceIndex);
$('#refresh-reference-indexes')?.addEventListener('click', () => loadReferenceIndexCatalog().then(() => message('Lista de índices visuais atualizada.')).catch((error) => message(error instanceof Error ? error.message : 'Erro ao listar índices.')));
$('#run-location-search').addEventListener('click', () => runLocationSearch().catch((error) => message(error instanceof Error ? error.message : 'Erro na busca nacional.')));
$('#run-batch-location-search').addEventListener('click', () => runBatchLocationSearch().catch((error) => message(error instanceof Error ? error.message : 'Erro na busca multi-imagem.')));
$('#upload-prior-gpkg')?.addEventListener('click', () => uploadPriorGpkg().catch((error) => message(error instanceof Error ? error.message : 'Erro ao importar GPKG.')));
$('#recover-failures').addEventListener('click', () => recoverFailures().catch((error) => message(error instanceof Error ? error.message : 'Erro na recuperação.')));
$('#clear-jobs')?.addEventListener('click', clearJobsList);
$('#clear-runtime-data')?.addEventListener('click', () => clearRuntimeData().catch((error) => message(error instanceof Error ? error.message : 'Erro na limpeza do servidor.')));
$('#cancel-job')?.addEventListener('click', () => cancelGeoreferencingJob().catch((error) => message(error instanceof Error ? error.message : 'Erro ao cancelar job.')));
$('#toggle-candidate-polygons')?.addEventListener('change', updateLocationLayerVisibility);
$('#toggle-candidate-points')?.addEventListener('change', updateLocationLayerVisibility);
$('#toggle-consensus-clusters')?.addEventListener('change', updateLocationLayerVisibility);
$('#toggle-outliers')?.addEventListener('change', updateLocationLayerVisibility);
$('#toggle-auto-aois')?.addEventListener('change', updateLocationLayerVisibility);
$('#open-auto-aoi-panel')?.addEventListener('click', openAutoAoiPanel);
$('#run-auto-aoi-preview')?.addEventListener('click', () => generateAutoAoiPreview().catch((error) => message(error instanceof Error ? error.message : 'Erro ao gerar prévia de AOIs automatizadas.')));
$('#apply-auto-aoi-preview')?.addEventListener('click', applyAutoAoiPreviewToJob);
$('#clear-auto-aoi-preview')?.addEventListener('click', () => clearAutoAoiPreview(true));
$('#auto-aoi-mode')?.addEventListener('change', () => clearAutoAoiPreview(false));
$('#auto-aoi-buffer-percent')?.addEventListener('change', () => clearAutoAoiPreview(false));
$('#auto-aoi-min-buffer-m')?.addEventListener('change', () => clearAutoAoiPreview(false));
$('#auto-aoi-clamp-original')?.addEventListener('change', () => clearAutoAoiPreview(false));
$('#auto-aoi-prefer-consensus')?.addEventListener('change', () => clearAutoAoiPreview(false));
$('#auto-aoi-fallback-original')?.addEventListener('change', () => clearAutoAoiPreview(false));
$('#ai-preset')?.addEventListener('change', applyAiPreset);
$('#check-ai-status')?.addEventListener('click', () => checkAiStatus().catch((error) => message(error instanceof Error ? error.message : 'Erro ao verificar IA.')));
$('#ai-enabled')?.addEventListener('change', updateAiOptionsState);
$('#ai-policy')?.addEventListener('change', confirmRiskyAiPolicyChange);
$('#open-tutorial')?.addEventListener('click', () => toggleTutorial(true));
$('#close-tutorial')?.addEventListener('click', () => toggleTutorial(false));
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') toggleTutorial(false);
});

loadRuntimeCapabilities().finally(() => {
  initMap();
  loadReferenceSources().catch((error) => message(error instanceof Error ? error.message : 'Erro ao carregar fontes.'));
  loadMbtilesCatalog();
  loadPriorGpkgCatalog();
  loadReferenceIndexCatalog().finally(updateSearchActionState);
  updateAiOptionsState();
  updateFinalScaleStatus();
});