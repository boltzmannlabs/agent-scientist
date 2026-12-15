import {showErrorNotice, refreshNotice, clearViewNotice} from './error-notice.mjs';
import {getTheme, initializeTheme, subscribeTheme} from './theme.mjs';
import {createTableView} from './table-view.mjs';
import {tableSelectionPreview} from './table-model.mjs';
import { selectionEvidence, selectionMolecule } from './selection-evidence.mjs';
import { observationText, bindObservationReturn, evidenceSummary } from './observation-display.mjs';
import { fitImageWindow, drawImageView, imageRegion, imageContext } from './image-view.mjs';
import { initialWindow, revealWindow } from './view-ranges.mjs';
import { validateDestination } from './view-links.mjs';
import { spectralAnchors, selectedRegion, regionModifier, visibleRegion } from './spectral-selection.mjs';
import { displayValue, hasDisplayTransform, seriesProjection } from './series-display.mjs';
import { traceStyle, contourStyle, heatmapScale } from "./plot-style.mjs";
import { createViewGroups } from "./view-groups.mjs";
import { annotationsForView, displayedAnnotationsForView, evidenceView, viewTitle } from "./view-group-model.mjs";
import { getTransport } from "./transport.mjs";
const transport = getTransport();
import { createChatSelection, selectionKey } from "./chat-selection.mjs";
const chatSelection = createChatSelection();
import { createPagedPanel } from "./paged-panel.mjs";
import {
  createMoleculeViewer,
  isMolecularView,
  matchesTargets,
} from "./molecules.mjs";
import { createDatasetLoader } from "./data-loader.mjs";
import {
  measureIntegrals,
  displayedIntegral,
  createIntegralHitTest,
} from "./integration.mjs";
import {
  clamp,
  navigationAxes,
  createPlotProjection,
  contourLevels,
  axisFraction,
  axisValue,
  forward,
  inverse,
  nonzero,
  normalize,
  ticks,
  format,
  contours,
  gridBins,
  hitAnnotation,
  createAnnotationMarkerLayout,
  createAnnotationSampleCache,
  createTraceRenderCache,
  tooltipLayout,
  scaleSignalWindow,
  wheelSignalFactor,
  annotationAppearance,
  drawDiamondMarker,
  drawMarkerSelectionTicks,
  annotationSelectionShape,
  drawAnnotationSelection,
  drawRegionSelection,
} from "./geometry.mjs";
const $ = (id) => document.getElementById(id),
  canvas = $("plotCanvas"),
  ctx = canvas.getContext("2d");
let viewerSession;
const state = {
  session: null,
  view: null,
  viewNoteOpen: false,
  viewNoteReportId: null,
  windows: new Map(),
  loaded: [],
  image: null,
  generation: 0,
  visible: true, // Plot overlays only; molecular selection and evidence remain available.
  regionMode: false,
  alt: false,
  selected: null,
  tableObservationIds: [],
  drag: null,
  thresholds: new Map(),
  contours: new Map(),
  integrals: new Map(),
  integralHits: [],
};
const tableView=createTableView({parent:canvas.parentElement,collecting:()=>state.regionMode,
  onSelection:(anchor,collect)=>{clearSelection();shareContext({anchor,collect,toggle:false});renderInspector();draw();},
  onObservations:(observations,anchor)=>{
    if(observations.length===1)selectObservation(observations[0]);
    else{clearSelection();observationHistory.length=0;state.tableObservationIds=observations.map(a=>a.id);}
    shareContext({anchor,toggle:false});
    renderInspector();draw();
  }
});
const observationHistory = [];
const molecules = createMoleculeViewer({
  compact: $("moleculePanel"),
  overview: $("molecularView"),
  collectionMode: () => state.regionMode && !$("regionModeButton").disabled,
  contextTargets: () => chatSelection.values().filter(value => !value.selected_annotation_id && value.selected_anchor?.kind === 'molecule').flatMap(value => value.molecular_targets || []),
  onSelect: (targets, additive = false) => {
    observationHistory.length = 0;
    state.selected = null;
    renderInspector();
    // The molecular selection already contains the complete atom set.
    shareContext({collect: additive, molecularTargets: targets});
    draw();
  },
  onEvidence: (annotation) => showEvidence(annotation).catch(fail),
  viewNoteOptions: () => ({noteOpen: state.viewNoteOpen, onNoteChange: setViewNoteOpen}),
});
async function showEvidence(annotation) {
  const view = evidenceView(state.session.views, state.view.id, annotation);
  if (!view) {
    fail(new Error("This annotation has no matching view."));
    return;
  }
  const previous = inspectorSnapshot();
  const changingView = view.id !== state.view.id;
  // Commit the destination highlight and retain the return selection before
  // loading; neither the loading frame nor a superseding tab should lose it.
  selectObservation(annotation, previous, {fromEvidence: true});
  if (changingView) {
    const pending = select(view.id, {preserveInspectorHistory: true, selectedAnnotationId: annotation.id});
    const generation = state.generation;
    await pending;
    if (generation !== state.generation) return;
  }
  // Selection or publication can supersede an evidence click while data loads.
  if (state.view !== view || !records().some(a => a.id === annotation.id) || !ready()) return;
  renderInspector();
  // Open a new view in context; preserve the current view when inspecting its evidence.
  if(isTable())tableView.reveal(annotation.anchor);
  else if (changingView) state.windows.set(state.view.id, fullWindow());
  else revealAnchor(annotation.anchor);
  shareContext();
  draw();
}
const inspector = createPagedPanel($("annotationList"));
$("annotationList").addEventListener("click", event => {
  // Only blank layout space clears a site filter; cards and controls own their clicks.
  if (!event.shiftKey && event.target.matches(
    "#annotationList, .inspector-page-viewport, .inspector-page-content, .molecule-information, .molecule-information-header, .molecule-site-chips, .molecular-evidence-tabs, .molecular-evidence-source-group",
  )) molecules.clearEvidenceFilter();
});
const dataLoader = createDatasetLoader((...args) => transport.fetch(...args));
const C = {
  agent: "#0f766e",
  selection: "#0f766e",
};
function fail(e) {
  const updated=Boolean(refreshNotice(e));
  if(updated)$("plotStatus").textContent='';
  showErrorNotice($("errorBanner"),e,{message:'Could not display this view.',retry:updated?async()=>{
    const generation=state.generation;
    await refresh();
    if(generation===state.generation && state.view)await select(state.view.id);
  }:()=>reloadReport(),
    back:document.getElementById('nativeHome')?()=>document.getElementById('reportLibraryButton').click():undefined});
  if(!updated)console.error(e);
}

