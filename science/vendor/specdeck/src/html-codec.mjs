// Portable HTML numerical encoding. Coordinates are always lossless.
import {gzipSync} from 'node:zlib';
import {createHash} from 'node:crypto';
export const HTML_FORMAT = 'specdeck-html-1';
export const COMPACT_SETTINGS = Object.freeze({trace_bits:16, grid_bits:17, grid_cutoff:0.001});
export const pack = value => gzipSync(value, {level:9}).toString('base64');

export function encodeArray(values, {compact=false, grid=false}={}) {
  // Match the standalone decoder's allocation limit; fail before publishing.
  if(values.length>100_000_000)throw Error('Array exceeds the HTML viewer limit');
  const raw=Buffer.alloc(values.length*8);
  let maximum=0, finite=true;
  for(let i=0;i<values.length;i++) {
    const v=values[i]===null ? NaN : values[i];
    raw.writeDoubleLE(v,i*8);
    finite &&= Number.isFinite(v);
    if(Number.isFinite(v)) maximum=Math.max(maximum,Math.abs(v));
  }
  const step=maximum/(2**(grid?COMPACT_SETTINGS.grid_bits:COMPACT_SETTINGS.trace_bits)-1);
  const quantize=compact&&finite&&step>0&&Number.isFinite(step)&&Number.isFinite(step*Math.round(maximum/step));
  const key=createHash('sha256').update(quantize?(grid?'grid':'trace'):'lossless').update(raw).digest('hex');
  let block, maxError=0, suppressed=0;
  if(quantize) {
    // Each delta fits in three bytes at the supported precision.
    const bytes=Buffer.alloc(values.length*3);let cursor=0, previous=0;
    const cutoff=grid?maximum*COMPACT_SETTINGS.grid_cutoff:0;
    for(const value of values) {
      const drop=Math.abs(value)<cutoff;
      if(drop&&value!==0) suppressed++;
      const q=drop?0:Math.round(value/step), delta=q-previous;previous=q;
      maxError=Math.max(maxError,Math.abs(q*step-value));
      let z=delta<0?-2*delta-1:2*delta;
      while(z>=128){bytes[cursor++]=(z%128)+128;z=Math.floor(z/128);}
      bytes[cursor++]=z;
    }
    block={kind:'delta',n:values.length,step,data:pack(bytes.subarray(0,cursor))};
  } else {
    const bytes=Buffer.alloc(raw.length);
    for(let i=0;i<values.length;i++)for(let j=0;j<8;j++)bytes[j*values.length+i]=raw[i*8+j];
    block={kind:'shuffle',n:values.length,data:pack(bytes)};
  }
  return {key,block,stats:{encoding:block.kind,samples:values.length,maximum,max_error:maxError,suppressed}};
}
