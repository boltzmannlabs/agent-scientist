// Installed-only MCP smoke check, isolated from the user's report library.
import {Client} from '@modelcontextprotocol/client';
import {StdioClientTransport} from '@modelcontextprotocol/client/stdio';
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {fileURLToPath} from 'node:url';
const root = fileURLToPath(new URL('../', import.meta.url));
const host = process.argv[2];
if (!['codex','claude-cli','claude-desktop'].includes(host)) throw Error('Expected installation host.');
const temporary = await fs.mkdtemp(path.join(os.tmpdir(), 'specdeck-install-check-'));
const client = new Client({name:'specdeck-installer', version:'1'});
const entry = host === 'codex' ? 'src/mcp-launch.mjs' : 'hosts/claude/launch.mjs';
const transport = new StdioClientTransport({command:process.execPath,args:[path.join(root,entry)],
  env:{...process.env, SPECDECK_LIBRARY_HOME:path.join(temporary,'library'), SPECDECK_MCP_HOME:path.join(temporary,'mcp'), SPECDECK_STATE_HOME:path.join(temporary,'reports')},stderr:'pipe'});
transport.stderr?.on('data', data => process.stderr.write(data));
try {
  await client.connect(transport, {timeout:60000});
  const {tools} = await client.listTools();
  for (const name of ['open_report','inspect_report','inspect_dataset','inspect_molecule','prepare_spectra'])
    if (!tools.some(tool => tool.name === name)) throw Error('Installed MCP is missing '+name);
  await client.ping();
  console.log(JSON.stringify({status:'ready', tools:tools.length}));
} finally {
  await client.close();
  await fs.rm(temporary, {recursive:true,force:true});
}
