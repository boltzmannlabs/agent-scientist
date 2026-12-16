// Read a canonical local file without blocking on a pipe/device or following a
// replacement path. Callers retain their own containment and format policies.
import fs from 'node:fs/promises';
import {constants} from 'node:fs';
const check=(ok,message)=>{if(!ok)throw new Error(message);};
// Managed directories must not redirect operations to a symlink target. Parent
// aliases (such as macOS /var) are allowed; callers choose the library root.
export async function requireDirectory(directory, {allowMissing = false} = {}) {
  let stat;
  try {stat = await fs.lstat(directory);}
  catch (error) {if (allowMissing && error.code === 'ENOENT') return null; throw error;}
  check(stat.isDirectory() && !stat.isSymbolicLink(), 'Expected a regular storage directory: ' + directory);
  return stat;
}
export async function withRegularFile(filename,{field='File',maxBytes=Infinity}={},read){
  const initial=await fs.lstat(filename);
  check(initial.isFile(),field+': expected regular file');
  check(initial.size<=maxBytes,field+': exceeds '+maxBytes+' byte limit');
  // NONBLOCK matters only for a special file substituted after the check above.
  const handle=await fs.open(filename,constants.O_RDONLY|(constants.O_NOFOLLOW??0)|(constants.O_NONBLOCK??0));
  let value;
  try{
    const before=await handle.stat();
    check(before.isFile(),field+': expected regular file');
    check(before.size<=maxBytes,field+': exceeds '+maxBytes+' byte limit');
    check(await fs.realpath(filename)===filename,field+': file changed before import');
    const current=await fs.lstat(filename);
    check(!current.isSymbolicLink()&&current.dev===before.dev&&current.ino===before.ino,field+': file changed before import');
    value=await read(handle,before);
    const after=await handle.stat();
    check(after.size===before.size&&after.mtimeMs===before.mtimeMs&&after.ctimeMs===before.ctimeMs,field+': file changed during import');

  }finally{await handle.close();}
  return value;
}

export async function readRegularFile(filename,{encoding,...options}={}){
  const bytes=await withRegularFile(filename,options,handle=>handle.readFile());
  check(bytes.length<=(options.maxBytes??Infinity),(options.field??'File')+': exceeds '+options.maxBytes+' byte limit');
  return encoding?bytes.toString(encoding):bytes;
}
