// PDF-only assignment labels, placed using the native plot projection and font metrics.
// No changes to saved data or post-processing of the finished SVG.
export function assignmentLabels(input, {view, loaded, markers = [], contourSegments = [], frame: r, project, projectFor, text, textWidth, size, mm}) {
  const labels = [], warnings = [], parts = [], boxes = [];
  const markerBoxes = markers.map(p => [p.x-p.radius,p.y-p.radius,p.x+p.radius,p.y+p.radius]);
  if (input === undefined) return {svg: '', labels, warnings};
  if (!Array.isArray(input) || input.length > 500) throw Error('labels must be an array of at most 500 entries');
  const grid = view.kind === 'contour';
  for (const [index, v] of input.entries()) {
    const fail = message => {throw Error(`labels[${index}]: ${message}`);};
    if (!v || typeof v !== 'object' || Array.isArray(v)) fail('expected an object');
    for (const k of Object.keys(v)) if (!['x','y','text','dataset_id','color','offset_mm','leader'].includes(k)) fail('unknown field ' + k);
    if (!Number.isFinite(v.x) || (grid && !Number.isFinite(v.y)) || (!grid && v.y !== undefined)) fail(grid ? 'finite x and y required' : 'finite x required; y is derived from the trace');
    if (typeof v.text !== 'string' || !v.text.trim() || v.text.length > 120 || /[\u0000-\u001f\u007f]/u.test(v.text)) fail('text must contain 1–120 printable characters');
    if (v.color !== undefined && !['teal','grey'].includes(v.color) && !/^#[0-9a-fA-F]{6}$/.test(v.color)) fail('color must be teal, grey or #RRGGBB');
    if (v.leader !== undefined && typeof v.leader !== 'boolean') fail('leader must be boolean');
    const off = v.offset_mm ?? [0,0];
    if (!Array.isArray(off) || off.length !== 2 || off.some(n => !Number.isFinite(n) || Math.abs(n)>30)) fail('offset_mm must be two finite values within ±30 mm');
    const d = v.dataset_id === undefined ? (loaded.length === 1 ? loaded[0] : null) : loaded.find(d => d.id === v.dataset_id);
    if (!d) fail('specify a displayed dataset_id for labels on overlays');
    const proj = projectFor(d.id), ax = proj(v.x,'x');
    let ay;
    if (grid) ay = project(v.y,'y');
    else {
      let distance=Infinity, nearest=-1;
      for (let i=0; i<d.data.x.length; i++) if (Number.isFinite(d.data.y[i])) {
        const delta=Math.abs(d.data.x[i]-v.x);
        if (delta<distance) {distance=delta;nearest=i;}
      }
      if (nearest<0) fail('trace contains no finite signal samples');
      ay=proj(d.data.y[nearest],'y');
      // Lift above nearby peaks without changing the requested ppm anchor.
      for (let i=0; i<d.data.x.length; i++) if (Number.isFinite(d.data.y[i]) && Math.abs(proj(d.data.x[i],'x')-ax)<=size*.45) ay=Math.min(ay,proj(d.data.y[i],'y'));
    }
    if (![ax,ay].every(Number.isFinite)) fail('coordinates cannot be projected');
    if (ax<r.left || ax>r.left+r.width || (grid && (ay<r.top || ay>r.top+r.height))) {warnings.push(`Label "${v.text}" is outside the panel window and was omitted`); continue;}
    const w=textWidth(v.text,size,600), h=size*1.25;
    if (w>r.width-4) fail('label is wider than the panel; shorten it or use a wider panel');
    // Associate only a close marker on this dataset, not every marker under the label's width.
    const ownMarkers = grid ? [] : markers.filter(p => p.dataset_id === d.id && Math.abs(p.x-ax) <= size*.4);
    const own = ownMarkers.sort((a,b) => Math.abs(a.x-ax)-Math.abs(b.x-ax))[0];
    const rawTop = own ? Math.min(ay,own.y-own.radius) : ay;
    const top = r.top, bottom = r.top+r.height;
    const clampY = y => Math.max(top+h+2, Math.min(bottom-2,y));
    // Establish a visible resting baseline before offsets: tall clipped peaks cannot consume the offset range.
    const rest = grid ? clampY(ay-size*.5) : clampY(Math.max(top,Math.min(bottom,rawTop))-size*.45);
    let x=ax+mm(off[0])+(grid?size:0), y=clampY(rest+mm(off[1]));
    x=Math.max(r.left+w/2+2,Math.min(r.left+r.width-w/2-2,x));
    const intersects = b => x+w/2+2>b[0] && x-w/2-2<b[2] && y>b[1] && y-h<b[3];
    const coversContour = () => contourSegments.some(([x0,y0,x1,y1]) => {
      let lo=0,hi=1;
      for (const [p,q] of [[x0-x1,x0-(x-w/2-1)],[x1-x0,x+w/2+1-x0],[y0-y1,y0-(y-h-1)],[y1-y0,y+1-y0]]) {
        if (p===0) {if(q<0)return false;}
        else {const t=q/p;if(p<0)lo=Math.max(lo,t);else hi=Math.min(hi,t);}
      }
      return lo<=hi;
    });
    const blocked = () => boxes.some(intersects) || markerBoxes.some(intersects) || (grid && coversContour());
    // Keep x aligned with its signal. Search upward only while there is actual room.
    if (v.offset_mm === undefined && blocked()) {
      const origin = y;
      for (let step=1; step<=30; step++) {
        const candidates = [origin-step*h, origin+step*h].filter(v => v>=top+h+2 && v<=bottom-2);
        let free=false;
        for (const candidate of candidates) { y=candidate; if (!blocked()) {free=true; break;} }
        if (free) break;
        y=origin;
      }
    }
    if (boxes.some(intersects)) warnings.push(`Label "${v.text}" overlaps another label; adjust offset_mm`);
    if (markerBoxes.some(intersects)) warnings.push(`Label "${v.text}" overlaps an observation marker; adjust offset_mm`);
    if (grid && coversContour()) warnings.push(`Label "${v.text}" overlaps a contour; adjust offset_mm`);
    const box=[x-w/2,y-h,x+w/2,y]; boxes.push(box);
    const color=v.color==='grey'?'#8d877f':v.color==='teal'||v.color===undefined?'#0F766E':v.color;
    const leader=v.leader ?? (grid || Math.abs(x-ax)>size*.5 || Math.abs(y-rest)>size*.9);
    // Connect to the resting position above the marker, never through the diamond to the trace.
    if (leader) {
      const startY = grid ? ay : Math.max(top,Math.min(bottom,rawTop))-2;
      const dx=x-ax, sideways=Math.abs(dx)>w/2+2;
      const endX=sideways ? x-Math.sign(dx)*(w/2+2) : grid ? x : ax;
      const endY=sideways ? y-h*.4 : y+(y<startY?2:-h-2);
      if (Math.hypot(endX-ax,endY-startY)>2) parts.push(`<path d="M${ax},${startY}L${endX},${endY}" stroke="${color}" stroke-width="0.6" fill="none"/>`);
    }
    parts.push(text(v.text,x,y,size,color,{anchor:'middle',weight:600}));
    labels.push({...v,dataset_id:d.id,offset_mm:off,leader,resting_position:[ax,rest],position:[x,y],bounds:box});
  }
  return {svg: parts.length?`<g data-pdf-labels="assignments">${parts.join('')}</g>`:'',labels,warnings};
}
