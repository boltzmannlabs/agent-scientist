// Shared by the shell and Windows bootstraps; never interpret the saved path as code.
import fs from 'node:fs';
import path from 'node:path';
import {randomUUID} from 'node:crypto';
import {spawnSync} from 'node:child_process';

try {
  if (Number(process.versions.node.split('.')[0]) < 22) process.exit(1);
  const [home, staging, destination] = process.argv.slice(2);
  if (!home || !path.isAbsolute(home)) throw Error('SpecDeck Node directory must be absolute.');
  let candidate = process.execPath;
  if (staging) {
    // Downloaders verify the archive before this code is ever executed.
    if (!path.isAbsolute(staging) || !path.isAbsolute(destination)) throw Error('Invalid Node staging path.');
    candidate = path.join(destination, process.platform === 'win32' ? 'node.exe' : 'node');
    try { fs.renameSync(staging, destination); }
    catch (error) { if (!['EEXIST', 'ENOTEMPTY', 'EPERM'].includes(error.code)) throw error; }
  }
  const release = fs.readFileSync(new URL('../runtime/node-releases.txt', import.meta.url), 'utf8')
    .split('\n').map(line=>line.split(/\s+/)).find(fields=>fields[1] === (process.platform === 'win32' ? 'win' : process.platform) + '-' + process.arch);
  const compatible = file => {
    if (!file || !path.isAbsolute(file) || /[\r\n]/.test(file)) return false;
    // Plugin security updates must replace our older private pin, even if its major is compatible.
    const parts = path.relative(home, file).split(path.sep);
    if (parts.length === 2 && parts[0].startsWith('node-v') &&
        (!release || parts[0] !== 'node-v' + release[0] + '-' + release[1])) return false;
    if (file === process.execPath && !staging) return true;
    const result = spawnSync(file, ['-e', 'process.exit(Number(process.versions.node.split(".")[0]) >= 22 ? 0 : 1)'], {timeout:5000, stdio:'ignore'});
    return result.status === 0;
  };
  if (!compatible(candidate)) process.exit(1);
  fs.mkdirSync(home, {recursive:true, mode:0o700});
  const saved = path.join(home, 'selected-node');
  const read = () => {try {return fs.readFileSync(saved, 'utf8').trim();} catch (e) {if (e.code !== 'ENOENT') throw e;return '';}};
  let selected = read();
  if (!compatible(selected)) {
    const temporary = path.join(home, '.selection-' + randomUUID());
    try {
      fs.writeFileSync(temporary, candidate + '\n', {flag:'wx', mode:0o600});
      try { fs.linkSync(temporary, saved); selected = candidate; }
      catch (e) {
        if (e.code !== 'EEXIST') throw e;
        // Another first installation may have won. Reuse it rather than diverge.
        selected = read();
        if (!compatible(selected)) {fs.renameSync(temporary, saved); selected = candidate;}
      }
    } finally {fs.rmSync(temporary, {force:true});}
  }
  process.stdout.write(selected + '\n');
} catch (error) { console.error('SpecDeck Node setup: ' + error.message); process.exitCode = 1; }