const api = (route, options = {}) => transport.request(route, options);
const isGrid = () => ["contour", "heatmap"].includes(state.view?.kind);
const isImage = () => state.view?.kind === 'image';
const isPlane = () => isGrid() || isImage();
const isTable = () => state.view?.kind === 'table';
const ready = () => isTable() ? !!tableView.dataset : isImage() ? !!state.image : state.loaded.length > 0;
const imageAsset = () => state.session?.assets?.find(a => a.id === state.view?.asset_id);
const navigatesY = () => navigationAxes(state.view).includes("y");
const cfg = (a) => isImage() ? {direction:a === 'y' ? 'descending' : 'ascending'} : state.view?.[a] || {};
function rect() {
  return {
    left: 18,
    top: 0,
    width: Math.max(1, canvas.clientWidth - 36),
    height: Math.max(1, canvas.clientHeight - 44),
  };
}
const win = () => state.windows.get(state.view?.id);
const axisLabel = (a) => {
  const d = state.loaded[0];
  if (!d) return "";
  if (a === "y" && state.view.series.some(s => hasDisplayTransform(s.display))) return "Display intensity (scaled/offset)";
  const x = d.axes[a];
  return (
    x.label +
    (x.unit === null ? " (units unspecified)" : x.unit ? ` (${x.unit})` : "")
  );
};
let projection;
let displays = new Map();
let seriesProjections = new Map();
function dataProjection(id) {
  if (!seriesProjections.has(id)) seriesProjections.set(id, seriesProjection({project, unproject}, displays.get(id)));
  return seriesProjections.get(id);
}
const projectFor = id => dataProjection(id).project;
function project(v, a) { return projection.project(v, a); }
function unproject(v, a) { return projection.unproject(v, a); }
function fullWindow() {
  if (isImage()) return fitImageWindow(imageAsset(), {x:[0, 1], y:[0, 1]}, rect());
  const out = {};
  for (const a of ["x", "y"]) {
    let lo = Infinity,
      hi = -Infinity;
    for (const d of state.loaded) {
      lo = Math.min(lo, displayValue(d.bounds[a][0], a, displays.get(d.id)));
      hi = Math.max(hi, displayValue(d.bounds[a][1], a, displays.get(d.id)));
    }
    if (cfg(a).include_zero) {
      lo = Math.min(0, lo);
      hi = Math.max(0, hi);
    }
    out[a] = nonzero([forward(lo, cfg(a).scale), forward(hi, cfg(a).scale)]);
    if (a === "y" && !isGrid()) {
      const span = out.y[1] - out.y[0];
      out.y = [out.y[0] - span * 0.06, out.y[1] + span * 0.1];
    }
  }
  return out;
}
function reset() {
  if(isTable()){tableView.reset();return;}
  if (isMolecularView(state.view)) {
    molecules.fit();
    return;
  }
  if (!ready()) return;
  state.windows.set(state.view.id, initialWindow(state.view, fullWindow()));
  draw();
}
function el(tag, klass, text) {
  const n = document.createElement(tag);
  if (klass) n.className = klass;
  if (text !== undefined) n.textContent = text;
  return n;
}
function appendTab(strip, label, selected, activate) {
  const item = el("div", "spectrum-item" + (selected ? " active" : ""));
  const button = el("button", "spectrum-button");
  button.append(el("span", "spectrum-label", label));
  button.title = label;
  button.setAttribute("role", "tab"); button.setAttribute("aria-selected", selected);
  button.onclick = activate;
  item.append(button); strip.append(item);
}
const viewGroups = createViewGroups({container:$("viewGroupBreadcrumbs"), menu:$("viewGroupMenu"), select, onError:fail});
function renderTabs() {
  const strip = $("spectraList");
  strip.replaceChildren();
  for (const view of viewGroups.update(state.session.views, state.view))
    appendTab(strip, view.title, view.id === state.view?.id,
      () => select(view.id).catch(fail));
}
async function select(id, {preserveInspectorHistory = false, selectedAnnotationId = null} = {}) {
  if (!preserveInspectorHistory) {
    // A tab switch ends evidence inspection but retains the user's molecular
    // selection, rather than the annotation's temporary linked highlights.
    const previous = state.selected && canReturnFromObservation() ? observationHistory.at(-1) : null;
    if (previous?.molecular.targets.length && !previous.molecular.linkedSelection) {
      molecules.restoreNavigation(previous.molecular);
      chatSelection.replace(previous.context);
      transport.context?.(chatSelection.values());
    }
    observationHistory.length = 0;
  }
  const generation = ++state.generation;
  dataLoader.cancel();
  state.view = state.session.views.find((v) => v.id === id);
  // Retained image bytes are requested only for the selected image/scheme.
  const assetIds=new Set(state.view?.kind==='image'?[state.view.asset_id]:state.view?.kind==='scheme'?(state.view.items??[]).map(item=>item.asset_id).filter(Boolean):[]);
  if(transport.asset&&assetIds.size){try{await Promise.all([...assetIds].map(async id=>{
    const asset=state.session.assets?.find(a=>a.id===id);
    if(asset&&asset.data===undefined){const value=await transport.asset(id,state.session.revision);if(generation===state.generation)asset.data=value.data;}
  }));}catch(error){if(generation!==state.generation)return;throw error;}
  if(generation!==state.generation)return;}
  displays = new Map((state.view?.series || []).map(s => [s.dataset_id, s.display]));
  seriesProjections.clear();
  state.loaded = [];
  tableView.hide();
  state.image = null;
  markerLayout = null;
  spectrumFrameKey = null;
  state.integrals.clear();
  state.integralHits = [];
  $("annotationTooltip").hidden = true;
  clearSelection({ preserveMolecularSelection: true });
  state.selected = selectedAnnotationId;
  state.drag = null;
  document.body.classList.toggle(
    "molecular-view-active",
    isMolecularView(state.view),
  );
  canvas.hidden = isMolecularView(state.view) || isTable();
  document.body.classList.toggle('table-view-active',isTable());
  $("plotStatus").textContent = "";
  controls();
  $("molecularView").hidden = !isMolecularView(state.view);
  renderTabs();
  renderInspector();
  draw();
  if (isMolecularView(state.view)) {
    clearViewNotice($("errorBanner"));
    transport.viewContext?.({title: state.session.title, view_id: state.view.id, view_title: state.view.title, group_path: state.view.group_path, revision: state.session.revision, context: state.view.context});
    return;
  }
  if(isTable()){
    $('plotStatus').textContent='Loading table…';
    const metadata=state.session.datasets.find(d=>d.id===state.view.dataset_id),revision=state.session.revision,rows=[];let offset=0;
    try{do{const page=await transport.table(metadata.id,revision,offset);if(generation!==state.generation)return;rows.push(...page.rows);offset=page.next_offset;}while(offset!==null);}
    catch(error){if(generation!==state.generation)return;$('plotStatus').textContent='Could not load table';throw error;}
    tableView.show({...metadata,data:{rows}},state.view.title);$('plotStatus').textContent='';renderInspector();draw();
    clearViewNotice($("errorBanner"));
    transport.viewContext?.({title:state.session.title,view_id:state.view.id,view_title:state.view.title,group_path:state.view.group_path,revision,context:state.view.context});return;
  }
  if (isImage()) {
    const asset = imageAsset(), image = new Image();
    $("plotStatus").textContent = 'Loading image…';
    image.src = `data:${asset.mime_type};base64,${asset.data}`;
    try { await image.decode(); }
    catch (error) {
      if (generation !== state.generation) return;
      $("plotStatus").textContent = 'Could not load image';
      throw error;
    }
    if (generation !== state.generation) return;
    state.image = image;
    clearViewNotice($("errorBanner"));
    if (!win()) reset();
    $("plotStatus").textContent = '';
    renderInspector(); draw();
    transport.viewContext?.({title: state.session.title, view_id: state.view.id, view_title: state.view.title, group_path: state.view.group_path, revision: state.session.revision, context: state.view.context});
    return;
  }
  $("plotStatus").textContent = "Loading spectrum…";
  let loaded;
  try {
    loaded = await dataLoader.load(state.view, state.session);
  } catch (error) {
    if (generation !== state.generation) return;
    $("plotStatus").textContent = "Could not load spectrum";
    throw error;
  }
  if (!loaded || generation !== state.generation) return;
  state.loaded = loaded;
  clearViewNotice($("errorBanner"));
  const ids = new Set(loaded.map((d) => d.id));
  state.integrals = measureIntegrals(
    (state.session.annotations || []).filter((a) =>
      ids.has(a.anchor.dataset_id),
    ),
    new Map(loaded.map((d) => [d.id, d])),
  );
  if (!win()) reset();
  $("plotStatus").textContent = "";
  renderInspector();
  draw();
  transport.viewContext?.({title: state.session.title, view_id: state.view.id, view_title: state.view.title, group_path: state.view.group_path, revision: state.session.revision, context: state.view.context});
}
function records() {
  if (!state.view || isMolecularView(state.view)) return [];
  return annotationsForView(state.session, state.view);
}
function displayedRecords() {
  return displayedAnnotationsForView(state.session, state.view, state.selected);
}
function coordinateRows(anchor) {
  if (anchor.asset_id) return [];
  if (anchor.kind === 'regions') return anchor.anchors.flatMap(a => coordinateRows(a).map(row => ({
    ...row, label: (state.view.series?.find(s=>s.dataset_id===a.dataset_id)?.label || a.dataset_id) + ' · ' + row.label,
  })));
  const d = state.session.datasets.find((d) => d.id === anchor.dataset_id);
  return Object.entries(anchor.coordinates).map(([key, values]) => ({
    label: d.axes[key].label + (anchor.kind === "region" ? " range" : ""),
    value:
      values.map(format).join(" – ") +
      (d.axes[key].unit ? " " + d.axes[key].unit : ""),
  }));
}
function anchorText(anchor, {compact = false} = {}) {
  if(anchor.kind==='table')return anchor.areas.map(a=>(a.row_ids==='all'?'All rows':a.row_ids.join(', '))+' · '+(a.column_ids==='all'?'all columns':a.column_ids.join(', '))).join('; ');
  if (anchor.asset_id) return anchor.kind === 'region' ? 'Image region' : 'Image point';
  if (anchor.kind === 'regions') {
    const a = visibleRegion(anchor, new Set(anchor.anchors.map(a=>a.dataset_id)));
    return coordinateRows(a).map(row=>row.label + ': ' + row.value).join(' · ') + ' · ' + anchor.anchors.length + ' spectra';
  }
  if (anchor.kind === "molecule")
    return (
      state.session.molecules[anchor.molecule_id].title +
      (anchor.atom_ids
        ? " · " + anchor.atom_ids.join(", ")
        : " · whole molecule")
    );
  const label = state.loaded.length > 1 ? (state.view.series?.find(s=>s.dataset_id===anchor.dataset_id)?.label || anchor.dataset_id) : "";
  const rows = coordinateRows(anchor);
  return (label ? label + " · " : "") + rows
    .map((row) => compact && rows.length === 1 ? row.value : row.label + ": " + row.value)
    .join(" · ");
}
// Inspector history is local navigation, never part of the report or MCP contract.
function inspectorSnapshot() {
  return {session: state.session, viewId: state.view.id, selected: state.selected,
    molecular: molecules.navigationState, window: structuredClone(state.windows.get(state.view.id)),
    evidenceTab: [...$("annotationList").querySelectorAll(".molecule-evidence-source")].findIndex(tab => tab.getAttribute("aria-selected") === "true"),
    evidenceScroll: $("annotationList").querySelector(".inspector-page-viewport").scrollTop,
    context: structuredClone(chatSelection.values())};
}
function selectObservation(annotation, previous = inspectorSnapshot(), {fromEvidence = false} = {}) {
  // Retain one evidence destination, never a chain of previously opened diamonds.
  if (previous && !previous.selected &&
      (fromEvidence || (previous.molecular.targets.length && !previous.molecular.linkedSelection))) {
    observationHistory.splice(0, observationHistory.length, previous);
  }
  clearSelection();
  state.selected = annotation.id;
}
function canReturnFromObservation() {
  const previous = observationHistory.at(-1);
  return !!previous && previous.session === state.session &&
    state.session.views.some(view => view.id === previous.viewId);
}
async function returnFromObservation() {
  const previous = observationHistory.pop();
  if (!previous || previous.session !== state.session || !state.session.views.some(v => v.id === previous.viewId)) {
    observationHistory.length = 0;
    chatSelection.removeRecord(state.selected);
    clearSelection();
    transport.context?.(chatSelection.values());
    renderInspector(); draw();
    return;
  }
  if (previous.viewId !== state.view.id) {
    const pending = select(previous.viewId, {preserveInspectorHistory: true});
    const generation = state.generation;
    await pending;
    if (generation !== state.generation || previous.session !== state.session) return;
    if (previous.window) state.windows.set(previous.viewId, previous.window);
    else state.windows.delete(previous.viewId);
  }
  state.selected = previous.selected;
  molecules.restoreNavigation(previous.molecular);
  chatSelection.replace(previous.context);
  transport.context?.(chatSelection.values());
  renderInspector();
  $("annotationList").querySelectorAll(".molecule-evidence-source")[previous.evidenceTab]?.click();
  $("annotationList").querySelector(".inspector-page-viewport").scrollTop = previous.evidenceScroll;
  draw();
}
function clearSelection({ preserveMolecularSelection = false } = {}) {
  state.selected = null;
  state.tableObservationIds = [];
  if (!preserveMolecularSelection || !molecules.evidenceTargets.length)
    molecules.selectTargets([]);
  $("annotationTooltip").hidden = true;
}
function setViewNoteOpen(open) {
  state.viewNoteOpen = open;
  inspector.setScrollable(isMolecularView(state.view) || open);
}
function renderInspector() {
  molecules.resetEvidencePreview();
  molecules.update(state.session, state.view);
  const rows = records(), selected = rows.find((r) => r.id === state.selected);
  const group = isTable() ? rows.filter(r => state.tableObservationIds?.includes(r.id)) : [];
  if (selected) molecules.selectTargets(selected.targets || []);
  inspector.setScrollable(isMolecularView(state.view) || !!selected || group.length > 0 || molecules.targets.length > 0 ||
    (state.viewNoteOpen && !!(state.view?.summary?.trim() || state.view?.explanation?.trim())));
  const target = inspector.content;
  target.replaceChildren();
  if (isMolecularView(state.view)) {
    molecules.renderEvidence(target);
    return;
  }
  if (!ready()) return;
  if (group.length || selected) {
   for(const observation of group.length ? group : [selected]) {
    const detail = el(
        "section",
        "spectrum-detail-view spectrum-compact-inspector observation-card",
      ),
      header = el("header", "spectrum-compact-header");
    detail.style.setProperty("--annotation-color", annotationAppearance(observation.classification).textColor);
    header.append(el("span", "spectrum-compact-heading agent-observation-title", observation.title));
    if(group.length){
      detail.dataset.observationId=observation.id;
      detail.setAttribute('aria-pressed',String(state.selected===observation.id));
      detail.setAttribute('aria-label',(observation.classification||'unclassified')+': '+observation.title);
      bindObservationReturn(detail,'Select observation',()=>{
        state.selected=observation.id;molecules.selectTargets(observation.targets||[]);shareContext();draw();
        for(const card of target.querySelectorAll('[data-observation-id]'))card.setAttribute('aria-pressed',String(card.dataset.observationId===observation.id));
      });
      detail.onpointerenter=()=>tableView.previewObservation(observation.id);
      detail.onpointerleave=()=>tableView.previewObservation(null);
      detail.onfocus=()=>tableView.previewObservation(observation.id);
      detail.onblur=()=>tableView.previewObservation(null);
    }else bindObservationReturn(detail, canReturnFromObservation() ? "Return to evidence" : "Clear selection",
      () => returnFromObservation().catch(fail));
    detail.append(header, observationText(document, observation, "observation-body"));
    if (!observation.anchor.asset_id)
      detail.append(el("p", "observation-coordinates", anchorText(observation.anchor)));
    target.append(detail);
   }
  } else if (molecules.targets.length) {
    molecules.renderEvidence(target);
  } else {
    target.append(evidenceSummary(document, {
      title: state.view.title + " annotations",
      view: state.view,
      noteOpen: state.viewNoteOpen,
      onNoteChange: setViewNoteOpen,
      prompt: rows.length ? "Select an annotation to inspect its details." : "Option/Alt-drag to select a region for chat.",
      summary: state.view.observation_ids === undefined
        ? `${rows.length} observation${rows.length === 1 ? "" : "s"}`
        : `${displayedRecords().length} shown · ${rows.length} recorded`,
      visible: state.visible,
      onShow: showAnnotations,
    }));
  }
}
function viewAnchor(anchor) {
  if (isImage()) return anchor?.asset_id === state.view.asset_id ? anchor : null;
  return visibleRegion(anchor, new Set(state.loaded.map(d=>d.id)));
}
function revealAnchor(anchor) {
  if(anchor.kind==='table'){tableView.reveal(anchor);return;}
  anchor = viewAnchor(anchor);
  if (!anchor) return;
  const coordinates = Object.fromEntries(Object.entries(anchor.coordinates).map(([axis, values]) =>
    [axis, values.map(value => forward(displayValue(value, axis, displays.get(anchor.dataset_id)), cfg(axis).scale))]));
  const current = win(), next = revealWindow(current, coordinates, navigationAxes(state.view));
  if (next !== current)
    state.windows.set(state.view.id, isImage() ? fitImageWindow(imageAsset(), next, rect()) : next);
}
function focusAnchor(anchor) {
  if(anchor.kind==='table'){tableView.reveal(anchor);return;}
  anchor = viewAnchor(anchor);
  if (!anchor) return;
  const full = fullWindow(),
    w = { ...win() };
  for (const a of Object.keys(anchor.coordinates)) {
    if (a === "y" && !navigatesY()) continue;
    const c = anchor.coordinates[a].map((v) => forward(displayValue(v, a, displays.get(anchor.dataset_id)), cfg(a).scale));
    let lo = Math.min(...c),
      hi = Math.max(...c);
    const pad = Math.max((hi - lo) * 0.25, (full[a][1] - full[a][0]) * 0.025);
    w[a] = normalize([lo - pad, hi + pad], full[a]);
  }
  state.windows.set(state.view.id, isImage() ? fitImageWindow(imageAsset(), w, rect()) : w);
  draw();
}
function axes() {
  const r = rect(),
    w = win();
  ctx.font =
    '11px ui-sans-serif, -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", sans-serif';
  ctx.lineWidth = 1;
  ctx.textBaseline = "middle";
  for (const a of ["x", "y"]) {
    if (
      a === "y" &&
      !isGrid() &&
      !(cfg("y").show_ticks ?? state.loaded[0].axes.y.unit !== null)
    )
      continue;
    const values =
      cfg(a).scale === "log" ? ticks(w[a][0], w[a][1], 5) : ticks(...w[a], 7);
    for (const transformed of values) {
      const v = inverse(transformed, cfg(a).scale),
        p = project(v, a);
      ctx.strokeStyle = getTheme().grid;
      ctx.beginPath();
      if (a === "x") {
        ctx.moveTo(p, r.top);
        ctx.lineTo(p, r.top + r.height);
      } else {
        ctx.moveTo(r.left, p);
        ctx.lineTo(r.left + r.width, p);
      }
      ctx.stroke();
      const label = format(v);
      ctx.fillStyle = getTheme().label;
      if (a === "x") {
        ctx.textAlign = "center";
        ctx.fillText(
          label,
          clamp(
            p,
            r.left + ctx.measureText(label).width / 2,
            r.left + r.width - ctx.measureText(label).width / 2,
          ),
          r.height + 17,
        );
      } else {
        ctx.textAlign = "left";
        ctx.fillStyle = getTheme().overlay;
        ctx.fillRect(r.left + 3, p - 7, ctx.measureText(label).width + 6, 14);
        ctx.fillStyle = getTheme().label;
        ctx.fillText(label, r.left + 6, p);
      }
    }
  }
  ctx.textAlign = "center";
  ctx.fillStyle = getTheme().label;
  ctx.fillText(axisLabel("x"), r.left + r.width / 2, r.height + 34);
  ctx.textAlign = "right";
  ctx.fillText(axisLabel("y"), r.left + r.width - 6, 14);
  frame(r);
}
function frame(r) {
  ctx.lineWidth = 1;
  ctx.strokeStyle = getTheme().frame;
  ctx.strokeRect(r.left + 0.5, r.top + 0.5, r.width - 1, r.height - 1);
}
const traceRender = createTraceRenderCache();
function line(d, index) {
  const r = rect(), project = projectFor(d.id);
  const points = traceRender(d.data,
    inverse(win().x[0], cfg('x').scale), inverse(win().x[1], cfg('x').scale),
    Math.max(6000, Math.ceil(r.width / 256) * 1536));
  const style = traceStyle(state.view, index);
  ctx.lineWidth = style.width;
  ctx.setLineDash(style.dash);
  ctx.strokeStyle = style.color;
  ctx.beginPath();
  let broken = true;
  for (const [vx, vy] of points) {
    if (vy === null) {
      broken = true;
      continue;
    }
    const px = project(vx, "x"),
      py = project(vy, "y");
    if (state.view.kind === "sticks") {
      ctx.moveTo(
        px,
        project(cfg("y").scale === "log" ? d.bounds.y[0] : 0, "y"),
      );
      ctx.lineTo(px, py);
    } else {
      if (broken) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
      broken = false;
    }
  }
  ctx.stroke();
  ctx.setLineDash([]);
}
function grid(d) {
  const { x, y, z } = d.data;
  if (state.view.kind === "heatmap") {
    heatmap(d);
    return;
  }
  const fraction = state.thresholds.get(state.view.id) || 0.12;
  const levels = contourLevels(
    d.bounds.z,
    state.view.contour_levels,
    fraction / 0.12,
  );
  const key = d.fingerprint + ":" + JSON.stringify(levels);
  let paths = state.contours.get(key);
  if (!paths) {
    paths = contours(x, y, z, levels);
    state.contours.set(key, paths);
    if (state.contours.size > 20)
      state.contours.delete(state.contours.keys().next().value);
  }
  for (const p of paths) {
    const style = contourStyle(state.view, p.level);
    ctx.lineWidth = style.width;
    ctx.setLineDash(style.dash);
    ctx.strokeStyle = style.color;
    ctx.globalAlpha = 0.65;
    ctx.beginPath();
    for (const [x1, y1, x2, y2] of p.segments) {
      ctx.moveTo(project(x1, "x"), project(y1, "y"));
      ctx.lineTo(project(x2, "x"), project(y2, "y"));
    }
    ctx.stroke();
  }
  ctx.globalAlpha = 1;
  ctx.setLineDash([]);
}
function heatmap(d) {
  const r = rect(),
    w = Math.ceil(r.width),
    h = Math.ceil(r.height),
    off = document.createElement("canvas");
  off.width = w;
  off.height = h;
  const oc = off.getContext("2d"),
    im = oc.createImageData(w, h);
  im.data.fill(255);
  const xb = gridBins(d.data.x, w, r.left, (v) => unproject(v, "x")),
    yb = gridBins(d.data.y, h, r.top, (v) => unproject(v, "y")),
    gain = 0.12 / (state.thresholds.get(state.view.id) || 0.12),
    scale = heatmapScale(state.view, d.bounds.z, gain);
  // Preserve the strongest signed sample in each display cell, not every nth point.
  for (let j = 0; j < h; j++)
    for (let i = 0; i < w; i++) {
      if (!xb[i] || !yb[j]) continue;
      let v = 0;
      for (let row = yb[j][0]; row <= yb[j][1]; row++)
        for (let col = xb[i][0]; col <= xb[i][1]; col++) {
          const value = d.data.z[row * d.data.x.length + col];
          if (Math.abs(value) > Math.abs(v)) v = value;
        }
      const q = 4 * (j * w + i), rgb = scale.color(v);
      for (let c = 0; c < 3; c++) im.data[q + c] = rgb[c];
      im.data[q + 3] = 255;
    }
  oc.putImageData(im, 0, 0);
  ctx.drawImage(off, r.left, r.top);
}
function legend() {
  if (state.view.series.length < 2 && !state.view.series.some(s => hasDisplayTransform(s.display))) return;
  const r = rect();
  ctx.save();
  ctx.font = "11px ui-sans-serif, sans-serif";
  ctx.textAlign = "left";
  ctx.textBaseline = "middle";
  const labels = state.view.series.map(series => series.label || series.dataset_id);
  const width = Math.min(Math.max(...labels.map(label => ctx.measureText(label).width)), Math.max(1, r.width - 42));
  const x = r.left + r.width - 6 - width;
  state.view.series.forEach((series, i) => {
    const y = 34 + i * 17;
    ctx.fillStyle = getTheme().overlay;
    ctx.fillRect(x - 35, y - 8, width + 40, 16);
    ctx.fillStyle = getTheme().muted;
    ctx.fillText(labels[i], x, y, width);
    const style = traceStyle(state.view, i);
    ctx.strokeStyle = style.color;
    ctx.lineWidth = style.width;
    ctx.setLineDash(style.dash);
    ctx.beginPath();
    ctx.moveTo(x - 30, y);
    ctx.lineTo(x - 6, y);
    ctx.stroke();
  });
  ctx.restore();
}

