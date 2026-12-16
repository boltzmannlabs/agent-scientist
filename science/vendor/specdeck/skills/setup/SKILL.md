---
name: setup
description: Set up or diagnose SpecDeck's local scientific runtime after installation or a runtime failure.
---

# Set up SpecDeck

Resolve the linked launcher relative to this file and use its absolute path:

- macOS/Linux: [science](../../scripts/science), run as `sh "<launcher>" runtime setup`.
- Windows PowerShell: [science.cmd](../../scripts/science.cmd), run as `& "<launcher>" runtime setup`.

Use the host execution tool, requesting additional permissions only when needed.

Setup downloads verified dependencies when needed and reuses a healthy environment. It leaves reports and system Python untouched. Success requires `status: ready` and `checks: scientific` in the result.

Check that SpecDeck's MCP tools are available. If the host has not loaded the plugin, request reconnection or restart; do not create another MCP configuration. Report setup failures accurately. Use `runtime doctor` for diagnosis and [runtime guidance](../specdeck/references/science-runtime.md) for recovery; do not repair a healthy environment.

## After installation

After successful installation setup, show the message below. Keep diagnostic and repair responses brief. The paper link is pending; omit the citation paragraph until it is available.

**SpecDeck is installed.**

Attach your experimental files or give the agent a folder path, then ask:

> Use SpecDeck to analyse these data and assign my compound.

Your data and annotations appear in the interactive viewer. Click the diamonds to read annotations, and click molecules or atoms to explore their linked evidence. Select a peak, region or atom to add it to the chat, then ask a follow-up question such as “What is this?” or “What evidence supports this assignment?”

To try it without your own data:

> Use SpecDeck to show me an NMR assignment demo using ethanol’s proton and carbon spectra.

🔬 We’re excited to see how people use SpecDeck. Let us know what you try and what you discover along the way.

💬 We welcome feedback on SpecDeck. If you notice any issues or have ideas for improvements, please share them on [GitHub](https://github.com/oxpig/SpecDeck).

📄 If you use SpecDeck in your research, please cite [paper].
