// Groups organize views only; evidence and dataset identity remain report-wide.
export const MAX_GROUP_DEPTH = 8, MAX_GROUP_LABEL = 120;
export const groupKey = path => JSON.stringify(path || []);
export const viewTitle = view => [...(view?.group_path || []), view?.title].filter(Boolean).join(' · ');
export const validGroupPath = path => path === undefined || (Array.isArray(path) &&
  path.length <= MAX_GROUP_DEPTH && path.every(label => typeof label === 'string' &&
    label.length <= MAX_GROUP_LABEL && label.trim().length > 0 && label === label.trim()));
export function groupViews(views) {
  const make = path => ({path, key:groupKey(path), views:[], children:new Map(), count:0});
  const root=make([]), groups=new Map([[root.key,root]]);
  for (const view of views) {
    let node=root; node.count++;
    for (const label of view.group_path || []) {
      if (!node.children.has(label)) {
        const child=make([...node.path,label]); node.children.set(label,child); groups.set(child.key,child);
      }
      node=node.children.get(label); node.count++;
    }
    node.views.push(view);
  }
  return {root,groups};
}
// A view displays an anchor by source identity, never by label or zoom bounds.
export function viewDisplaysAnchor(view, anchor) {
  if (view?.kind === 'table') return anchor.kind === 'table' && anchor.dataset_id === view.dataset_id;
  if (view?.kind === 'image') return anchor.asset_id === view.asset_id;
  return !!view?.series?.some(series => series.dataset_id === anchor.dataset_id);
}
// Collection/scheme evidence remains report-wide; data views scope to their source.
export function annotationsForView(session, view) {
  if (view?.kind !== 'image' && view?.kind !== 'table' && !view?.series) return session.annotations || [];
  return (session.annotations || []).filter(annotation => viewDisplaysAnchor(view, annotation.anchor));
}
// Display selection never removes evidence. Explicit navigation reveals its target temporarily.
export function displayedAnnotationsForView(session, view, selectedId = null) {
  const rows = annotationsForView(session, view);
  if (view?.observation_ids === undefined) return rows;
  const ids = new Set(view.observation_ids);
  return rows.filter(row => ids.has(row.id) || row.id === selectedId);
}
export function observationSelectionError(view, annotations) {
  const ids = view.observation_ids;
  if (ids === undefined) return null;
  if (view.kind !== 'image' && view.kind !== 'table' && !Array.isArray(view.series)) return 'observation_ids is only supported on spectrum, image and table views';
  if (!Array.isArray(ids) || ids.some(id => typeof id !== 'string') || new Set(ids).size !== ids.length)
    return 'observation_ids must be an array of distinct observation IDs';
  const records = new Map(annotations.map(row => [row.id, row]));
  for (const id of ids) {
    const row = records.get(id);
    if (!row) return 'observation_ids: unknown observation "' + id + '"';
    if (!viewDisplaysAnchor(view, row.anchor)) return 'observation_ids: observation "' + id + '" does not belong to this view’s data';
  }
  return null;
}
export function evidenceView(views, currentId, annotation) {
  const matches = view => viewDisplaysAnchor(view, annotation.anchor);
  return views.find(view => view.id === currentId && matches(view)) || views.find(matches);
}
// Each menu page contains only the current group's immediate children.
export function groupChoices(node) {
  const choices=[...node.children.values()].map(child=>({node:child,label:child.path.at(-1)}));
  if(node.views.length && node.children.size) choices.unshift({node,label:'Overview',direct:true});
  return choices;
}
// Breadcrumbs expose siblings at each level, including direct parent views.
export function groupBreadcrumbs(tree, path = []) {
  const crumbs=[];let node=tree.root;
  while(node.children.size) {
    const child=node.children.get(path[node.path.length]);
    crumbs.push({node,label:child?.path.at(-1) || (node.views.length ? 'Overview' : 'Groups'),selected:child?.key || node.key});
    if(!child) break;
    node=child;
  }
  return crumbs;
}
export function groupDestination(node, rememberedId, views, direct=false) {
  const candidates=direct ? node.views : views.filter(v=>node.path.every((label,i)=>v.group_path?.[i]===label));
  return candidates.find(v=>v.id===rememberedId) || candidates[0];
}
export function submenuPosition(parent, row, width, height, viewport) {
  const right=parent.right, left=parent.left-width;
  return {
    left:Math.max(7,Math.min(right+width<=viewport.width-7 ? right : left,viewport.width-width-7)),
    top:Math.max(7,Math.min(row.top,viewport.height-height-7)),
  };
}
