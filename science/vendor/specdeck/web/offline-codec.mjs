// Browser-only decoding; no server, network access, or scientific inference.
export async function inflate(data, {signal, maxBytes=256*1024*1024}={}) {
  signal?.throwIfAborted();
  const bytes=Uint8Array.from(atob(data),c=>c.charCodeAt(0));
  const reader=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip')).getReader();
  const chunks=[];let size=0;
  try {
    for(;;){
      signal?.throwIfAborted();
      const {done,value}=await reader.read();if(done)break;
      size+=value.length;
      if(size>maxBytes)throw Error('Embedded resource exceeds its declared size');
      chunks.push(value);
    }
  } finally {await reader.cancel();reader.releaseLock();}
  signal?.throwIfAborted();
  const output=new Uint8Array(size);let offset=0;
  for(const chunk of chunks){output.set(chunk,offset);offset+=chunk.length;}
  return output;
}
export async function decodeArray(block, signal) {
  if(!block||!Number.isSafeInteger(block.n)||block.n<0||block.n>100_000_000||!['shuffle','delta'].includes(block.kind))throw Error('Invalid embedded array');
  const src=await inflate(block.data,{signal,maxBytes:block.n*(block.kind==='shuffle'?8:3)});
  const output=new Uint8Array(block.n*8);
  if(block.kind==='shuffle') {
    if(src.length!==output.length)throw Error('Incomplete embedded array');
    for(let i=0;i<block.n;i++)for(let j=0;j<8;j++)output[i*8+j]=src[j*block.n+i];
  } else {
    if(!Number.isFinite(block.step)||block.step<=0)throw Error('Invalid embedded precision');
    const view=new DataView(output.buffer);let cursor=0,previous=0;
    for(let i=0;i<block.n;i++) {
      let z=0,m=1,c;
      do {
        if(cursor>=src.length||m>16384)throw Error('Invalid embedded delta');
        c=src[cursor++];z+=(c&127)*m;m*=128;
      }while(c>=128);
      previous+=z%2?-(z+1)/2:z/2;
      const value=previous*block.step;
      if(!Number.isFinite(value))throw Error('Invalid embedded value');
      view.setFloat64(i*8,value,true);
    }
    if(cursor!==src.length)throw Error('Unexpected embedded data');
  }
  signal?.throwIfAborted();return output.buffer;
}