// Region context uses highlights only; retain optional markers for future styling.
const showRegionMarkers = false;
let markerLayout;
function markerFor(anchor, marker) {
  if (anchor.asset_id && isImage()) return Object.fromEntries(['x', 'y'].map(axis => [axis,
    project((anchor.coordinates[axis][0] + anchor.coordinates[axis].at(-1)) / 2, axis)]));
  if (anchor.kind === 'regions') {
    const region = viewAnchor(anchor);
    return region ? {x:project((region.coordinates.x[0]+region.coordinates.x[1])/2, 'x'), y:rect().top+32} : {x:NaN,y:NaN};
  }
  return markerLayout?.(anchor, marker) ?? { x: NaN, y: NaN };
}
function overlay(anchor, color, selected = false, marker, classification) {
  const point = markerFor(anchor, marker);
  drawDiamondMarker(ctx, point, classification, selected && !isPlane(), color);
  if (selected && isPlane()) drawMarkerSelectionTicks(ctx, point);
}
const integralScaleKey = (result) =>
  JSON.stringify([result.dataset_id, result.area_unit]);
function integralOverlays() {
  const r = rect(),
    rows = displayedRecords()
      .filter((row) => state.integrals.get(row.id)?.x.length > 1)
      .map(row => {
        const result = state.integrals.get(row.id);
        return { row, result, key: integralScaleKey(result),
          curve: displayedIntegral(result, cfg("x").direction === "descending") };
      });
  const maxima = new Map();
  for (const { key, curve } of rows) {
    for (const v of curve.cumulative)
      maxima.set(key, Math.max(maxima.get(key) || 0, Math.abs(v)));
  }
  return rows
    .map(({ row, result, key, curve }) => {
      const dataset = state.loaded.find(d => d.id === result.dataset_id),
        stacked = hasDisplayTransform(displays.get(result.dataset_id)),
        base = stacked ? Math.max(r.top + 15, Math.min(r.top + r.height - 15, projectFor(result.dataset_id)(dataset.bounds.y[1], "y") - 15)) : r.top + r.height * 0.27,
        scale =
          Math.min(85, r.height * 0.17) /
          (maxima.get(key) || 1);
      const points = curve.x.map((x, i) => ({
        x: project(x, "x"),
        y: base - curve.cumulative[i] * scale,
      }));
      const xs = row.anchor.coordinates.x.map((x) => project(x, "x"));
      const left = Math.min(...xs),
        right = Math.max(...xs);
      if (right < r.left || left > r.left + r.width) return null;
      const path = new Path2D();
      path.moveTo(points[0].x, points[0].y);
      for (let i = 1; i < points.length; i++) path.lineTo(points[i].x, points[i].y);
      let hit;
      return { row, path,
        hit: (point, distance) => (hit ??= createIntegralHitTest(points))(point, distance) };
    })
    .filter(Boolean);
}
function drawIntegrals(emphasized) {
  if (!integralLayout || integralSelection !== state.selected) {
    integralLayout = integralOverlays();
    integralSelection = state.selected;
  }
  state.integralHits = integralLayout;
  for (const item of state.integralHits) {
    const { row, path } = item;
    const selected = emphasized(row);
    const color = annotationAppearance(row.classification, selected).textColor;
    ctx.strokeStyle = color;
    ctx.lineWidth = selected ? 1.8 : 1.25;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.globalAlpha = selected ? 0.92 : 0.72;
    ctx.stroke(path);
    ctx.globalAlpha = 1;
  }
}
function hitRecord(point, after = null) {
  const rows = displayedRecords();
  const diamond = hitAnnotation(
    rows,
    point,
    markerFor,
    7,
    after,
  );
  if (diamond) return diamond;
  let closest = null,
    distance = 8;
  for (const item of state.integralHits) {
    const d = item.hit(point, distance);
    if (d < distance) {
      closest = item.row;
      distance = d;
    }
  }
  return closest;
}

