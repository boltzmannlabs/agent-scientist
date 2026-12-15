// Shared by package validation and the browser. Never integrate display-reduced data.
const check = (ok, message) => { if (!ok) throw new Error(message); };
export function integrateTrace(x, y, bounds, baseline) {
  check(x.length === y.length && x.length >= 2, 'Integral needs a trace with at least two samples');
  const direction = Math.sign(x[1] - x[0]);
  check(direction && x.every((v, i) => Number.isFinite(v) && (!i || Math.sign(v - x[i-1]) === direction)),
    'Integral x must be strictly monotonic; split repeated or returning sweeps into separate traces');
  check(Array.isArray(bounds) && bounds.length === 2 && bounds.every(Number.isFinite), 'Integral needs two finite bounds');
  const [lo, hi] = [...bounds].sort((a,b) => a-b);
  const at = i => direction > 0 ? i : x.length - 1 - i;
  check(lo < hi && lo >= x[at(0)] && hi <= x[at(x.length-1)], 'Integral bounds must span a nonzero interval inside the trace');
  check(baseline && ['none','constant','linear'].includes(baseline.kind), 'Integral needs an explicit none, constant or linear baseline');
  let b0=0, b1=0;
  if (baseline.kind === 'constant') {
    check(Number.isFinite(baseline.value), 'Constant baseline needs a finite value');
    b0=b1=baseline.value;
  } else if (baseline.kind === 'linear') {
    check(Array.isArray(baseline.y) && baseline.y.length === 2 && baseline.y.every(Number.isFinite), 'Linear baseline needs y values at low and high x');
    [b0,b1]=baseline.y;
  }
  const coordinates=[], corrected=[];
  function append(v, signal) {
    if (coordinates.at(-1) === v) return;
    const base=b0+(b1-b0)*(v-lo)/(hi-lo);
    check(Number.isFinite(base) && Number.isFinite(signal-base), 'Integral baseline or signal overflow');
    coordinates.push(v); corrected.push(signal-base);
  }
  for (let i=1; i<x.length; i++) {
    const left=at(i-1), right=at(i), a=x[left], b=x[right];
    if (b <= lo || a >= hi) continue;
    check(Number.isFinite(y[left]) && Number.isFinite(y[right]), 'Integral crosses a gap; choose a complete interval');
    const sample=v=>y[left]+(y[right]-y[left])*(v-a)/(b-a);
    const l=Math.max(a,lo), r=Math.min(b,hi);
    append(l,sample(l)); append(r,sample(r));
  }
  const cumulative=[0];
  let area=0, compensation=0, absoluteArea=0;
  for(let i=1;i<coordinates.length;i++) {
    const increment=(corrected[i-1]+corrected[i])/2*(coordinates[i]-coordinates[i-1]);
    // Compensated summation retains small increments beside large ones.
    const adjusted=increment-compensation, sum=area+adjusted;
    compensation=(sum-area)-adjusted; area=sum;
    const left=corrected[i-1], right=corrected[i];
    if ((left<0 && right>0) || (left>0 && right<0)) {
      // Sum both triangles at a zero crossing, without cancelling them first.
      const high=Math.max(Math.abs(left),Math.abs(right)), ratio=Math.min(Math.abs(left),Math.abs(right))/high;
      absoluteArea+=(high/2)*((1+ratio*ratio)/(1+ratio))*(coordinates[i]-coordinates[i-1]);
    } else absoluteArea+=Math.abs(increment);
    check(Number.isFinite(area) && Number.isFinite(absoluteArea), 'Integral area overflow');
    cumulative.push(area);
  }
  return {x:coordinates,cumulative,area,absoluteArea};
}
function providedIntegral(settings, bounds) {
  check(Number.isFinite(settings.area), 'Provided integral needs a finite area');
  check(typeof settings.area_unit === 'string' || settings.area_unit === null, 'Provided integral needs area_unit (null if unknown)');
  check(typeof settings.method === 'string' && settings.method.trim(), 'Provided integral needs a method description');
  const result = {area:settings.area, x:[], cumulative:[], absoluteArea:Math.abs(settings.area), origin:'provided', method:settings.method, area_unit:settings.area_unit};
  if (settings.curve === undefined) return result;
  check(settings.curve && typeof settings.curve === 'object', 'Provided integral curve must be an object');
  const {x, cumulative} = settings.curve;
  check(Array.isArray(x) && Array.isArray(cumulative) && x.length >= 2 && x.length === cumulative.length && x.every(Number.isFinite) && cumulative.every(Number.isFinite),
    'Provided integral curve needs matching finite x and cumulative arrays');
  const lo=Math.min(...bounds), hi=Math.max(...bounds);
  check(x.every(v=>v>=lo && v<=hi), 'Provided integral curve lies outside its annotation bounds');
  // A cumulative curve can have an arbitrary offset. Only its change is the area.
  const relative=cumulative.map(v=>v-cumulative[0]);
  const extent=relative.reduce((m,v)=>Math.max(m,Math.abs(v)),Math.abs(settings.area));
  check(relative.every(Number.isFinite) && Math.abs(relative.at(-1)-settings.area)<=Math.max(Number.MIN_VALUE,extent*1e-8),
    'Provided integral curve endpoint change must match the supplied area');
  let ascending=true, descending=true, absoluteArea=0;
  for(let i=1;i<x.length;i++) {
    ascending &&= x[i]>=x[i-1]; descending &&= x[i]<=x[i-1];
    absoluteArea+=Math.abs(relative[i]-relative[i-1]);
  }
  check(Number.isFinite(absoluteArea), 'Provided integral curve overflow');
  return {...result,x:[...x],cumulative:relative,absoluteArea,curve_order:ascending?'ascending':descending?'descending':'path'};
}

