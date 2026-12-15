import {renderMoleculeNotes} from './molecule-notes.mjs';
import {themeDrawing} from './theme.mjs';
import { evidenceSummary } from './observation-display.mjs';
import {resolveMoleculeDrawing} from "./molecule-drawing.mjs";
import {createMoleculeHighlight} from "./molecule-highlight.mjs";
import {createSchemeScene} from './scheme-view.mjs';
import {schemeMoleculeIDs} from './scheme-model.mjs';
import { format, annotationAppearance } from './geometry.mjs';
import { annotationsForView, evidenceView, viewTitle } from "./view-group-model.mjs";
import { createConformerDrawing } from "./conformer.mjs";
import {
  collectionLayout,
  createMoleculeStage,
} from "./molecule-stage.mjs";
const NS = "http://www.w3.org/2000/svg";
const element = (tag, cls, text) => {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
};
const svgElement = (tag, attrs) => {
  const node = document.createElementNS(NS, tag);
  for (const [key, value] of Object.entries(attrs))
    node.setAttribute(key, value);
  return node;
};
const COMPACT_BORDER = 8;
const ARTWORK_STROKE_MARGIN = 2;
const MAX_COMPACT_BOND_LENGTH = 27;
const DEFAULT_DRAWING_BOND_LENGTH = 45;

let moleculeChooserSequence = 0;
export function createMoleculeChooser(molecules, ids, current, onSelect, onPreview, button) {
  button.type = "button";
  button.setAttribute("aria-label", "Choose molecule");
  button.setAttribute("aria-expanded", "false");
  const menu = element("nav", "view-group-menu molecule-chooser-menu");
  menu.id = "molecule-chooser-" + ++moleculeChooserSequence;
  menu.setAttribute("popover", "auto");
  menu.setAttribute("aria-label", "Choose molecule");
  button.setAttribute("aria-controls", menu.id);
  button.setAttribute("popovertarget", menu.id);
  const rows = ids.map(id => {
    const row = element("button", "molecular-evidence-row molecule-choice");
    const arrow = element("span", "evidence-row-arrow", "↗");
    arrow.setAttribute("aria-hidden", "true");
    row.append(element("span", "evidence-row-title", molecules[id].title), arrow);
    row.type = "button";
    if (id === current) row.setAttribute("aria-current", "true");
    row.onpointerenter = event => {if (event.pointerType === "mouse") onPreview(id);};
    row.onfocus = () => onPreview(id);
    row.onclick = () => {menu.hidePopover(); onSelect(id);};
    menu.append(row);
    return row;
  });
  menu.onpointerleave = event => {if (event.pointerType === "mouse") onPreview(current);};
  const panel = document.getElementById("annotationList");
  let previousInert;
  const withinNavigation = target => button.contains(target) || menu.contains(target);
  const close = () => {
    const restoreFocus = menu.contains(document.activeElement);
    menu.hidePopover();
    if (restoreFocus) button.focus({preventScroll: true});
  };
  const position = () => {
    const r = panel.getBoundingClientRect();
    Object.assign(menu.style, {left: r.left + "px", top: r.top + "px", width: r.width + "px", height: r.height + "px"});
  };
  const resize = new ResizeObserver(position);
  const focusCurrent = () => rows[ids.indexOf(current)]?.focus({preventScroll: true});
  const open = () => {
    if (menu.matches(":popover-open")) {close(); return;}
    previousInert = panel.inert;
    panel.inert = true;
    menu.showPopover();
    position();
    resize.observe(panel);
    focusCurrent();
    rows[ids.indexOf(current)]?.scrollIntoView({block: "nearest"});
  };
  button.onclick = event => {event.preventDefault(); open();};
  button.onkeydown = event => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    const expanded = menu.matches(":popover-open");
    if (event.key !== "ArrowDown" && !(event.key === "Escape" && expanded)) return;
    event.preventDefault();
    event.stopPropagation();
    if (event.key === "Escape") close();
    else if (expanded) focusCurrent();
    else open();
  };
  menu.addEventListener("beforetoggle", event => {
    if (event.newState === "closed") {
      resize.disconnect();
      panel.inert = previousInert;
      onPreview(current);
    }
  });
  menu.addEventListener("toggle", () => button.setAttribute("aria-expanded", String(menu.matches(":popover-open"))));
  menu.addEventListener("click", event => event.stopPropagation());
  menu.addEventListener("keydown", event => {
    event.stopPropagation();
    if (event.key === "Escape") {event.preventDefault(); close();}
    if (["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) {
      event.preventDefault();
      const at = rows.indexOf(document.activeElement);
      const next = event.key === "Home" ? 0 : event.key === "End" ? rows.length - 1 : (at + (event.key === "ArrowDown" ? 1 : -1) + rows.length) % rows.length;
      rows[next]?.focus();
    }
  });
  for (const surface of [button, menu]) surface.addEventListener("focusout", event => {
    if (event.relatedTarget && !withinNavigation(event.relatedTarget)) menu.hidePopover();
  });
  return menu;
}

export const isMolecularView = (view) =>
  ["molecules", "scheme"].includes(view?.kind);
// Whole-molecule evidence matches a molecule selection, not every atom in it.
export function matchesTargets(annotation, selected) {
  return (annotation.targets || []).some((t) =>
    selected.some(
      (s) =>
        s.molecule_id === t.molecule_id &&
        (s.group_id ? s.group_id === t.group_id : !s.atom_ids ||
          s.atom_ids.some((id) => t.atom_ids?.includes(id))),
    ),
  );
}

