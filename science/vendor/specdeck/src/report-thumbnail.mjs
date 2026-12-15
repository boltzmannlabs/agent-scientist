// Decorative, bounded previews. Never used as scientific data or evidence.
import {hash} from './package.mjs';
import {arrayBlocks} from './array-blocks.mjs';
const shell = content => '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 150">'+content+'</svg>';
const rounded = n => Number(n.toFixed(1));
const transform = settings => settings?.scale === 'log' ? v => v > 0 ? Math.log10(v) : NaN : v => v;
function projection(lo,hi,settings,start,end) {
  const convert = transform(settings);
  if(settings?.include_zero && settings.scale !== 'log'){lo=Math.min(lo,0);hi=Math.max(hi,0);}
  if(!Number.isFinite(lo))return ()=>NaN;
  if(hi===lo){lo-=.5;hi+=.5;}
  if(settings?.direction==='descending')[start,end]=[end,start];
  return value => value===null?NaN:start+(convert(value)-lo)/(hi-lo)*(end-start);
}
function* blocks(dataset,axis,store) {
  const ref=dataset.data_ref?.[axis];
  if(store && ref) {yield* arrayBlocks(store,ref);return;}
  // Standalone/in-memory packages already own decoded arrays. Do not copy them.
  yield {offset:0,values:dataset.data[axis]};
}
function length(dataset,axis) {return dataset.lengths?.[axis] ?? dataset.data_ref?.[axis]?.length ?? dataset.data[axis].length;}
function traceSVG(dataset,view,store) {
  const bucketSize=Math.max(1,Math.ceil(length(dataset,'x')/160)),buckets=[];
  const tx=transform(view.x),ty=transform(view.y);
  let xlo=Infinity,xhi=-Infinity,ylo=Infinity,yhi=-Infinity,bucket;
  const ys=blocks(dataset,'y',store);
  try {
    for(const xb of blocks(dataset,'x',store)) {
      const yb=ys.next().value;
      if(!yb || yb.offset!==xb.offset || yb.values.length!==xb.values.length)throw new Error('Preview array length mismatch');
      for(let k=0;k<xb.values.length;k++) {
        const i=xb.offset+k,x=xb.values[k],y=yb.values[k],X=tx(x),Y=y===null?NaN:ty(y);
        if(Number.isFinite(X)){xlo=Math.min(xlo,X);xhi=Math.max(xhi,X);}
        if(Number.isFinite(Y)){ylo=Math.min(ylo,Y);yhi=Math.max(yhi,Y);}
        if(i%bucketSize===0){
          bucket={first:i,firstX:x,firstY:y,min:i,minX:x,minY:y,max:i,maxX:x,maxY:y};
          buckets.push(bucket);
        }
        bucket.last=i;bucket.lastX=x;bucket.lastY=y;
        if(!Number.isFinite(X)||!Number.isFinite(Y))bucket.gap=true;
        if(y<bucket.minY){bucket.min=i;bucket.minX=x;bucket.minY=y;}
        if(y>bucket.maxY){bucket.max=i;bucket.maxX=x;bucket.maxY=y;}
      }
    }
    // Exhaust both iterators so their integrity checks complete before publishing.
    if(!ys.next().done)throw new Error('Preview array length mismatch');
  } finally {ys.return();}
  const px=projection(xlo,xhi,view.x,12,228),py=projection(ylo,yhi,view.y,136,14);
  let commands='',connected=false;
  for(const b of buckets){
    if(b.gap){connected=false;continue;}
    // Preserve the existing first/extrema/last selection, order and gap behavior.
    const points=new Map(['first','min','max','last'].map(key=>[b[key],[b[key+'X'],b[key+'Y']]]));
    for(const [,point] of [...points].sort((a,b)=>a[0]-b[0])){
      const X=rounded(px(point[0])),Y=rounded(py(point[1]));
      if(view.kind==='sticks')commands+='M'+X+','+rounded(view.y?.scale==='log'?136:Math.max(14,Math.min(136,py(0))))+'V'+Y;
      else {commands+=(connected?'L':'M')+X+','+Y;connected=true;}
    }
  }
  return shell('<path d="'+commands+'" fill="none" stroke="#0f766e" stroke-width="1.2" stroke-linejoin="round"/>');
}
function ends(dataset,axis,store) {
  let first,last;
  for(const {offset,values} of blocks(dataset,axis,store)){if(offset===0)first=values[0];last=values[values.length-1];}
  return [first,last];
}
function gridSVG(dataset,view,store) {
  const width=length(dataset,'x'),height=length(dataset,'y'),x=ends(dataset,'x',store),y=ends(dataset,'y',store);
  const nx=32,ny=20,cells=new Float64Array(nx*ny);
  for(const {offset,values} of blocks(dataset,'z',store))for(let k=0;k<values.length;k++){
    const i=(offset+k)%width,j=Math.floor((offset+k)/width);
    const col=Math.min(nx-1,Math.floor(i*nx/width)),row=Math.min(ny-1,Math.floor(j*ny/height)),cell=row*nx+col;
    if(Math.abs(values[k])>Math.abs(cells[cell]))cells[cell]=values[k];
  }
  const peak=Math.max(...cells.map(Math.abs));let content='';
  const reverseX=(x[0]>x[1]) !== (view.x?.direction==='descending');
  const reverseY=(y[0]>y[1]) === (view.y?.direction==='descending');
  for(let j=0;j<ny;j++)for(let i=0;i<nx;i++){
    const value=cells[j*nx+i];if(!value||!peak)continue;
    const X=12+(reverseX?nx-1-i:i)*216/nx,Y=14+(reverseY?ny-1-j:j)*122/ny;
    content+='<rect x="'+rounded(X)+'" y="'+rounded(Y)+'" width="6.8" height="6.2" fill="'+(value<0?'#b45309':'#0f766e')+'" opacity="'+Math.sqrt(Math.abs(value)/peak).toFixed(2)+'"/>';
  }
  return shell(content);
}
export function thumbnailSpec(pkg) {
  const entry=pkg.molecules.entries().next().value;
  if(entry){
    const [id,m]=entry;
    return {key:hash('thumbnail-v1:'+JSON.stringify([id,m.title,m.svg])),create:()=>({kind:'molecule',molecule_id:id,title:m.title,svg:m.svg})};
  }
  const view=pkg.views.find(v=>v.series?.length),dataset=pkg.datasets.get(view?.series[0].dataset_id);
  if(!dataset)return {key:'empty-v1',create:()=>null};
  return {key:hash('thumbnail-v1:'+JSON.stringify([dataset.id,dataset.fingerprint,view.kind,view.title,view.x,view.y])),create:()=>({kind:'spectrum',dataset_id:dataset.id,title:view.title,svg:dataset.kind==='grid'?gridSVG(dataset,view,pkg.store):traceSVG(dataset,view,pkg.store)})};
}