export function measureIntegrals(annotations, datasets) {
  const results=new Map(), dataCache=new Map();
  for(const a of annotations) {
    if(a.integral === undefined) continue;
    const d=datasets.get(a.anchor?.dataset_id);
    check(d?.kind === 'trace' && a.anchor.kind === 'region' && a.anchor.coordinates.y === undefined,
      `${a.id}: integral requires an x-only region on a trace`);
    check(a.integral && typeof a.integral === 'object', `${a.id}: invalid integral settings`);
    const mode=a.integral.mode ?? 'computed';
    check(['computed','provided'].includes(mode), a.id+': integral mode must be computed or provided');
    let result;
    if(mode==='provided') result=providedIntegral(a.integral,a.anchor.coordinates.x);
    else {
      check(a.integral.method === undefined || a.integral.method === 'trapezoid', a.id+': use provided mode for another integration method');
      check(a.integral.area === undefined && a.integral.curve === undefined, a.id+': supplied areas and curves require provided mode');
      let data=dataCache.get(d.id);if(!data){data={x:d.data.x,y:d.data.y};dataCache.set(d.id,data);}
      const trace=integrateTrace(data.x,data.y,a.anchor.coordinates.x,a.integral.baseline);
      const unit=d.axes.x.unit === null || d.axes.y.unit === null ? null : [d.axes.y.unit,d.axes.x.unit].filter(Boolean).join(' · ');
      result={...trace,area_unit:unit,origin:'computed',method:'Signed trapezoidal integration'};
    }
    results.set(a.id,{id:a.id,dataset_id:d.id,...result});
  }
  for(const a of annotations) {
    const result=results.get(a.id), n=a.integral?.normalization;
    if(!result || n === undefined) continue;
    if(n?.mode === 'provided') {
      check(n.reference_id === undefined && Number.isFinite(n.value) && typeof n.unit==='string' && n.unit.trim() && typeof n.description==='string' && n.description.trim(),
        a.id+': provided normalization needs a finite value, unit and explanation, without reference_id');
      result.normalized_value=n.value; result.normalized_unit=n.unit; result.normalization_origin='provided';
      continue;
    }
    check(n?.mode === undefined || n.mode === 'reference', a.id+': normalization mode must be reference or provided');
    const ref=results.get(n?.reference_id);
    check(ref && ref.dataset_id === result.dataset_id, `${a.id}: normalization must reference an integral on the same dataset`);
    check(ref.area_unit === result.area_unit, a.id+': reference normalization needs matching area units; otherwise provide your normalization explicitly');
    check(Math.abs(ref.area)>Number.EPSILON*ref.absoluteArea*16 && ref.area!==0, `${a.id}: normalization reference has zero or cancelling area`);
    check(Number.isFinite(n.value) && n.value>0 && typeof n.unit==='string' && n.unit.trim() && typeof n.description==='string' && n.description.trim(),
      `${a.id}: normalization needs a positive reference value, unit and explanation`);
    result.normalized_value=result.area/ref.area*n.value;
    check(Number.isFinite(result.normalized_value), `${a.id}: normalization overflow`);
    result.normalized_unit=n.unit;
    result.normalization_origin='reference';
  }
  return results;
}
// Orient the cumulative curve left-to-right without altering the signed measurement.
export function displayedIntegral(result, descending) {
  if(result.curve_order === 'path' || result.x.length === 0) return result;
  const reversed = result.curve_order === 'descending';
  return descending !== reversed ? {x:[...result.x].reverse(), cumulative:[...result.cumulative].reverse().map(v=>result.area-v)} : result;
}
export function integralDistance(points, point) {
  let best=Infinity;
  for(let i=1;i<points.length;i++) {
    const a=points[i-1], b=points[i], dx=b.x-a.x,dy=b.y-a.y;
    const t=Math.max(0,Math.min(1,((point.x-a.x)*dx+(point.y-a.y)*dy)/(dx*dx+dy*dy || 1)));
    best=Math.min(best,Math.hypot(point.x-a.x-t*dx,point.y-a.y-t*dy));
  }
  return best;
}

