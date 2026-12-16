// One installation workflow; host package managers retain ownership of plugins.
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {run} from './install-command.mjs';
export {run} from './install-command.mjs';
import {fileURLToPath, pathToFileURL} from 'node:url';

const repository = 'oxpig/SpecDeck';
const pluginId = 'specdeck@specdeck';
export const targets = ['codex', 'claude-desktop', 'claude-cli'];
const usage = 'Usage: install --host codex|claude-desktop|claude-cli [--cli /absolute/path/to/host-executable]';

export function parseArgs(args) {
  const options = {};
  for (let i = 0; i < args.length; i += 2) {
    const key = {'--host':'host', '--cli':'cli'}[args[i]];
    if (!key || options[key] !== undefined || !args[i+1]) throw Error(usage);
    options[key] = args[i+1];
  }
  if (!targets.includes(options.host)) throw Error(usage);
  if (options.cli && !path.isAbsolute(options.cli)) throw Error('--cli must be an absolute executable path.');
  return options;
}


async function executable(host, supplied) {
  const name = host === 'codex' ? 'codex' : 'claude';
  const candidates = supplied ? [supplied] : [
    ...(host === 'codex' && path.isAbsolute(process.env.CODEX_CLI_PATH || '') ? [process.env.CODEX_CLI_PATH] : []),
    ...String(process.env.PATH || '').split(path.delimiter).filter(path.isAbsolute).flatMap(dir => (process.platform === 'win32' ? ['.exe','.cmd'] : ['']).map(ext => path.join(dir, name + ext))),
    path.join(os.homedir(), '.local', 'bin', name + (process.platform === 'win32' ? '.exe' : '')),
  ];
  for (const candidate of candidates) {
    try {await fs.access(candidate, fs.constants.X_OK); if ((await fs.stat(candidate)).isFile()) return candidate;} catch {}
  }
  throw Error(`Cannot find ${name}'s executable. Use the host's installed CLI, or pass --cli with its absolute executable path. No plugin configuration was changed.`);
}

function githubSource(value) {
  const source = String(value).toLowerCase();
  // Keep existing marketplace registrations valid after the GitHub rename.
  return ['oxpig/specdeck', 'oxpig/specdeck2'].some(repo =>
    [repo, `https://github.com/${repo}`, `https://github.com/${repo}.git`, `git@github.com:${repo}.git`].includes(source));
}
export function checkMarketplace(host, entries) {
  const current = entries.find(entry => entry.name === 'specdeck');
  if (!current) return false;
  const source = host === 'codex' ? current.marketplaceSource : current;
  const correct = host === 'codex'
    ? source?.sourceType === 'git' && githubSource(source.source)
    : (source?.source === 'github' && githubSource(source.repo)) || (source?.source === 'git' && githubSource(source.url));
  if (!correct) throw Error('The specdeck marketplace already points elsewhere (possibly a development checkout). Review that registration before switching to GitHub; it was not replaced.');
  return true;
}

async function readJSON(filename) {
  try {return JSON.parse(await fs.readFile(filename, 'utf8'));} catch (error) {if(error.code === 'ENOENT') return {}; throw error;}
}

