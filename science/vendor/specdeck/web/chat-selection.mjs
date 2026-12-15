import {canonicalTableAreas} from './table-model.mjs';
// Ephemeral evidence snapshots; never stored as scientific observations.
export function selectionKey(value) {
  if (value.selected_annotation_id) return 'record:' + value.selected_annotation_id;
  const anchor = value.selected_anchor;
  return 'anchor:' + JSON.stringify(anchor ? {
    anchors: anchor.kind === 'regions' ? [...anchor.anchors].sort((a,b) => a.dataset_id.localeCompare(b.dataset_id)) : undefined,
    kind: anchor.kind, dataset_id: anchor.dataset_id, asset_id: anchor.asset_id, molecule_id: anchor.molecule_id,
    atom_ids: anchor.atom_ids?.slice().sort(),
    areas: anchor.kind === 'table' ? canonicalTableAreas(anchor.areas) : undefined,
    coordinates: anchor.coordinates && Object.fromEntries(Object.entries(anchor.coordinates).sort()),
  } : value.molecular_targets);
}
export function createChatSelection() {
  const items = new Map();
  return {
    values: () => [...items.values()],
    hasRecord: id => items.has('record:' + id),
    replace(values) { items.clear(); for (const value of values) items.set(selectionKey(value), structuredClone(value)); },
    select(value, {collect = false, toggle = true} = {}) {
      const key = selectionKey(value);
      if (!collect) items.clear();
      if (collect && toggle && items.has(key)) { items.delete(key); return false; }
      items.set(key, structuredClone(value)); return true;
    },
    removeRecord(id) { items.delete('record:' + id); },
  };
}