// Exact segment distance with a bounding hierarchy; no curve decimation.
export function createIntegralHitTest(points) {
  function build(start, end) {
    if (end <= start) return null;
    if (end - start <= 16) {
      const node = { start, end, x0: Infinity, x1: -Infinity, y0: Infinity, y1: -Infinity };
      for (let i = start; i <= end; i++) {
        node.x0 = Math.min(node.x0, points[i].x); node.x1 = Math.max(node.x1, points[i].x);
        node.y0 = Math.min(node.y0, points[i].y); node.y1 = Math.max(node.y1, points[i].y);
      }
      return node;
    }
    const mid = (start + end) >>> 1, left = build(start, mid), right = build(mid, end);
    return { left, right, x0: Math.min(left.x0, right.x0), x1: Math.max(left.x1, right.x1),
      y0: Math.min(left.y0, right.y0), y1: Math.max(left.y1, right.y1) };
  }
  const root = build(0, points.length - 1);
  return (point, tolerance = 8) => {
    let best = tolerance, found = false;
    function visit(node) {
      if (!node || Math.hypot(Math.max(node.x0 - point.x, 0, point.x - node.x1),
          Math.max(node.y0 - point.y, 0, point.y - node.y1)) > best) return;
      if (node.left) { visit(node.left); visit(node.right); return; }
      for (let i = node.start; i < node.end; i++) {
        const a = points[i], b = points[i + 1], dx = b.x - a.x, dy = b.y - a.y;
        const t = Math.max(0, Math.min(1, ((point.x - a.x) * dx + (point.y - a.y) * dy) / (dx * dx + dy * dy || 1)));
        const distance = Math.hypot(point.x - a.x - t * dx, point.y - a.y - t * dy);
        if (distance <= best) { best = distance; found = true; }
      }
    }
    visit(root); return found ? best : Infinity;
  };
}
