// Both hosts use the same library/runtime defaults. Do not inherit Codex links.
process.env.SPECDECK_HOST = 'claude';
delete process.env.SPECDECK_APP_LINK_BASE;
await import('../../src/mcp-launch.mjs');
