// Bundled for installed plugins. Use cross-spawn for Windows .cmd CLI shims.
import spawn from 'cross-spawn';
import path from 'node:path';
export async function run(command, args, {env = process.env, timeout = 180000, progress = false} = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, {env, stdio:['ignore','pipe','pipe'], windowsHide:true});
    let stdout = '', stderr = '', failure, killTimer;
    const terminate = () => {child.kill(); killTimer ??= setTimeout(() => child.kill('SIGKILL'), 2000);};
    const timer = setTimeout(() => {failure = Error('Command timed out; rerun the installer after checking connectivity.'); terminate();}, timeout);
    const collect = (chunk, which) => {
      if (failure) return;
      if (which === 'stdout') stdout += chunk; else {stderr += chunk; if (progress) process.stderr.write(chunk);}
      if (stdout.length + stderr.length > 8*1024*1024) {failure = Error('Unexpectedly large installer command output.'); terminate();}
    };
    child.stdout.on('data', chunk => collect(chunk, 'stdout'));
    child.stderr.on('data', chunk => collect(chunk, 'stderr'));
    child.on('error', error => {clearTimeout(timer); clearTimeout(killTimer); reject(error);});
    child.on('close', code => {
      clearTimeout(timer); clearTimeout(killTimer);
      if (failure) reject(failure);
      else if (code !== 0) reject(Error(`${path.basename(command)} exited ${code}: ${(stderr || stdout).trim().slice(-2000)}`));
      else resolve(stdout);
    });
  });
}