let spectrumFrameKey = null, integralLayout = null, integralSelection = null, sampleFrameKey = null, sampleFor;
const spectrumFrame = document.createElement("canvas");
let drawFrame = null;
function draw() {
  if (drawFrame !== null) return;
  drawFrame = requestAnimationFrame(drawNow);
}
function drawNow() {
  // ResizeObserver draws after layout and before paint, at the actual size.
  if (drawFrame !== null) cancelAnimationFrame(drawFrame);
  drawFrame = null;
  if (!state.session || !state.view) return;
  if(isTable()){tableView.update({observations:displayedRecords(),selected:state.selected,selections:chatSelection.values().filter(v=>v.revision===state.session.revision && !v.selected_annotation_id && v.selected_anchor?.dataset_id===state.view.dataset_id).map(v=>v.selected_anchor),visible:state.visible});return;}
  if (isMolecularView(state.view)) return;
  const dpr = devicePixelRatio || 1,
    w = canvas.parentElement.clientWidth,
    h = canvas.parentElement.clientHeight;
  if (w <= 0 || h <= 0) return;
  if (
    canvas.width !== Math.round(w * dpr) ||
    canvas.height !== Math.round(h * dpr)
  ) {
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
  }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = getTheme().background;
  ctx.fillRect(0, 0, w, h);
  if (!ready() || !win()) return;
  const r = rect();
  if (isImage()) state.windows.set(state.view.id, fitImageWindow(imageAsset(), win(), r));
  const key = JSON.stringify([state.session.revision, state.view, win(),
    state.thresholds.get(state.view.id), w, h, dpr]);
  if (key !== spectrumFrameKey) {
    projection = createPlotProjection(r, win(), { x: cfg("x"), y: cfg("y") });
    if (isImage()) {
      drawImageView(ctx, state.image, win(), r);
      frame(r);
    } else {
      const sampleKey = JSON.stringify([state.generation, state.session.revision, state.view, win()]);
      if (sampleKey !== sampleFrameKey) {
        sampleFor = createAnnotationSampleCache(state.loaded, project, projectFor);
        sampleFrameKey = sampleKey;
      }
      markerLayout = createAnnotationMarkerLayout(state.loaded, project, r, sampleFor, projectFor);
      integralLayout = null;
      axes();
      ctx.save();
      ctx.beginPath(); ctx.rect(r.left, r.top, r.width, r.height); ctx.clip();
      if (isGrid()) grid(state.loaded[0]);
      else {
        if (cfg("y").scale !== "log" && win().y[0] < 0) {
          ctx.strokeStyle = getTheme().grid; ctx.beginPath();
          ctx.moveTo(r.left, project(0, "y")); ctx.lineTo(r.left + r.width, project(0, "y")); ctx.stroke();
        }
        state.loaded.forEach(line);
      }
      ctx.restore();
      if (state.view.kind === "heatmap") axes();
      legend();
    }
    spectrumFrame.width = canvas.width; spectrumFrame.height = canvas.height;
    spectrumFrame.getContext("2d").drawImage(canvas, 0, 0);
    spectrumFrameKey = key;
  } else ctx.drawImage(spectrumFrame, 0, 0, w, h);
  ctx.save();
  ctx.beginPath(); ctx.rect(r.left, r.top, r.width, r.height); ctx.clip();
  state.integralHits = [];
  if (state.visible) {
    const annotations = displayedRecords();
    const emphasized = row => chatSelection.hasRecord(row.id) || row.id === state.selected || matchesTargets(row, molecules.evidenceTargets);
    for (const row of annotations.filter(emphasized)) {
      const anchor = viewAnchor(row.anchor), dataset = state.loaded.find(d => d.id === anchor.dataset_id);
      drawAnnotationSelection(ctx,
        annotationSelectionShape(anchor, isImage() || dataset?.kind === "grid", projectFor(anchor.dataset_id), r),
        annotationAppearance(row.classification).color);
    }
    // Integral curves supplement the observation's marker and selection region.
    if (!isImage()) drawIntegrals(emphasized);
    for (const row of annotations)
      overlay(
        row.anchor,
        undefined,
        emphasized(row),
        row.marker,
        row.classification,
      );
  }
  for (const item of contextRegions()) {
    const anchor = viewAnchor(item.selected_anchor);
    const dataset = state.loaded.find(d => d.id === anchor.dataset_id);
    drawRegionSelection(ctx, annotationSelectionShape(anchor, isImage() || dataset?.kind === 'grid', projectFor(anchor.dataset_id), r), C.selection, r);
    if (showRegionMarkers) overlay(item.selected_anchor, C.selection, true);
  }
  if (state.drag && !state.drag.pan) {
    const b = state.drag;
    const box = {
      left: Math.min(b.start.x, b.end.x),
      top: (b.selectRegion ? isPlane() : navigatesY()) ? Math.min(b.start.y, b.end.y) : r.top,
      width: Math.abs(b.end.x - b.start.x),
      height: (b.selectRegion ? isPlane() : navigatesY()) ? Math.abs(b.end.y - b.start.y) : r.height,
    };
    if (b.selectRegion) drawRegionSelection(ctx, box, C.selection, r);
    else {
      ctx.strokeStyle = C.agent;
      ctx.setLineDash([4, 3]);
      ctx.strokeRect(box.left, box.top, box.width, box.height);
      ctx.setLineDash([]);
    }
  }
  ctx.restore();
}
function regionGesture(event) {
  return !$("regionModeButton").disabled && (state.regionMode || regionModifier(event));
}
function updateRegionCursor() {
  canvas.style.cursor = !$("regionModeButton").disabled && (state.regionMode || state.alt || state.drag?.selectRegion) ? "crosshair" : "";
}
function setRegionMode(on) {
  state.regionMode = on;
  $("annotationTooltip").hidden = true;
  $("regionModeButton").setAttribute("aria-pressed", String(on));
  updateRegionCursor();
  draw();
}
$("regionModeButton").onclick = () => setRegionMode(!state.regionMode);
$("resetViewButton").onclick = reset;
function showAnnotations() {
  setAnnotationVisibility(true);
  $("annotationVisibilityButton").focus({preventScroll: true});
}
function setAnnotationVisibility(visible) {
  state.visible = visible;
  $("annotationVisibilityButton").setAttribute("aria-pressed", state.visible);
  $("annotationTooltip").hidden = true;
  $("annotationVisibilityButton").setAttribute(
    "aria-label",
    state.visible ? "Hide annotations" : "Show annotations",
  );
  renderInspector();
  draw();
}
$("annotationVisibilityButton").onclick = () => setAnnotationVisibility(!state.visible);
function signal(factor) {
  if (isMolecularView(state.view)) {
    molecules.zoom(factor);
    return;
  }
  if (!ready()) return;
  if (isImage()) {
    const full = fullWindow();
    for (const axis of ['x', 'y']) {
      const range = win()[axis], center = (range[0] + range[1]) / 2;
      win()[axis] = normalize(range.map(v => center + (v - center) / factor), full[axis]);
    }
  } else if (isGrid()) {
    state.thresholds.set(
      state.view.id,
      clamp(
        (state.thresholds.get(state.view.id) || 0.12) / factor,
        0.0001,
        0.8,
      ),
    );
  } else {
    const w = win();
    w.y = scaleSignalWindow(w.y, factor, cfg("y").scale);
  }
  draw();
}
$("increaseSignalButton").onclick = () => signal(1.3);
$("decreaseSignalButton").onclick = () => signal(1 / 1.3);
function controls() {
  const molecular = isMolecularView(state.view);
  for (const [id, label] of [
    ["resetViewButton", molecular ? "Fit molecules" : "Reset view"],
    [
      "increaseSignalButton",
      molecular ? "Enlarge molecules" : isImage() ? "Zoom in" : "Increase signal",
    ],
    [
      "decreaseSignalButton",
      molecular ? "Reduce molecules" : isImage() ? "Zoom out" : "Decrease signal",
    ],
  ]) {
    $(id).setAttribute("aria-label", label);
    $(id).title = label;
  }
  canvas.setAttribute('aria-label',
    (isImage() ? 'Image: ' + state.view.alt + '. ' : 'Spectrum: ') + 'Click a diamond to select, double-click to focus, Shift-click to add or remove; Option/Alt-drag to add a region to chat; drag to zoom, Shift-drag to pan, Ctrl-wheel to zoom; ' +
    (wheelSignalFactor(state.view, {deltaY:-1,deltaX:0,deltaMode:0}, 1) !== null
      ? 'scroll vertically to scale signal, horizontally to pan' : 'scroll to pan'));
  $("regionModeButton").hidden = false;
  const selectionLabel = isTable() ? "Select table cells" : molecular ? "Add atoms or molecules to chat" : "Add regions to chat";
  $("regionModeButton").setAttribute("aria-label", selectionLabel);
  $("regionModeButton").title = selectionLabel;
  updateRegionCursor();
}
controls();
window.addEventListener("keydown", (e) => {
  if (document.activeElement.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName))
    return;
  if (e.key === "Alt" && regionModifier(e)) {state.alt = true; updateRegionCursor();}
  if (e.key === "Escape") {
    state.drag = null;
    setRegionMode(false);
  }
  if ((e.metaKey || e.ctrlKey) && ["ArrowUp", "ArrowDown"].includes(e.key)) {
    e.preventDefault();
    signal(e.key === "ArrowUp" ? 1.3 : 1 / 1.3);
  }
});
window.addEventListener("keyup", (e) => {
  if (e.key === "Alt") {state.alt = false; updateRegionCursor();}
});
window.addEventListener("blur", () => {
  state.alt = false; state.drag = null; updateRegionCursor(); draw();
});
function pointer(e) {
  const b = canvas.getBoundingClientRect(),
    r = rect();
  return {
    x: clamp(e.clientX - b.left, r.left, r.left + r.width),
    y: clamp(e.clientY - b.top, r.top, r.top + r.height),
  };
}
function insideImage(e) {
  if (!isImage()) return true;
  const bounds = canvas.getBoundingClientRect(), r = rect();
  const x = e.clientX - bounds.left, y = e.clientY - bounds.top;
  return x >= r.left && x <= r.left + r.width && y >= r.top && y <= r.top + r.height;
}
canvas.onpointerdown = (e) => {
  if (!ready() || e.button !== 0 || !insideImage(e)) return;
  canvas.focus();
  canvas.setPointerCapture(e.pointerId);
  const p = pointer(e);
  const selectRegion = regionGesture(e);
  state.drag = {
    start: p,
    end: p,
    selectRegion,
    pan: e.shiftKey && !selectRegion,
    moved: false,
    window: structuredClone(win()),
  };
  $("annotationTooltip").hidden = true;
  updateRegionCursor();
};
canvas.onpointermove = (e) => {
  if (!ready()) return;
  const p = pointer(e);
  if (state.drag) {
    state.drag.end = p;
    state.drag.moved ||= Math.hypot(p.x - state.drag.start.x, p.y - state.drag.start.y) > 6;
    if (state.drag.pan && state.drag.moved) {
      const r = rect(),
        f = fullWindow();
      for (const a of navigationAxes(state.view)) {
        const span = state.drag.window[a][1] - state.drag.window[a][0],
          delta =
            ((p[a] - state.drag.start[a]) / (a === "x" ? r.width : r.height)) *
            span *
            (a === "x" ? -1 : 1) *
            (cfg(a).direction === "descending" ? -1 : 1);
        win()[a] = normalize(
          state.drag.window[a].map((v) => v + delta),
          f[a],
        );
      }
    }
    draw();
    return;
  }
  if (regionGesture(e)) {
    $("annotationTooltip").hidden = true;
    return;
  }
  const found = state.visible && insideImage(e) && hitRecord(p);
  const tip = $("annotationTooltip");
  tip.hidden = !found;
  if (found) {
    tip.replaceChildren(
      el(
        "div",
        "tooltip-title",
        found.title,
      ),
      observationText(document, {summary: found.summary}, "tooltip-note", "div"),
    );
    tip.style.setProperty("--annotation-color",
      annotationAppearance(found.classification).textColor);
    tip.className = "annotation-tooltip source-observation";
    const bounds = rect();
    tip.style.maxWidth = Math.max(1, Math.min(270, bounds.width - 12)) + "px";
    tip.style.maxHeight = "none";
    const marker = markerFor(found.anchor, found.marker);
    const target = found.integral && Math.hypot(p.x - marker.x, p.y - marker.y) > 7 ? p : marker;
    const layout = tooltipLayout(target, { width: tip.offsetWidth, height: tip.offsetHeight }, bounds);
    tip.style.maxHeight = layout.maxHeight + "px";
    tip.style.left = layout.left + "px";
    tip.style.top = layout.top + "px";
  }
};
canvas.onpointerleave = () => {
  $("annotationTooltip").hidden = true;
};
canvas.onpointercancel = canvas.onlostpointercapture = () => {
  state.drag = null;
  updateRegionCursor();
  draw();
};
canvas.onpointerup = (e) => {
  if (!state.drag) return;
  const drag = state.drag;
  state.drag = null;
  updateRegionCursor();
  const p = pointer(e),
    distance = Math.hypot(p.x - drag.start.x, p.y - drag.start.y);
  if (drag.pan) {
    // Shift-click collects evidence; crossing the drag threshold stays a pan,
    // even if the pointer returns to its starting position before release.
    if (!drag.moved && distance <= 6) {
      const found = state.visible ? hitRecord(p) : null;
      if (found) {
        selectObservation(found);
        shareContext({collect: true});
        renderInspector();
      }
    }
    draw();
    return;
  }
  if (drag.selectRegion) {
    // Latch the gesture at pointer-down; releasing Alt must never turn it into zoom.
    const wide = Math.abs(p.x - drag.start.x) > 6;
    const tall = !isPlane() || Math.abs(p.y - drag.start.y) > 6;
    if (wide && tall) {
      const coordinates = {x: [unproject(drag.start.x, "x"), unproject(p.x, "x")]};
      if (isPlane()) coordinates.y = [unproject(drag.start.y, "y"), unproject(p.y, "y")];
      const anchor = isImage() ? imageRegion(state.view.asset_id, coordinates) : selectedRegion(state.loaded, coordinates);
      if (anchor) shareContext({anchor, collect: true, toggle: false});
    }
    draw();
    return;
  }
  const region = distance > 6;
  const coord = {x: [unproject(drag.start.x, "x"), unproject(p.x, "x")].sort((a,b) => a-b)};
  if (navigatesY()) coord.y = [unproject(drag.start.y, "y"), unproject(p.y, "y")].sort((a,b) => a-b);
  if (region) {
    const full = fullWindow();
    for (const a of Object.keys(coord))
      win()[a] = normalize(
        coord[a].map((v) => forward(v, cfg(a).scale)),
        full[a],
      );
    if (isImage()) state.windows.set(state.view.id, fitImageWindow(imageAsset(), win(), rect()));
  } else {
    const found = state.visible ? hitRecord(p, state.selected) : null;
    if (found) selectObservation(found);
    else {observationHistory.length = 0; clearSelection();}
    renderInspector();
    shareContext();
  }
  draw();
};
canvas.ondblclick = (e) => {
  if (!ready() || !insideImage(e) || regionGesture(e) || !state.visible || e.shiftKey || e.button !== 0) return;
  const found = hitAnnotation(displayedRecords(), pointer(e), markerFor, 7);
  if (!found) return;
  // The preceding pointer clicks already recorded the return destination.
  selectObservation(found, null);
  shareContext({toggle: false});
  $("annotationTooltip").hidden = true;
  renderInspector();
  focusAnchor(found.anchor);
};
canvas.addEventListener(
  "wheel",
  (e) => {
    if (!ready() || !insideImage(e)) return;
    e.preventDefault();
    const p = pointer(e),
      r = rect(),
      w = win(),
      full = fullWindow(),
      unit = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? r.height : 1;
    const gain = wheelSignalFactor(state.view, e, r.height);
    if (gain !== null) {
      signal(gain);
      return;
    }
    for (const a of navigationAxes(state.view)) {
      let next;
      if (e.ctrlKey || e.metaKey) {
        const factor = Math.exp(clamp(e.deltaY * unit * 0.0125, -0.2, 0.2)),
          anchor = forward(unproject(p[a], a), cfg(a).scale);
        next = w[a].map((v) => anchor + (v - anchor) * factor);
      } else {
        const delta =
          (((a === "x" ? e.deltaX : e.deltaY) * unit) /
            (a === "x" ? r.width : r.height)) *
          (w[a][1] - w[a][0]) *
          (a === "x" ? 1 : -1) *
          (cfg(a).direction === "descending" ? -1 : 1);
        next = w[a].map((v) => v + delta);
      }
      w[a] = normalize(next, full[a]);
    }
    draw();
  },
  { passive: false },
);
new ResizeObserver(drawNow).observe(canvas.parentElement);
// A pointer event can arrive before the resize notification. Hit-test only after
// refreshing the projection for the actual element dimensions.
for (const type of ['pointerdown', 'pointermove', 'pointerup', 'wheel'])
  canvas.addEventListener(type, () => {
    const dpr = devicePixelRatio || 1;
    if (canvas.width !== Math.round(canvas.clientWidth * dpr) ||
        canvas.height !== Math.round(canvas.clientHeight * dpr)) drawNow();
  }, {capture: true, passive: true});
