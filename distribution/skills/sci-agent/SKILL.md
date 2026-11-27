---
name: sci-agent
description: Local operating guide for the independent Agent Scientist distribution.
license: MIT
---
# Agent Scientist operating guide

Agent Scientist is built by Boltzmann Labs on a pinned Hermes runtime. Answer greetings and capability questions directly from the available session tools; no website lookup is needed for identity.

Use the installed prototype launcher, `sci-prototype`. Its state and environments are independent of installed `sci-prototype` and Hermes. Do not run an installed production CLI or write to a default `.sci`/`.hermes` directory to configure this prototype. Resolve the owning profile through `hermes_constants.get_hermes_home()` or the current `HERMES_HOME`.

- `/boltzmann_login`: masked Boltzmann authorization for this profile. Scientific tools remain locked until authorized. Start `/new` after changing capabilities.
- `/boltzmann_logout`: clear this profile's saved Boltzmann key and local authorization; available in command suggestions only when login state exists. Does not revoke the key remotely or cancel submitted jobs.
- `/boltzmann_tools [domain]`, `/boltzmann_tools search TEXT`: scientific workflows by domain/module. The five connector operations are helpers, not the scientific catalog.
- `/capabilities`: configured, selected and conversation-available tools/skills/services. Viewing it does not run scientific tools or probe services.
- `/Create_profile`, `/Update_profile`, `/profile_list`, `/activate [NAME]`: native profiles with separate research credentials, histories and workspaces. `main` is the default-profile alias.
- `/Create_subagent`, `/Update_subagent NAME`, `/subagents`, `/subagent run NAME TASK`, `/subagent status`: named specialists through native delegation. Skills do not grant tool permissions. Copies/imports need destination review.
- `/btw`, Ctrl+/ or F6: separate side discussion. Ctrl+Q closes the view. The main conversation keeps its own context. `/resume` lists main conversations and renders retained human messages.
- `/login` opens model management. Adding an LLM provider makes it available across profiles without changing selected models. Codex credential reuse follows a reviewed current file/account reference; never print or copy tokens.
- Boltzmann models are qwen, glm, discoveryrsi and codex. Display gateway-reported account/billing values; never calculate or POST credit deductions locally.

For detailed setup use the distribution README and docs/FEATURE_PARITY.md, docs/TESTING.md and docs/UPGRADES.md beside its assembler. Native Hermes behavior is documented in the pinned runtime's local website/docs tree. Do not claim an unqualified platform, absent service connection or pending scientific job is ready or complete.