// Group for navigation only: retain the exact observations and entity paths.
export function molecularEvidenceGroups(session, targets, currentViewId, wholeOnly = false) {
  const groups = new Map();
  for (const annotation of session.annotations || []) {
    const matching = (annotation.targets || []).filter(t =>
      (!wholeOnly || (!t.atom_ids && !t.group_id)) && matchesTargets({targets:[t]}, targets));
    if (!matching.length) continue;
    const ids = new Set(matching.map(t => t.entity_id).filter(Boolean));
    const evidence = (annotation.evidence || []).filter(e => ids.has(e.entity_id));
    const labels = {exact:"Assigned", collective:"Group assignment", ambiguous:"Ambiguous assignment", "paired ambiguity":"Alternative assignment"};
    const status = [...new Set([
      ...evidence.map(e => labels[e.mode] || e.mode),
      ...(matching.some(t => !t.entity_id) ? ["Direct link"] : []),
    ])].join(" · ");
    const id = annotation.anchor.asset_id ? 'image:' + annotation.anchor.asset_id : 'dataset:' + annotation.anchor.dataset_id;
    if (!groups.has(id)) groups.set(id, {
      dataset: session.datasets.find(d => d.id === annotation.anchor.dataset_id),
      view: evidenceView(session.views, currentViewId, annotation),
      rows: [],
    });
    groups.get(id).rows.push({annotation, evidence, status});
  }
  return [...groups.values()];
}

// Summarise linked source identities, not duplicate tabs or molecule occurrences.
export function renderMolecularEvidenceSummary(parent, session, view, noteOptions = {}) {
  const ids = view.kind === "scheme" ? schemeMoleculeIDs(view) : view.molecule_ids || [];
  const groups = molecularEvidenceGroups(
    session,
    [...new Set(ids)].map(molecule_id => ({molecule_id})), view.id,
  );
  const labels = groups.map(group => group.view?.title || group.dataset?.label || "Evidence");
  const shown = [];
  for (const label of labels) {
    const short = label.length > 36 ? label.slice(0, 35) + "…" : label;
    if (shown.length === 4 || (shown.length && [...shown, short].join(" · ").length > 60)) break;
    shown.push(short);
  }
  if (shown.length < labels.length) shown.push("+" + (labels.length - shown.length));
  parent.append(evidenceSummary(document, {
    ...noteOptions,
    title: "Molecular evidence",
    view,
    prompt: groups.length ? "Select an atom or molecule to explore its evidence." : "No linked observations yet.",
    summary: shown.join(" · "),
    summaryTitle: labels.join(" · "),
    visible: true,
  }));
}

// Scope is a presentation filter: preserve original observations and selection targets.
export function molecularEvidenceScopes(session, targets, currentViewId) {
  const wholeTargets = [...new Set(targets.map(t => t.molecule_id))].map(molecule_id => ({molecule_id}));
  const ids = groups => new Set(groups.flatMap(g => g.rows.map(r => r.annotation.id)));
  const selected = ids(molecularEvidenceGroups(session, targets, currentViewId));
  const whole = ids(molecularEvidenceGroups(session, wholeTargets, currentViewId, true));
  const atomSelection = targets.some(t => t.atom_ids || t.group_id);
  const distinct = selected.size !== whole.size || [...selected].some(id => !whole.has(id));
  return {wholeTargets, atomSelection, selectedCount: selected.size, wholeCount: whole.size,
    show: selected.size > 0 && whole.size > 0 && distinct,
    fallback: atomSelection && selected.size === 0 && whole.size > 0};
}

// Transient drawing targets never become selection or evidence-filter state.
export function createEvidencePreview(onChange) {
  let timer, frame, targets = null, pointer = null;
  const cancel = () => { clearTimeout(timer); timer = undefined; };
  const apply = next => { if (targets !== next) { targets = next; onChange(); } };
  return {
    get targets() { return targets; },
    trackPointer(event) {
      pointer = event && event.pointerType !== "touch" ? {x: event.clientX, y: event.clientY} : null;
    },
    refresh(annotationAtPoint) {
      cancelAnimationFrame(frame);
      if (!pointer) return;
      // Resolve after the caller restores its source tab and scroll position,
      // but before paint. Hit testing also excludes hidden or covered cards.
      frame = requestAnimationFrame(() => {
        frame = undefined;
        cancel();
        apply(pointer ? annotationAtPoint(pointer)?.targets || null : null);
      });
    },
    enter(annotation, event) {
      cancel();
      // Layout-driven entry must agree with the card already under the mouse;
      // deliberate movement between cards retains the usual intent delay.
      if (pointer && pointer.x === event.clientX && pointer.y === event.clientY)
        apply(annotation.targets || []);
      else timer = setTimeout(() => apply(annotation.targets || []), 30);
    },
    leave() {
      cancel();
      timer = setTimeout(() => apply(null), 80);
    },
    reset() {
      cancel();
      if (frame !== undefined) cancelAnimationFrame(frame);
      frame = undefined;
      if (targets !== null) apply(null);
    },
  };
}