export async function install(options, {command = run, resolveCLI = executable, register = async ({cli, pluginRoot, command}) => {
    const {registerTerminal} = await import(pathToFileURL(path.join(pluginRoot,'hosts/claude/register-terminal.mjs')));
    return registerTerminal({cli, pluginRoot, command});
  },
  registerDesktop = async ({pluginRoot}) => {
    const {installDesktop} = await import(pathToFileURL(path.join(pluginRoot,'hosts/claude/install.mjs')));
    return installDesktop({pluginRoot});
  }, stage = message => console.error('SpecDeck: '+message)} = {}) {
  if (!targets.includes(options.host)) throw Error(usage);
  if (options.host === 'claude-desktop' && !['darwin','win32','linux'].includes(process.platform))
    throw Error('This installer supports Claude Desktop on macOS, Windows, and Linux. Use --host claude-cli for terminal Claude Code.');
  const host = options.host, completed = [];
  let current;
  const progress = stage;
  stage = name => {if (current) completed.push(current); current = name; progress(name);};
  try {
  stage('checking host and marketplace');
  const cli = await resolveCLI(host, options.cli);
  const json = async args => JSON.parse(await command(cli, args));
  await command(cli, ['--version']);
  const marketplaces = await json(['plugin','marketplace','list','--json']);
  const listed = await json(['plugin','list','--json']);
  const existing = host === 'codex' ? listed.installed.find(p => p.pluginId === pluginId)
    : listed.find(p => p.id === pluginId && p.scope === 'user');
  if (existing && !existing.enabled) throw Error('SpecDeck is disabled. Ask the user before enabling it.');
  const exists = checkMarketplace(host, host === 'codex' ? marketplaces.marketplaces : marketplaces);
  if (!exists) await command(cli, ['plugin','marketplace','add',repository]);
  else await command(cli, ['plugin','marketplace',host === 'codex' ? 'upgrade' : 'update','specdeck']);
  stage('installing plugin through the host');
  let pluginRoot;
  if (host === 'codex') {
    const result = await json(['plugin','add',pluginId,'--json']);
    pluginRoot = result.installedPath;
    const list = await json(['plugin','list','--json']);
    if (!list.installed.some(item => item.pluginId === pluginId && item.enabled))
      throw Error('SpecDeck is installed but not enabled in Codex. Enable it in Plugins, then rerun this installer.');
  } else {
    const before = await json(['plugin','list','--json']);
    const installed = before.some(item => item.id === pluginId && item.scope === 'user');
    await command(cli, ['plugin',installed ? 'update' : 'install',pluginId,'--scope','user']);
    const list = await json(['plugin','list','--json']);
    const entry = list.find(item => item.id === pluginId && item.scope === 'user');
    if (!entry?.enabled) throw Error('SpecDeck is not enabled in Claude. Enable it, then rerun this installer.');
    pluginRoot = entry.readFromFolder || entry.installPath;
  }
  if (typeof pluginRoot !== 'string' || !path.isAbsolute(pluginRoot)) throw Error('The host did not return an absolute installed plugin path. Update the host and retry.');
  pluginRoot = await fs.realpath(pluginRoot);
  const identity = await readJSON(path.join(pluginRoot, 'plugin.json'));
  if (identity.name !== 'specdeck') throw Error('Installed path is not the SpecDeck plugin.');
  stage('preparing and verifying scientific Python');
  const setup = JSON.parse(await command(process.execPath, [path.join(pluginRoot,'scripts/science.mjs'),'runtime','setup'], {timeout:1200000, progress:true}));
  if (setup.status !== 'ready' || setup.checks !== 'scientific') throw Error('Scientific setup did not confirm readiness. Rerun the installer after resolving its error.');
  stage('verifying the installed MCP server');
  const probe = JSON.parse(await command(process.execPath, [path.join(pluginRoot,'scripts/check-installation.mjs'),host], {timeout:90000}));
  if (probe.status !== 'ready') throw Error('Installed MCP verification did not confirm readiness.');
  if (host !== 'codex') {
    stage('registering Claude MCP connection');
    if (host === 'claude-desktop') await registerDesktop({pluginRoot});
    else await register({cli, pluginRoot, command});
  }
  return {status:'installed', completed:[...completed,current], host, plugin_path:pluginRoot, version:identity.version,
    scientific_runtime:'verified', mcp:'verified', restart_required:true,
    message:host === 'codex' ? 'Restart Codex or start a fresh session to load SpecDeck.'
      : host === 'claude-desktop' ? 'Restart Claude and start a fresh local Code session to load SpecDeck.'
      : 'Start a fresh Claude Code session to load SpecDeck.'};
  } catch (error) {
    error.completed = completed; error.failed_step = current;
    error.retry = {command:process.execPath, args:[fileURLToPath(import.meta.url),'--host',host,...(options.cli ? ['--cli',options.cli] : [])]};
    throw error;
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(await fs.realpath(process.argv[1])).href) {
  try {console.log(JSON.stringify(await install(parseArgs(process.argv.slice(2))), null, 2));}
  catch (error) {console.error(JSON.stringify({status:'failed', message:error.message, failed_step:error.failed_step, completed:error.completed, retry:error.retry})); process.exitCode = 1;}
}
