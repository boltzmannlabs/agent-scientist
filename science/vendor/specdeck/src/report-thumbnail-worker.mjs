import {REPORT_FORMAT, REPORT_SCHEMA_VERSION} from './data-contract.mjs';
import {ObjectStore,isBlobRef} from './blob-store.mjs';
// Old reports are indexed off the MCP event loop; no report data is changed.
import fs from 'node:fs/promises';
import path from 'node:path';
const filename=process.argv[2];
import {loadDocument} from './package.mjs';
import {loadMolecules} from './molecules.mjs';
import {thumbnailSpec} from './report-thumbnail.mjs';
try {
  const doc=JSON.parse(await fs.readFile(filename,'utf8'));
  const molecule=Object.entries(doc.molecules??{})[0];
  const view=doc.views?.find(v=>v.series?.length);
  const dataset=doc.datasets?.find(d=>d.id===view?.series[0].dataset_id);
  // Only the pictured molecule/dataset is decoded. Old annotation validation
  // and unrelated missing sources must not prevent a library thumbnail.
  const pkg=molecule
    ? {molecules:await loadMolecules(Object.fromEntries([molecule]))}
    : await loadDocument({format:REPORT_FORMAT, schema_version:REPORT_SCHEMA_VERSION,id:doc.id,title:doc.title,sources:doc.sources??[],
      datasets:dataset?[dataset]:[],
      views:dataset?[{id:view.id,title:view.title,kind:view.kind,x:view.x,y:view.y,series:[{dataset_id:dataset.id}]}]:[]},
      {base:path.dirname(filename),...(dataset&&Object.values(dataset.data??{}).every(isBlobRef)?{store:new ObjectStore(path.join(path.dirname(path.dirname(filename)),"objects"))}:{})});
  const spec=thumbnailSpec(pkg);
  process.send({key:spec.key,preview:spec.create()});
} catch(error) {process.send({error:error.message});}
process.disconnect();
