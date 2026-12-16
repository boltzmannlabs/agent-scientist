#!/usr/bin/env node
import fs from 'node:fs/promises';
import {parseArgs} from 'node:util';
import {exportHTML} from '../src/html-export.mjs';
import {exportHTMLCollection} from '../src/html-collection.mjs';
try {
  const {values}=parseArgs({options:{package:{type:'string'},report:{type:'string'},collection:{type:'string'},library:{type:'string'},output:{type:'string'},quality:{type:'string',default:'compact'},view:{type:'string'},revision:{type:'string'},help:{type:'boolean'}},strict:true,allowPositionals:false});
  if(values.help) console.log('export-html --package /path/report.json | --report REPORT_ID [--library /path/library]\n  --output /path/new.html [--quality compact|lossless] [--view VIEW_ID] [--revision EXPECTED_REVISION]\nexport-html --collection /path/collection.json --output /path/new-directory\n  [--quality compact|lossless] [--library /path/library]');
  else if(values.collection){
    if(values.package||values.report||values.view||values.revision)throw Error('--collection cannot be combined with --package, --report, --view or --revision');
    const manifest=JSON.parse(await fs.readFile(values.collection,'utf8'));
    console.log(JSON.stringify(await exportHTMLCollection({manifest,output:values.output,quality:values.quality,library:values.library})));
  } else console.log(JSON.stringify(await exportHTML({package_path:values.package,report_id:values.report,library:values.library,output:values.output,quality:values.quality,view_id:values.view,expected_revision:values.revision})));
} catch(error) {console.error(error.message);process.exitCode=1;}
