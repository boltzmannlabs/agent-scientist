import ts from 'typescript';
import fs from 'node:fs';
import {fileURLToPath} from 'node:url';
const extract=file=>{
 const source=ts.createSourceFile(file,fs.readFileSync(file,'utf8'),ts.ScriptTarget.Latest,true);
 let object;
 const visit=node=>{
  if(ts.isCallExpression(node)&&node.expression.getText(source).includes('exposeInMainWorld'))object=node.arguments[1];
  ts.forEachChild(node,visit);
 };visit(source);
 return new Set(object?.properties.map(x=>x.name?.getText(source)).filter(Boolean));
};
const sourcePath=process.argv[2];
if(!sourcePath)throw new Error('Provide the SCI reference preload.ts path for this read-only comparison.');
const runtime=process.argv[3]||'candidate';
if(!['baseline','candidate'].includes(runtime))throw new Error('Choose baseline or candidate.');
const source=extract(sourcePath);
const native=extract(fileURLToPath(new URL(`../../../builds/${runtime}/apps/desktop/electron/preload.ts`,import.meta.url)));
console.log(JSON.stringify({sciOnly:[...source].filter(x=>!native.has(x)),upstreamOnly:[...native].filter(x=>!source.has(x))},null,2));
