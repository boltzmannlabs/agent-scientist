import {themeDrawing} from './theme.mjs';
import {layoutScheme} from './scheme-model.mjs';
import {schemeDecorationSVG} from './scheme-svg.mjs';
// Reuse native molecule cards so atom selection and evidence stay on the existing path.
export function createSchemeScene(view, session, card, pick) {
  let layout=layoutScheme(view,session.molecules,session.assets??[]);
  const scene=document.createElement('div');scene.className='scheme-scene';
  const decorations=document.createElementNS('http://www.w3.org/2000/svg','svg');
  decorations.classList.add('scheme-decoration');decorations.setAttribute('role','img');decorations.setAttribute('aria-label',layout.view.connections.map(c=>`${c.above??''} ${c.arrow??'forward'} ${c.below??''}`).join('. '));
  scene.append(decorations);
  const hosts=new Map();
  function updateLayout(){
    decorations.setAttribute('viewBox',`${layout.x} ${layout.y} ${layout.width} ${layout.height}`);
    decorations.setAttribute('width',layout.width);decorations.setAttribute('height',layout.height);
    decorations.innerHTML=schemeDecorationSVG(layout);
    themeDrawing(decorations);
    for(const b of layout.items){const host=hosts.get(b.id);host.style.left=`${b.x-layout.x}px`;host.style.top=`${b.y-layout.y}px`;}
    scene.dataset.layoutWarnings=JSON.stringify(layout.warnings);
    return {width:layout.width,height:layout.height};
  }
  for(const b of layout.items){
    const i=b.item,host=document.createElement('div');host.className='scheme-item';host.dataset.schemeItemId=i.id;
    Object.assign(host.style,{width:`${b.w}px`,height:`${b.h}px`});
    const drawing=document.createElement('div');drawing.className='scheme-item-drawing';drawing.style.height=`${b.drawingHeight}px`;
    if(i.kind==='molecule'){
      const native=card(i.molecule_id,false,i);const svg=native.querySelector('.molecule-drawing');
      if(b.bounds&&svg)svg.setAttribute('viewBox',b.bounds.join(' '));
      drawing.append(native);
    } else {
      const body=document.createElement(i.molecule_id?'button':'div');body.className='scheme-item-content';
      if(i.molecule_id){body.dataset.moleculeId=i.molecule_id;body.onclick=event=>pick(i.molecule_id,undefined,event.shiftKey);body.title=`Select ${session.molecules[i.molecule_id].title}`;}
      if(i.kind==='text'){body.textContent=i.text;body.classList.add('scheme-formula');}
      else {const asset=session.assets.find(a=>a.id===i.asset_id),img=document.createElement('img');img.src=`data:${asset.mime_type};base64,${asset.data}`;img.alt=i.alt;img.draggable=false;body.append(img);}
      drawing.append(body);
    }
    host.append(drawing);
    // Captions are drawn by the shared SVG renderer; a transparent semantic button
    // makes whole-molecule selection keyboard-accessible without duplicating text.
    if(i.molecule_id&&b.captionLines.length){const caption=document.createElement('button');caption.className='scheme-caption-target';caption.setAttribute('aria-label',b.captionLines.join(' '));caption.title=session.molecules[i.molecule_id].title;caption.style.top=`${b.drawingHeight+8}px`;caption.style.height=`${b.h-b.drawingHeight}px`;caption.onclick=event=>pick(i.molecule_id,undefined,event.shiftKey);host.append(caption);}
    scene.append(host);hosts.set(i.id,host);
  }
  updateLayout();
  return {scene,layout:(width,height)=>{
    layout=layoutScheme(view,session.molecules,session.assets??[],{width,height});
    return updateLayout();
  }};
}