let evidenceIndexSequence = 0;
export function renderMolecularEvidenceIndex(parent, session, targets, currentViewId, onEvidence, spectrumView = false, wholeOnly = false, navigation = parent, preview = null) {
  const groups = molecularEvidenceGroups(session, targets, currentViewId, wholeOnly);
  const currentView = session.views.find(view => view.id === currentViewId);
  const showTabs = !spectrumView || currentView.series?.length > 1;
  const sourceName = group => ['image','table'].includes(group.view?.kind) ? group.view.title : spectrumView && currentView.series?.length > 1
    ? currentView.series.find(series => series.dataset_id === group.dataset.id)?.label || group.dataset.label || group.dataset.id
    : group.view?.series?.length === 1
    ? group.view.title : group.dataset?.label || group.dataset?.id;
  const pathText = row => [
    row.evidence.length ? "via " + row.evidence.map(e => e.label || e.entity_id).join("; ") : "",
    row.status,
  ].filter(Boolean).join(" · ");
  if (!groups.length) parent.append(element("p", "molecule-selection", spectrumView
    ? currentView.kind === 'image' ? "No linked observations in this image." : "No linked observations in this spectrum."
    : "No linked observations."));
  if (!groups.length) return 0;
  const id = "molecular-evidence-" + ++evidenceIndexSequence;
  const tabs = element("div", "molecular-evidence-tabs");
  tabs.setAttribute("role", "tablist");
  tabs.setAttribute("aria-label", "Evidence sources");
  if (showTabs) navigation.append(tabs);
  const controls = [], previewCards = new WeakMap();
  function select(index) {
    preview?.reset();
    controls.forEach(({heading, section}, i) => {
      heading.setAttribute("aria-selected", String(i === index));
      heading.tabIndex = i === index ? 0 : -1;
      section.hidden = i !== index;
    });
    preview?.refresh(point => previewCards.get(document.elementFromPoint(point.x, point.y)?.closest(".molecular-evidence-row")));
  }
  for (const [index, group] of groups.entries()) {
    const section = element("section", "molecular-evidence-source-group");
    section.id = id + "-panel-" + index;
    section.setAttribute("role", showTabs ? "tabpanel" : "group");
    const shortName = sourceName(group);
    const name = groups.filter(g => sourceName(g) === shortName).length > 1
      ? [viewTitle(group.view), group.view?.series?.length > 1 ? shortName : ""].filter(Boolean).join(" · ")
      : shortName;
    const heading = element("button", "molecule-evidence-source", name);
    heading.type = "button";
    heading.id = id + "-tab-" + index;
    heading.setAttribute("role", "tab");
    heading.setAttribute("aria-controls", section.id);
    if (showTabs) section.setAttribute("aria-labelledby", heading.id);
    else section.setAttribute("aria-label", "Linked observations");
    section.tabIndex = 0;
    heading.onclick = () => select(index);
    heading.onkeydown = event => {
      const next = event.key === "ArrowRight" ? (index + 1) % groups.length
        : event.key === "ArrowLeft" ? (index + groups.length - 1) % groups.length
        : event.key === "Home" ? 0 : event.key === "End" ? groups.length - 1 : null;
      if (next === null) return;
      event.preventDefault();
      select(next);
      controls[next].heading.focus();
    };
    controls.push({heading, section});
    heading.title = viewTitle(group.view) || name;
    heading.setAttribute("aria-label", name + " · " + group.rows.length + (group.rows.length === 1 ? " observation" : " observations"));
    heading.append(element("span", "evidence-source-count", String(group.rows.length)));
    tabs.append(heading);
    for (const row of group.rows) {
      const {annotation} = row;
      const coords = annotation.anchor.kind === 'table' ? 'Table measurements' : annotation.anchor.asset_id ? '' : Object.entries(annotation.anchor.coordinates).map(([axis, values]) => {
        const config = group.dataset?.axes?.[axis];
        const label = Object.keys(annotation.anchor.coordinates).length > 1 ? (config?.label || axis) + " " : "";
        return label + values.map(format).join("–") + (config?.unit ? " " + config.unit : "");
      }).join(" · ");
      const button = element("button", "molecular-evidence-row");
      button.style.color = annotationAppearance(annotation.classification).textColor;
      button.type = "button";
      button.title = [annotation.anchor.kind === "table" ? "Show in table" : annotation.anchor.asset_id ? "Show in image" : "Show in spectrum", pathText(row)].filter(Boolean).join(" · ");
      if (coords) button.append(element("span", "evidence-row-coordinates", coords));
      button.append(element("span", "evidence-row-title", annotation.title));
      const uncertainty = [...new Set(row.evidence.map(e =>
        e.mode === "ambiguous" ? "Ambiguous assignment" : e.mode === "paired ambiguity" ? "Alternative assignment"
          : e.mode === "collective" && targets.some(t => t.atom_ids?.length === 1) ? "Group assignment" : ""
      ).filter(Boolean))].join(" · ");
      if (uncertainty) button.append(element("span", "evidence-row-status", uncertainty));
      const arrow = element("span", "evidence-row-arrow", "↗");
      arrow.setAttribute("aria-hidden", "true");
      button.append(arrow);
      if (preview) {
        previewCards.set(button, annotation);
        button.onpointerenter = event => { if (event.pointerType !== "touch") preview.enter(annotation, event); };
        button.onpointerleave = () => preview.leave();
        button.onpointercancel = () => preview.reset();
      }
      button.onclick = () => { preview?.reset(); onEvidence(annotation); };
      section.append(button);
    }
    parent.append(section);
  }
  select(Math.max(0, groups.findIndex(group => group.view?.id === currentViewId)));
  return groups.length;
}

// Display labels for the existing atom/group selectors.
function atomDisplayLabel(atom) {
  return atom ? atom.element + atom.id.replace(/^a(?=\d+$)/, "") : "Atom";
}

export function molecularEvidenceTargets(session, targets, atomIds = null, moleculeId = null) {
  return targets.filter(target => !atomIds?.length || !moleculeId || target.molecule_id === moleculeId).map(target => {
    if (!target.atom_ids || target.group_id) return target;
    const attached = session.molecules[target.molecule_id].atoms.filter(atom =>
      atom.element === "H" && atom.bonded_to?.some(id => target.atom_ids.includes(id))
    ).map(atom => atom.id);
    const ids = [...new Set([...target.atom_ids, ...attached])];
    return {...target, atom_ids: atomIds?.length && atomIds.every(id => ids.includes(id)) ? [...atomIds] : ids};
  });
}

const atomIDOrder = (a, b) => a.localeCompare(b, "en", {numeric: true});
function hydrogenParent(molecule, atom) {
  const parents = molecule.atoms.filter(a => a.element !== "H" && atom.bonded_to?.includes(a.id));
  return parents.length === 1 ? parents[0] : null;
}
function hydrogenChoiceLabel(molecule, atomIds) {
  const atoms = atomIds.map(id => molecule.atoms.find(a => a.id === id));
  const parent = hydrogenParent(molecule, atoms[0]);
  const number = parent?.id.match(/^a(\d+)$/)?.[1];
  if (!number || atoms.some(a => hydrogenParent(molecule, a)?.id !== parent.id))
    return atoms.map(atomDisplayLabel).join("/");
  const siblings = molecule.atoms.filter(a => a.element === "H" && hydrogenParent(molecule, a)?.id === parent.id)
    .map(a => a.id).sort(atomIDOrder);
  if (atomIds.length === siblings.length) return "H" + number;
  // Suffixes follow stable atom IDs, not evidence order or stereochemistry.
  return atomIds.map(id => "H" + number + String.fromCharCode(97 + siblings.indexOf(id))).join("/");
}

