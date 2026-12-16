import {tableLocationsOverlap} from './table-model.mjs';
// Context is a bounded snapshot, not another copy of the report.
const MAX_RECORDS = 8, MAX_CHARS = 12000, MAX_TEXT = 1000;
function overlaps(selection, anchor) {
  if (!selection || !anchor) return false;
  if (selection.kind === 'regions') return selection.anchors.some(a => overlaps(a, anchor));
  if (selection.asset_id ? selection.asset_id !== anchor.asset_id :
    !selection.dataset_id || selection.dataset_id !== anchor.dataset_id) return false;
  if(selection.kind === 'table' || anchor.kind === 'table') return tableLocationsOverlap(selection,anchor);
  const axes = Object.entries(selection.coordinates || {});
  return axes.length > 0 && axes.every(([axis, range]) => {
    const other = anchor.coordinates?.[axis];
    return other?.length && Math.max(...range) >= Math.min(...other) && Math.max(...other) >= Math.min(...range);
  });
}
function pick(record, fields) {
  return Object.fromEntries(fields.filter(key => record[key] !== undefined).map(key => [key, record[key]]));
}
export function backgroundContext(context) {
  if (typeof context !== 'string') return {};
  return {context: context.length > MAX_TEXT ? context.slice(0, MAX_TEXT) + '…' : context,
    ...(context.length > MAX_TEXT ? {truncated_fields: ['context']} : {})};
}
function compact(record, fields) {
  const result = {id: record.id}, shortened = [];
  for (const key of fields) {
    const value = record[key];
    if (value === undefined) continue;
    if (typeof value === 'string') {
      result[key] = value.length > MAX_TEXT ? value.slice(0, MAX_TEXT) + '…' : value;
      if (value.length > MAX_TEXT) shortened.push(key);
    } else if (JSON.stringify(value).length <= 2000) result[key] = value;
    else shortened.push(key); // Never cut identifiers or partial assignment structures.
  }
  const background = backgroundContext(record.context);
  if (background.context !== undefined) result.context = background.context;
  if (background.truncated_fields) shortened.push('context');
  if (shortened.length) result.truncated_fields = shortened;
  return result;
}
export function selectionMolecule(session, target) {
  const molecule = session.molecules?.[target.molecule_id];
  const result = compact({id: target.molecule_id, ...molecule}, ['title']);
  if (target.atom_ids) {
    const atoms = new Map((molecule?.atoms || []).map(atom => [atom.id, atom]));
    result.selected_atoms = target.atom_ids.map(id => ({id, ...pick(atoms.get(id) || {}, ['element', 'label'])}));
  }
  return result;
}
export function selectionEvidence(session, selection) {
  const matches = (session.annotations || []).filter(row => selection.selected_annotation_id
    ? row.id === selection.selected_annotation_id
    : overlaps(selection.selected_anchor, row.anchor));
  const result = {observations: [], matched_count: matches.length, truncated: false};
  const entities = new Map((session.entities || []).map(row => [row.id, row]));
  for (const row of matches.slice(0, MAX_RECORDS)) {
    // Keep navigation and assignment scope, not expanded entity records. Projected
    // targets carry alternative IDs/indices, so ambiguous branches stay distinct.
    const links = (row.entities || []).map(link => ({
      ...pick(entities.get(link.entity_id) || {}, ['label', 'kind']),
      ...pick(row.evidence?.find(item => item.entity_id === link.entity_id) || {}, ['label', 'kind', 'mode']),
      ...pick(link, ['entity_id', 'axis']),
    }));
    const targets = row.targets?.map(target => pick(target,
      ['molecule_id', 'atom_ids', 'group_id', 'mode', 'entity_id', 'alternative_id', 'alternative_index']));
    const item = compact({...row, entities: links.length ? links : undefined, targets},
      ['title', 'summary', 'explanation', 'classification', 'entities', 'targets']);
    // Locations are exact and never shortened, including a directly clicked record.
    item.anchor = row.anchor;
    result.observations.push(item);
    if (JSON.stringify(result).length > MAX_CHARS) {result.observations.pop(); result.truncated = true; break;}
    if (item.truncated_fields) result.truncated = true;
  }
  if (result.observations.length < matches.length) result.truncated = true;
  return result;
}
// Only the serialized model payload is compacted. Internal selection values keep
// their complete identity for toggling, highlighting and independent removal.
export function selectionPayload(value) {
  const {selection_label, selected_annotation_title, selected_annotation_classification, molecular_targets, ...payload} = value;
  if (value.selected_annotation_id && value.evidence?.observations?.some(row => row.id === value.selected_annotation_id)) {
    payload.evidence = {...value.evidence, observations: value.evidence.observations.map(row => {
      if (row.id !== value.selected_annotation_id || !value.selected_anchor ||
          JSON.stringify(row.anchor) !== JSON.stringify(value.selected_anchor)) return row;
      const {anchor, ...observation} = row;
      return observation; // The exact selected_anchor already supplies this location.
    })};
  } else if (value.selected_annotation_id) {
    // If a record exceeded the evidence budget, retain its basic identification.
    payload.selected_annotation_title = selected_annotation_title;
    payload.selected_annotation_classification = selected_annotation_classification;
  }
  if (!value.selected_annotation_id && ['region', 'regions', 'table'].includes(value.selected_anchor?.kind) &&
      value.evidence && value.evidence.matched_count > value.evidence.observations.length) {
    payload.selection_note = `${value.evidence.observations.length} of ${value.evidence.matched_count} overlapping observations included. The question concerns the ${value.selected_anchor.kind === 'table' ? 'selected cells' : 'selected region'}, not just these observations; inspect further as needed.`;
  }
  return payload;
}
