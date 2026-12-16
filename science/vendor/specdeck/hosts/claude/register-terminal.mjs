// Register only the installed Claude terminal MCP connection. No downloads or plugin installation.
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {isDeepStrictEqual} from 'node:util';
import {run as runCommand} from '../../scripts/install-command.mjs';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {stableEntry, claudeProfile} from './stable-entry.mjs';
const installedRoot = fileURLToPath(new URL('../../', import.meta.url));

export function parseArgs(args) {
  if (!args.length) return {};
  if (args.length === 2 && args[0] === '--cli' && path.isAbsolute(args[1])) return {cli:args[1]};
  throw Error('Usage: register-terminal.mjs [--cli /absolute/path/to/claude]');
}

export async function run(command, args) {
  try {
    return await runCommand(command, args);
  } catch (error) {
    throw Error('Claude registration command failed: '+String(error.stderr || error.message).trim().slice(-2000));
  }
}

async function readJSON(filename) {
  try {return JSON.parse(await fs.readFile(filename, 'utf8'));}
  catch (error) {if (error.code === 'ENOENT') return {}; throw error;}
}

export async function registerTerminal({cli = 'claude', pluginRoot = installedRoot, command = run, profile=claudeProfile(), configPath = process.env.CLAUDE_CONFIG_DIR
  ? path.join(process.env.CLAUDE_CONFIG_DIR, '.claude.json') : path.join(os.homedir(), '.claude.json')}) {
  if (!path.isAbsolute(pluginRoot)) throw Error('Plugin path must be absolute.');
  await fs.access(path.join(pluginRoot, 'hosts/claude/launch.mjs'));
  await fs.access(path.join(pluginRoot, 'scripts', process.platform === 'win32' ? 'launch-node.cmd' : 'launch-node'));
  const previous = (await readJSON(configPath)).mcpServers?.specdeck;
  if (previous && previous.env?.SPECDECK_CLAUDE_MANAGED !== '1')
    throw Error('An unmanaged user MCP server named specdeck already exists. Review it before replacing its configuration.');
  const entry = {type:'stdio', ...await stableEntry({profile})};
  if (previous && isDeepStrictEqual(previous, entry)) return {changed:false};
  // The CLI owns configuration and its backups. Roll back our own previous
  // registration if replacing it fails; never remove unrelated connections.
  if (previous) await command(cli, ['mcp','remove','--scope','user','specdeck']);
  try {
    await command(cli, ['mcp','add-json','--scope','user','specdeck',JSON.stringify(entry)]);
  } catch (error) {
    if (previous) {
      try {await command(cli, ['mcp','add-json','--scope','user','specdeck',JSON.stringify(previous)]);}
      catch (restore) {throw Error(`${error.message}\nRestoring the previous SpecDeck connection also failed: ${restore.message}`);}
    }
    throw error;
  }
  return {changed:true};
}


if (process.argv[1] && import.meta.url === pathToFileURL(await fs.realpath(process.argv[1])).href) {
  try {
    if (Number(process.versions.node.split('.')[0]) < 22) throw Error('SpecDeck requires Node 22 or newer.');
    const result = await registerTerminal(parseArgs(process.argv.slice(2)));
    console.log(JSON.stringify({status:'registered', ...result, restart_required:true}));
    console.log('Start a fresh Claude Code session, then call list_reports to verify the connection.');
  } catch (error) {console.error(error.message); process.exitCode = 1;}
}