async function refresh() {
  const next = await api("session");
  const reportId = next.report_id ?? next.id;
  if (state.viewNoteReportId !== reportId) {
    state.viewNoteReportId = reportId;
    state.viewNoteOpen = false;
  }
  if ($("plotStatus").textContent === "Could not refresh this view.")
    $("plotStatus").textContent = state.loaded.length
      ? ""
      : "Could not load spectrum";
  if (!state.session) {
    state.session = next;
    document.title = next.title + " · SpecDeck";
    await select(next.views[0].id);
    return;
  }
  if (next.revision !== state.session.revision) {
    const id = state.view.id;
    state.session = next;
    chatSelection.replace([]);
    transport.context?.(null);
    document.title = next.title + " · SpecDeck";
    state.thresholds.clear();
    state.contours.clear();
    state.windows.clear();
    await select(next.views.some((v) => v.id === id) ? id : next.views[0].id);
  }
}
viewerSession = transport.session({status: message => {$("plotStatus").textContent = message;}});
// Report opening awaits readiness; a failed load must leave this module usable
// so the next opening can retry through reloadReport().
initializeTheme();
subscribeTheme(() => {
  spectrumFrameKey = null;
  // Hover text/colours will be rebuilt on the next pointer movement.
  $("annotationTooltip").hidden = true;
  renderInspector();
  draw();
});
export const initialLoad = refresh();
await initialLoad.catch(fail);
void viewerSession.start().catch(fail);
let refreshing = false;
setInterval(async () => {
  if (refreshing || document.hidden || viewerSession.closed) return;
  refreshing = true;
  try {
    await refresh();
  } catch (e) {
    if(refreshNotice(e))fail(e);
    else $("plotStatus").textContent = "Could not refresh this view.";
  } finally {
    refreshing = false;
  }
}, 2500);