// Group only identical observation/entity links, never infer chemical equivalence.
export function molecularSiteChoices(session, target) {
  const molecule = session.molecules[target.molecule_id];
  const ids = molecularEvidenceTargets(session, [target])[0].atom_ids;
  const choices = [], hydrogens = new Map();
  for (const id of [...ids].sort(atomIDOrder)) {
    const atom = molecule.atoms.find(atom => atom.id === id);
    const choice = {atomIds: [id], label: atomDisplayLabel(atom)};
    if (atom.element === "H") {
      const links = (session.annotations || []).flatMap(annotation =>
        (annotation.targets || []).filter(t => t.molecule_id === target.molecule_id && t.atom_ids?.includes(id))
          .map(t => JSON.stringify([annotation.id, t.entity_id || null]))
      );
      const parent = hydrogenParent(molecule, atom);
      const key = JSON.stringify([parent?.id || id, [...new Set(links)].sort()]);
      const shared = hydrogens.get(key);
      if (shared) {
        shared.atomIds.push(id);
        continue;
      }
      hydrogens.set(key, choice);
    }
    choices.push(choice);
  }
  for (const choice of choices) {
    if (molecule.atoms.find(a => a.id === choice.atomIds[0]).element === "H")
      choice.label = hydrogenChoiceLabel(molecule, choice.atomIds);
  }
  return choices;
}

// Collapse identical navigation results, not chemical identities or assignments.
export function evidenceSiteChoices(session, target, annotations) {
  const groups = new Map();
  for (const choice of molecularSiteChoices(session, target)) {
    const ids = annotations.filter(annotation => matchesTargets(annotation,
      [{molecule_id: target.molecule_id, atom_ids: choice.atomIds}])).map(annotation => annotation.id);
    if (!ids.length) continue;
    const key = JSON.stringify([...new Set(ids)].sort());
    const previous = groups.get(key);
    if (previous) {
      previous.atomIds.push(...choice.atomIds);
      previous.label += " / " + choice.label;
    } else groups.set(key, {...choice, atomIds: [...choice.atomIds]});
  }
  return [...groups.values()];
}

