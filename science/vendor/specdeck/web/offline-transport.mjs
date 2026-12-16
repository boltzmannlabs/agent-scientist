import {decodeArray,inflate} from './offline-codec.mjs';
export async function createOfflineTransport(payload) {
  if(payload.format!=='specdeck-html-1')throw Error('Unsupported HTML report');
  const {state,tables}=JSON.parse(new TextDecoder().decode(await inflate(payload.state)));
  const datasets=new Map(state.datasets.map(d=>[d.id,d]));
  const checkRevision=revision=>{if(revision!==state.revision)throw Error('Unknown report revision');};
  return {
    state,
    async request(route){if(route!=='session')throw Error('Offline reports are viewing copies');return state;},
    async asset(id,revision){checkRevision(revision);const asset=state.assets?.find(a=>a.id===id);if(!asset)throw Error('Unknown image: '+id);return asset;},
    async table(id,revision,offset=0) {
      checkRevision(revision);
      if(datasets.get(id)?.kind!=='table'||!Object.hasOwn(tables,id)||!Number.isSafeInteger(offset)||offset<0)throw Error('Unknown table or offset');
      const rows=tables[id].slice(offset,offset+100);
      return {rows,next_offset:offset+rows.length<tables[id].length?offset+rows.length:null};
    },
    async fetch(route,{signal}={}) {
      const match=/^api\/arrays\/([^/]+)\/(x|y|z)\?revision=(.+)$/.exec(route);
      if(!match)throw Error('Unknown offline request');
      const id=decodeURIComponent(match[1]),axis=match[2];checkRevision(decodeURIComponent(match[3]));
      const index=Object.hasOwn(payload.refs,id)?payload.refs[id][axis]:undefined;
      const block=Number.isInteger(index)?payload.blocks[index]:null;
      if(!block||block.n!==datasets.get(id)?.lengths?.[axis])throw Error('Unknown or incomplete array');
      const bytes=await decodeArray(block,signal);
      return {ok:true,arrayBuffer:async()=>bytes};
    },
    // The shared viewer skips refresh polling for a closed, immutable session.
    session:()=>({closed:true,start:async()=>{}}),
  };
}