function shareContext({toggle = true, collect = false, molecularTargets = null, anchor: regionAnchor} = {}) {
  if (!state.session || !state.view) return;
  const selected = molecularTargets || regionAnchor ? undefined : records().find(r => r.id === state.selected);
  const anchor = regionAnchor ?? (molecularTargets
    ? (molecularTargets.length === 1 ? {kind: 'molecule', ...molecularTargets[0]} : undefined)
    : selected?.anchor);
  const targets = regionAnchor ? [] : molecularTargets ?? selected?.targets ?? molecules.targets;
  if (!anchor && !targets.length && !molecularTargets) {
    if (!collect) {chatSelection.replace([]);transport.context?.(null);}
    return;
  }
  const dataset = state.session.datasets.find(d => d.id === anchor?.dataset_id);
  const datasets = anchor?.kind === 'regions' ? anchor.anchors.map(a => state.session.datasets.find(d=>d.id===a.dataset_id)).map(d=>({id:d.id,axes:d.axes,source_ids:d.source_ids})) : undefined;
  const selectionLabel = anchor ? anchorText(anchor, {compact: true}) : targets.map(target =>
    state.session.molecules[target.molecule_id]?.title +
    (target.atom_ids?.length ? ' · atoms ' + target.atom_ids.join(', ') : '')).join('; ');
  const value = {
    revision: state.session.revision, title: state.session.title,
    view_id: state.view.id, view_title: state.view.title, group_path: state.view.group_path,
    selection_label: viewTitle(state.view) + ' · ' + selectionLabel,
    dataset: dataset ? {id: dataset.id, axes: dataset.axes, source_ids: dataset.source_ids} : undefined,
    datasets,
    table: anchor?.kind === 'table' && tableView.dataset ? tableSelectionPreview(tableView.dataset,anchor) : undefined,
    image: anchor?.asset_id ? imageContext(state.session.assets.find(a => a.id === anchor.asset_id)) : undefined,
    selected_annotation_id: selected?.id,
    selected_annotation_title: selected?.title,
    selected_annotation_classification: selected?.classification,
    selected_anchor: anchor,
    molecular_targets: targets,
  };
  if (molecularTargets) {
    // One independently removable context per molecule, retaining exact atom IDs.
    const retained = collect ? chatSelection.values().filter(item => item.selected_annotation_id || item.selected_anchor?.kind !== 'molecule') : [];
    chatSelection.replace([...retained, ...targets.map(target => ({
      ...value,
      selected_anchor: {kind: 'molecule', ...target},
      molecular_targets: [target],
      molecule: selectionMolecule(state.session, target),
      selection_label: viewTitle(state.view) + ' · ' + anchorText({kind: 'molecule', ...target}),
    }))]);
  } else {
    value.evidence = selectionEvidence(state.session, value);
    const included = chatSelection.select(value, {collect, toggle});
    if (!included) clearSelection();
  }
  transport.context?.(chatSelection.values());
}
function contextRegions() {
  if (isImage()) return chatSelection.values().filter(item => !item.selected_annotation_id && item.selected_anchor?.asset_id === state.view.asset_id);
  const ids = new Set(state.loaded.map(d => d.id));
  return chatSelection.values().filter(item => !item.selected_annotation_id && spectralAnchors(item.selected_anchor).some(a=>ids.has(a.dataset_id)));
}
export function setChatSelection(values) {
  const explicitTargets = items => items.filter(value => !value.selected_annotation_id && value.selected_anchor?.kind === 'molecule')
    .flatMap(value => value.molecular_targets || []);
  const previous = chatSelection.values();
  const retained = new Set(values.map(selectionKey));
  const removed = new Set(previous.map(selectionKey).filter(key => !retained.has(key)));
  chatSelection.replace(values);
  // Back navigation must not resurrect a context block dismissed in the composer.
  for (const snapshot of observationHistory)
    snapshot.context = snapshot.context.filter(value => !removed.has(selectionKey(value)));
  const dismissedObservation = state.selected && !chatSelection.hasRecord(state.selected);
  if (dismissedObservation) clearSelection();
  const targets = explicitTargets(values);
  if (!state.selected && (dismissedObservation || JSON.stringify(targets) !== JSON.stringify(explicitTargets(previous))))
    molecules.selectTargets(targets, {linked: false});
  renderInspector();
  draw();
}
export async function reloadReport() {
  state.visible = true;
  $('annotationVisibilityButton').setAttribute('aria-label', 'Hide annotations');
  $('annotationVisibilityButton').setAttribute('aria-pressed', 'true');
  observationHistory.length = 0;
  viewGroups.reset();
  chatSelection.replace([]);
  dataLoader.cancel(); ++state.generation;
  state.session=null;state.view=null;state.loaded=[];state.selected=null;
  state.windows.clear();state.thresholds.clear();state.contours.clear();state.integrals.clear();
  state.alt=false;setRegionMode(false);molecules.selectTargets([]);
  await refresh();
}

// Deep links navigate only. They do not collect evidence into the chat composer.
export async function focusDestination(destination, current = () => true) {
  if (!current()) return;
  validateDestination(destination, state.session);
  if (!current()) return;
  setRegionMode(false);
  if (state.view.id !== destination.view_id) await select(destination.view_id);
  if (!current()) return;
  const {annotation} = validateDestination(destination, state.session);
  if (state.view.id !== destination.view_id) return;
  clearSelection();
  if (annotation) {
    state.visible = true;
    $('annotationVisibilityButton').setAttribute('aria-label', 'Hide annotations');
    $('annotationVisibilityButton').setAttribute('aria-pressed', 'true');
    state.selected = annotation.id;
    focusAnchor(annotation.anchor);
  }
  if (destination.bounds) {
    const window = {...win()};
    for (const [axis, range] of Object.entries(destination.bounds)) window[axis] = range.map(v => forward(v, cfg(axis).scale));
    state.windows.set(state.view.id, window);
  }
  renderInspector();
  draw();
}