let evidenceChooserSequence = 0;
export function createEvidenceChooser(choices) {
  const rows = [...choices.children];
  const current = rows.find(row => row.getAttribute("aria-pressed") === "true");
  const label = current?.textContent || "Selection";
  const button = element("button", "molecule-site-chip molecular-scope-trigger");
  button.type = "button";
  if (!["Selection", "All evidence"].includes(label)) button.append(element("span", "", label));
  button.append(element("span", "group-menu-chevron", "▾"));
  button.title = "Evidence scope: " + label;
  button.setAttribute("aria-label", "Evidence scope: " + label);
  button.setAttribute("aria-expanded", "false");
  const menu = element("nav", "view-group-menu molecular-scope-menu");
  menu.id = "evidence-scope-" + ++evidenceChooserSequence;
  menu.setAttribute("popover", "auto");
  menu.setAttribute("aria-label", "Choose evidence scope");
  button.setAttribute("aria-controls", menu.id);
  let hoverOpened = false;
  const within = target => button.contains(target) || menu.contains(target);
  const close = () => {
    const restoreFocus = menu.contains(document.activeElement);
    if (menu.matches(":popover-open")) menu.hidePopover();
    button.setAttribute("aria-expanded", "false");
    hoverOpened = false;
    if (restoreFocus) button.focus({preventScroll: true});
  };
  const focusCurrent = () => (current || rows[0])?.focus({preventScroll: true});
  const open = (hover = false) => {
    if (menu.matches(":popover-open")) {
      if (!hover && hoverOpened) {hoverOpened = false; focusCurrent();}
      else if (!hover) close();
      return;
    }
    hoverOpened = hover;
    menu.showPopover();
    const r = button.getBoundingClientRect();
    menu.style.minWidth = r.width + "px";
    const below = window.innerHeight - r.bottom - 8, above = r.top - 8;
    menu.style.maxHeight = Math.max(40, Math.min(320, Math.max(below, above))) + "px";
    menu.style.left = Math.max(7, Math.min(r.left, window.innerWidth - menu.offsetWidth - 7)) + "px";
    menu.style.top = (menu.offsetHeight <= below || below >= above ? r.bottom : Math.max(7, r.top - menu.offsetHeight)) + "px";
    button.setAttribute("aria-expanded", "true");
    if (!hover) focusCurrent();
  };
  for (const row of rows) {
    row.className = "group-menu-choice";
    if (row === current) row.setAttribute("aria-current", "true");
    const select = row.onclick;
    row.onclick = () => {close(); select();};
    menu.append(row);
  }
  button.onclick = () => open();
  button.onpointerenter = event => {if (event.pointerType === "mouse") open(true);};
  button.onkeydown = event => {
    if (event.key === "ArrowDown") {event.preventDefault(); event.stopPropagation(); if (!menu.matches(":popover-open")) open(); focusCurrent();}
    if (event.key === "Escape") {event.preventDefault(); event.stopPropagation(); close();}
  };
  menu.onkeydown = event => {
    event.stopPropagation();
    if (event.key === "Escape") {event.preventDefault(); close(); button.focus();}
    if (["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) {
      event.preventDefault();
      const at = rows.indexOf(document.activeElement);
      const next = event.key === "Home" ? 0 : event.key === "End" ? rows.length - 1
        : (at + (event.key === "ArrowDown" ? 1 : -1) + rows.length) % rows.length;
      rows[next]?.focus();
    }
  };
  for (const surface of [button, menu]) {
    surface.onpointerleave = event => {if (event.pointerType === "mouse" && !within(event.relatedTarget)) close();};
    surface.onfocusout = event => {if (event.relatedTarget && !within(event.relatedTarget)) close();};
  }
  menu.addEventListener("beforetoggle", event => {if (event.newState === "closed") {button.setAttribute("aria-expanded", "false"); hoverOpened = false;}});
  choices.replaceChildren(button, menu);
  return choices;
}

export function renderMoleculeInformation(parent, session, targets, selection = null, spectrumView = false, navigation = null) {
  const headings = new Map();
  for (const target of targets) {
    const molecule = session.molecules[target.molecule_id];
    const section = element("section", "molecule-information");
    const header = element("div", "molecule-information-header");
    const site = selection && target.atom_ids?.length && !target.group_id
      ? molecularEvidenceTargets(session, [target])[0].atom_ids : null;
    const siteChoices = site
      ? evidenceSiteChoices(session, target, selection.annotations ?? session.annotations ?? []) : [];
    const showScope = !spectrumView && selection?.showScope && target === targets.at(-1);
    const showAll = !spectrumView && site && selection.onAll
      && (session.annotations || []).some(annotation =>
        annotation.targets?.some(link => link.molecule_id === target.molecule_id));
    const showChoices = siteChoices.length > 1 || (showScope && siteChoices.length > 0);
    const name = molecule.title + (site ? (showChoices || !siteChoices.length ? "" : " · " + siteChoices[0].label) : target.atom_ids ? " · " + target.atom_ids.map(id => atomDisplayLabel(molecule.atoms.find(atom => atom.id === id))).join(", ") : target.group_id ? " · " + (molecule.groups?.[target.group_id]?.label || target.group_id) : "");
    const heading = element("h3", "spectrum-compact-heading", name);
    if (site) heading.title = name;
    if (!spectrumView) {
      header.append(heading);
      headings.set(target.molecule_id, heading);
    }
    if (showChoices || showScope || showAll) {
      const choices = element("div", "molecule-site-chips");
      choices.setAttribute("role", "group");
      choices.setAttribute("aria-label", "Evidence for selected atoms");
      const combinedActive = !selection.wholeEvidence && !selection.allEvidence && !selection.atomIds;
      const combined = element("button", "molecule-site-chip", site ? "Selection" : "All evidence");
      combined.type = "button";
      combined.title = site ? "All evidence for the selected atoms and their attached hydrogens." : "All evidence associated with this molecule.";
      combined.setAttribute("aria-pressed", String(combinedActive));
      combined.onclick = () => { if (!combinedActive) selection.onSelect(null, null, null); };
      if (site && !spectrumView) choices.append(combined);
      for (const {atomIds, label} of siteChoices.length > 1 ? siteChoices : []) {
        const key = atomIds.join(",");
        const active = !selection.wholeEvidence && !selection.allEvidence && (!selection.moleculeId || selection.moleculeId === target.molecule_id) && selection.atomIds?.join(",") === key;
        const button = element("button", "molecule-site-chip", label);
        button.type = "button";
        button.setAttribute("data-site-atom", key);
        button.setAttribute("data-site-molecule", target.molecule_id);
        button.setAttribute("aria-label", "Show evidence for " + label);
        button.title = "Atom IDs: " + atomIds.join(", ")
          + (atomIds.length > 1 ? " · shared evidence" : "")
          + (molecule.atoms.find(a => a.id === atomIds[0]).element === "H" ? ". Display labels do not specify stereochemistry." : ".");
        button.setAttribute("aria-pressed", String(active));
        if (spectrumView) button.title += " Click again to show all evidence in this spectrum.";
        button.onclick = () => {
          if (spectrumView || !active) selection.onSelect(active ? null : atomIds, key, target.molecule_id);
        };
        choices.append(button);
      }
      if (showScope) {
        const button = element("button", "molecule-site-chip", "Molecule");
        button.type = "button";
        button.title = "Evidence assigned directly to the molecule, excluding atom and group assignments.";
        button.setAttribute("data-evidence-scope", "molecule");
        button.setAttribute("aria-pressed", String(selection.wholeEvidence));
        button.onclick = selection.onScope;
        choices.append(button);
      }
      if (showAll) {
        const all = element("button", "molecule-site-chip", "All evidence");
        all.type = "button";
        all.title = "Every observation associated with this molecule.";
        all.setAttribute("aria-pressed", String(selection.allEvidence === target.molecule_id));
        all.onclick = () => selection.onAll(target.molecule_id);
        choices.append(all);
      }
      if (!site && !spectrumView) choices.append(combined);
      (navigation && !spectrumView ? navigation : header).append(navigation && !spectrumView ? createEvidenceChooser(choices) : choices);
    }
    if (header.children.length) section.append(header);
    if (section.children.length) parent.append(section);
  }
  return headings;
}

// User selections retain exact atom IDs or an explicit whole-molecule target.
export function selectMolecularAtom(targets, moleculeId, atomId, additive = false) {
  const next = {molecule_id: moleculeId, ...(atomId ? {atom_ids: [atomId]} : {})};
  if (!additive) return [next];
  const result = targets.map(target => ({molecule_id: target.molecule_id,
    ...(target.atom_ids ? {atom_ids: [...target.atom_ids]} : {})}));
  const index = result.findIndex(target => target.molecule_id === moleculeId);
  if (index < 0) return [...result, next];
  const previous = result[index];
  if (!atomId) {
    if (!previous.atom_ids) result.splice(index, 1);
    else result[index] = next;
  } else {
    // Clicking a specific atom narrows a whole-molecule selection to that atom.
    const ids = new Set(previous.atom_ids || []);
    if (ids.has(atomId)) ids.delete(atomId); else ids.add(atomId);
    if (ids.size) result[index] = {molecule_id: moleculeId, atom_ids: [...ids]};
    else result.splice(index, 1);
  }
  return result;
}

// Fit artwork and atom hit circles directly, independent of the renderer's canvas.
export function compactMoleculeViewBox(bounds, width, height, bondLength = DEFAULT_DRAWING_BOND_LENGTH) {
  const availableWidth = width - 2 * COMPACT_BORDER;
  const availableHeight = height - 2 * COMPACT_BORDER;
  if (!(availableWidth > 0 && availableHeight > 0 && bounds.width > 0 && bounds.height > 0)) return null;
  // Include strokes around getBBox; cap bond size so small solvents stay proportionate.
  const scale = Math.min(
    availableWidth / (bounds.width + 2 * ARTWORK_STROKE_MARGIN),
    availableHeight / (bounds.height + 2 * ARTWORK_STROKE_MARGIN),
    MAX_COMPACT_BOND_LENGTH / bondLength,
  );
  const w = width / scale, h = height / scale;
  return {x: bounds.x + bounds.width / 2 - w / 2, y: bounds.y + bounds.height / 2 - h / 2, width: w, height: h};
}

function drawingBondLength(molecule) {
  const atoms = new Map(molecule.atoms.filter(a => a.visible !== false).map(a => [a.id, a]));
  const lengths = molecule.bonds.flatMap(b => {
    const [a, c] = b.atoms.map(id => atoms.get(id));
    return a && c ? [Math.hypot(a.x - c.x, a.y - c.y)] : [];
  }).filter(n => n > 0).sort((a, b) => a - b);
  return lengths.length ? lengths[Math.floor(lengths.length / 2)] : DEFAULT_DRAWING_BOND_LENGTH;
}

export function createMoleculeViewer({
  compact,
  overview,
  onSelect,
  contextTargets,
  collectionMode = () => false,
  viewNoteOptions = () => ({}),
  onEvidence,
}) {
  const conformers = new Set();
  const cardDrawings = new WeakMap();
  const compactArtwork = new WeakMap();
  let compactSVG;
  const fitCompact = () => {
    const drawing = compactArtwork.get(compactSVG);
    if (!drawing || !compactSVG.isConnected) return;
    const style = getComputedStyle(compactSVG);
    const width = compactSVG.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
    const height = compactSVG.clientHeight - parseFloat(style.paddingTop) - parseFloat(style.paddingBottom);
    const vb = compactMoleculeViewBox(drawing.group.getBBox(), width, height, drawing.bondLength);
    if (vb) compactSVG.setAttribute("viewBox", [vb.x, vb.y, vb.width, vb.height].join(" "));
  };
  const compactResize = new ResizeObserver(fitCompact);
  const watchCompact = () => {
    compactResize.disconnect();
    compactSVG = compact.querySelector("svg.molecule-drawing");
    if (compactArtwork.has(compactSVG)) {
      compactResize.observe(compactSVG);
      fitCompact();
    }
  };
  let session,
    view,
    current,
    targets = [],
    evidenceAtoms = null,
    evidenceMoleculeId = null,
    wholeEvidence = false,
    allEvidenceMolecule = null,
    rendered = "",
    stage,
    linkedSelection = false;
  const evidencePreview = createEvidencePreview(() => highlight());
  // Boundary events precede pointermove, so a real entry still has the prior
  // position here. Keep this position through inspector rebuilds and resets.
  document.addEventListener("pointermove", evidencePreview.trackPointer, {passive: true});
  document.addEventListener("pointerdown", evidencePreview.trackPointer, {passive: true});
  document.addEventListener("pointerout", event => {
    if (!event.relatedTarget) evidencePreview.trackPointer(null);
  });
  function card(id, small = false, occurrence = null, choices = []) {
    const molecule = session.molecules[id];
    const box = element("section", "molecule-card" + (small ? " compact" : ""));
    box.dataset.moleculeId = id;
    const title = element("button", "molecule-name", molecule.title);
    if (!small) title.onclick = event => pick(id, undefined, event.shiftKey);
    const representation =
      occurrence?.representation ?? view.representation ?? "2d";
    const header = small ? element("div", "molecule-header") : box;
    header.append(title);
    if (small) box.append(header);
    if (small && choices.length > 0) {
      // Overlapping hidden captions reserve the tallest wrapped label at this width.
      // This keeps both previews and committed choices in the same drawing viewport.
      const captionSize = element("div", "molecule-caption-size");
      captionSize.setAttribute("aria-hidden", "true");
      for (const choice of choices) captionSize.append(element("span", "molecule-name", session.molecules[choice].title));
      header.append(captionSize);
      let shown = id, original, previewDrawing;
      const preview = next => {
        if (next === shown || !box.isConnected) return;
        // Retain the original drawing, including its 3D orientation, until a choice is made.
        original ??= {title: molecule.title, body: [...box.children].filter(child => child !== header)};
        if (previewDrawing) {
          previewDrawing.destroy();
          conformers.delete(previewDrawing);
          previewDrawing = null;
        }
        let content = original;
        if (next !== id) {
          const replacement = card(next, true);
          previewDrawing = cardDrawings.get(replacement);
          content = {title: session.molecules[next].title, body: [...replacement.children].filter(child => !child.classList.contains("molecule-header"))};
        }
        title.textContent = content.title;
        for (const child of [...box.children]) if (child !== header) child.remove();
        header.before(...content.body);
        box.dataset.moleculeId = next;
        shown = next;
        watchCompact();
        highlight();
      };
      const chooser = createMoleculeChooser(session.molecules, choices, id, next => {
        current = next;
        render();
        compact.querySelector("button.molecule-name")?.focus({preventScroll: true});
      }, preview, title);
      header.append(chooser);
    }
    if (representation === "3d" && molecule.geometry) {
      const drawing = createConformerDrawing(molecule, {
        orientation: occurrence?.orientation,
        onPick: (atom, additive) => {
          if (atom) pick(id, atom, additive);
          else if (!additive) clear();
        },
        onSelectMolecule: additive => pick(id, undefined, additive),
        onRender: () => highlight(),
      });
      conformers.add(drawing);
      cardDrawings.set(box, drawing);
      box.append(drawing.element);
      if (small) box.append(header);
      return box;
    }
    const drawing = resolveMoleculeDrawing(molecule, occurrence, representation);
    const graphic = new DOMParser().parseFromString(
      drawing.svg,
      "image/svg+xml",
    ).documentElement;
    const svg = document.importNode(graphic, true);
    themeDrawing(svg);
    svg.removeAttribute("width");
    svg.removeAttribute("height");
    svg.classList.add("molecule-drawing");
    svg.setAttribute("role", "group");
    svg.setAttribute("aria-label", molecule.title + ": select an atom; double-click for the whole molecule; Shift-click to add or remove");
    const layer = svgElement("g", { class: "atom-targets" });
    for (const atom of drawing.atoms.filter((a) => a.visible !== false)) {
      const hit = svgElement("circle", {
        cx: atom.x,
        cy: atom.y,
        r: 10,
        class: "atom-target",
        tabindex: 0,
        role: "button",
        "data-molecule-id": id,
        "data-atom-id": atom.id,
        "data-projected-atoms": JSON.stringify([
          atom.id,
          ...drawing.atoms
            .filter(
              (a) => a.visible === false && a.bonded_to?.includes(atom.id),
            )
            .map((a) => a.id),
        ]),
        "aria-label": `${molecule.title}: ${atom.element} ${atom.id}${atom.map_number ? ` (map ${atom.map_number})` : ""}`,
      });
      const hint = svgElement("title", {});
      hint.textContent = hit.getAttribute("aria-label") + " · Double-click for the whole molecule · Shift-click to add or remove";
      hit.append(hint);
      hit.onclick = (event) => pick(id, atom.id, event.shiftKey);
      hit.ondblclick = (event) => {
        event.preventDefault();
        pick(id, undefined, event.shiftKey);
      };
      hit.onkeydown = (event) => {
        if (["Enter", " "].includes(event.key)) {
          event.preventDefault();
          pick(id, atom.id, event.shiftKey);
        }
      };
      layer.append(hit);
    }
    svg.prepend(createMoleculeHighlight(drawing.atoms.filter(atom => atom.visible !== false), drawing.bonds));
    svg.append(layer);
    if (small) {
      const group = svgElement("g", {class: "compact-molecule-artwork"});
      group.append(...svg.childNodes);
      svg.append(group);
      compactArtwork.set(svg, {group, bondLength: drawingBondLength(drawing)});
    }
    box.append(svg);
    if (small) box.append(header);
    return box;
  }
  function highlight() {
    const selection = selectedTargets(), previewTargets = evidencePreview.targets;
    const displayedTargets = previewTargets ?? selection;
    for (const root of [compact, overview]) {
      for (const card of root.querySelectorAll(".molecule-card")) {
        card.classList.toggle("whole-molecule-selected", displayedTargets.some(
          target => target.molecule_id === card.dataset.moleculeId && !target.atom_ids && !target.group_id,
        ));
      }
      for (const atom of root.querySelectorAll(".atom-target")) {
        const matches = candidates => candidates.some(
            (t) =>
              t.molecule_id === atom.dataset.moleculeId &&
              (!t.atom_ids ||
                t.atom_ids.some((id) =>
                  JSON.parse(
                    atom.dataset.projectedAtoms ||
                      JSON.stringify([atom.dataset.atomId]),
                  ).includes(id),
                )),
          );
        atom.classList.toggle("selected", matches(displayedTargets));
        atom.setAttribute("aria-pressed", matches(selection));
      }
    }
  }
  // Evidence filtering does not change the molecular site used by the heading.
  function evidenceTargets() {
    if (allEvidenceMolecule) return [{molecule_id: allEvidenceMolecule}];
    return molecularEvidenceTargets(session, targets, evidenceAtoms, evidenceMoleculeId);
  }
  function selectedTargets() {
    if (wholeEvidence) return [...new Set(targets.map(target => target.molecule_id))].map(molecule_id => ({molecule_id}));
    return allEvidenceMolecule || evidenceAtoms ? evidenceTargets() : targets;
  }
  function renderEvidence(details) {
    evidencePreview.reset();
    if (!targets.length) {
      renderMolecularEvidenceSummary(details, session, view, viewNoteOptions());
      return;
    }
    const spectrumView = !isMolecularView(view);
    const annotations = annotationsForView(session, view);
    const scopedSession = {...session, annotations};
    const scopes = molecularEvidenceScopes(session, molecularEvidenceTargets(session, targets), view.id);
    const previousWholeEvidence = wholeEvidence;
    if (spectrumView || !scopes.show) wholeEvidence = false;
    if (!spectrumView && scopes.fallback && !allEvidenceMolecule) wholeEvidence = true;
    if (wholeEvidence !== previousWholeEvidence) highlight();
    const header = spectrumView ? details : element("div", "molecular-evidence-header-card");
    if (!spectrumView) details.append(header);
    const navigation = element("div", "molecular-evidence-navigation");
    const headings = renderMoleculeInformation(header, session, targets, linkedSelection ? null : {
      annotations: spectrumView ? annotations : session.annotations,
      onAll: showAllEvidence,
      allEvidence: allEvidenceMolecule,
      atomIds: evidenceAtoms,
      moleculeId: evidenceMoleculeId,
      showScope: scopes.show,
      wholeEvidence,
      onScope() {
        showMoleculeEvidence();
        details.querySelector('.molecular-scope-trigger')?.focus();
      },
      onSelect(ids, key, moleculeId) {
        wholeEvidence = false;
        allEvidenceMolecule = null;
        evidenceAtoms = ids;
        evidenceMoleculeId = moleculeId;
        highlight();
        onSelect(selectedTargets());
        // The inspector is rebuilt by onSelect; retain focus on its navigation control.
        if (spectrumView) {
          [...details.querySelectorAll(".molecule-site-chip")]
            .find(button => button.getAttribute("data-site-atom") === key && button.getAttribute("data-site-molecule") === moleculeId)?.focus();
        } else details.querySelector('.molecular-scope-trigger')?.focus();
      },
    }, spectrumView, navigation);
    header.append(navigation);
    const evidence = spectrumView ? details : element("div", "molecular-evidence-content");
    if (!spectrumView) details.append(evidence);
    const sourceCount = renderMolecularEvidenceIndex(evidence, scopedSession, wholeEvidence ? scopes.wholeTargets : evidenceTargets(),
      view.id, onEvidence, spectrumView, wholeEvidence, navigation, evidencePreview);
    if (!spectrumView) renderMoleculeNotes({
      parent: details, header, evidence, headings, molecules: session.molecules,
      preview: evidencePreview, initiallyOpen: sourceCount === 0,
    });
  }

  function render() {
    evidencePreview.reset();
    const configured =
      view.molecule_ids ?? Object.keys(session.molecules || {});
    const ids = configured.length
      ? [...new Set([...configured, ...targets.map((t) => t.molecule_id)])]
      : [];
    if (!ids.includes(current)) current = ids[0];
    const signature = [
      session.revision,
      view.id,
      isMolecularView(view) ? "" : current,
      ids.join(","),
    ].join("/");
    if (signature === rendered) {
      highlight();
      return;
    }
    rendered = signature;
    compact.querySelector(".molecule-chooser-menu:popover-open")?.hidePopover();
    for (const c of conformers) c.destroy();
    conformers.clear();
    compactResize.disconnect();
    compactSVG = null;
    compact.replaceChildren();
    stage?.destroy();
    stage = null;
    overview.replaceChildren();
    const molecular = isMolecularView(view);
    compact.hidden = molecular || !ids.length;
    compact.parentElement.classList.toggle("has-molecules", !compact.hidden);
    if (!compact.hidden) compact.append(card(current, true, null, ids));
    watchCompact();
    if (molecular) {
      const scene = element("div", "");
      if (view.kind === "molecules") {
        scene.classList.add("molecule-collection");
        for (const id of view.molecule_ids) scene.append(card(id));
        stage = createMoleculeStage(overview, scene, (w, h) => {
          // Measure at natural text size; camera enlargement can only shrink labels.
          scene.style.setProperty("--molecule-label-scale", 1);
          // Caption height may grow, but every drawing retains the same fixed viewport.
          const rowHeight = Math.max(250, ...[...scene.querySelectorAll('.molecule-name')]
            .map(name => 220 + name.offsetHeight));
          const size = collectionLayout(view.molecule_ids.length, w, h, rowHeight);
          scene.style.gridAutoRows = rowHeight + 'px';
          scene.style.gridTemplateColumns = `repeat(${size.columns},360px)`;
          return size;
        });
      } else {
        const composed = createSchemeScene(view, session, card, pick);
        stage = createMoleculeStage(overview, composed.scene, composed.layout, {maxScale:1.4});
      }
    }
    highlight();
  }
  function showMoleculeEvidence() {
    if (wholeEvidence) return;
    wholeEvidence = true;
    allEvidenceMolecule = null;
    highlight();
    onSelect(selectedTargets());
  }
  function showAllEvidence(moleculeId) {
    if (allEvidenceMolecule === moleculeId) return;
    allEvidenceMolecule = moleculeId;
    wholeEvidence = false;
    highlight();
    onSelect(selectedTargets());
  }
  // Reset presentation filters together; the user's base selection is independent.
  function resetEvidenceScope() {
    wholeEvidence = false;
    allEvidenceMolecule = null;
    evidenceAtoms = null;
    evidenceMoleculeId = null;
  }
  function clear() {
    if (collectionMode()) return;
    targets = [];
    resetEvidenceScope();
    linkedSelection = false;
    highlight();
    onSelect(targets);
  }
  function clearEvidenceFilter() {
    if (!evidenceAtoms && !wholeEvidence && !allEvidenceMolecule) return;
    resetEvidenceScope();
    highlight();
    onSelect(selectedTargets());
  }
  // Stage drags suppress their click; 3D drawings handle clicks versus rotation.
  for (const root of [compact, overview]) root.addEventListener("click", event => {
    if (!event.shiftKey && !event.target.closest('button, select, input, textarea, a, [role="button"], .molecule-3d')) clear();
  });
  function pick(id, atom, additive = false) {
    additive ||= collectionMode();
    current = id;
    targets = selectMolecularAtom(additive ? (contextTargets?.() ?? (linkedSelection ? [] : selectedTargets())) : [], id, atom, additive);
    linkedSelection = false;
    resetEvidenceScope();
    // Updating highlights in place preserves keyboard focus on the selected atom.
    highlight();
    onSelect(selectedTargets(), additive);
  }
  return {
    update(next, nextView) {
      if (view?.id !== nextView.id) {
        resetEvidenceScope();
      }
      session = next;
      view = nextView;
      const visibleIDs =
        view.kind === "molecules"
          ? view.molecule_ids
          : view.kind === "scheme"
            ? schemeMoleculeIDs(view)
            : null;
      targets = targets.filter(
        (t) =>
          session.molecules?.[t.molecule_id] &&
          (!visibleIDs || visibleIDs.includes(t.molecule_id)),
      );
      render();
    },
    selectTargets(next, {linked = true} = {}) {
      linkedSelection = linked;
      resetEvidenceScope();
      targets = next || [];
      if (targets.length) current = targets[0].molecule_id;
      if (session && view) render();
    },
    get navigationState() {
      return structuredClone({targets, current, evidenceAtoms, evidenceMoleculeId, linkedSelection, wholeEvidence, allEvidenceMolecule});
    },
    restoreNavigation(snapshot) {
      ({targets, current, evidenceAtoms, evidenceMoleculeId, linkedSelection, wholeEvidence, allEvidenceMolecule} = structuredClone(snapshot));
      if (session && view) render();
    },
    resetEvidencePreview() {
      evidencePreview.reset();
      if (session) highlight();
    },
    fit: () => {
      stage?.fit();
      for (const c of conformers) c.fit();
    },
    zoom: (factor) => stage?.zoom(factor),
    renderEvidence,
    clearEvidenceFilter,
    get evidenceTargets() {
      // Derived molecular highlights must not feed back into spectrum selection.
      return linkedSelection ? [] : evidenceTargets();
    },
    get targets() {
      return selectedTargets();
    },
  };
}
