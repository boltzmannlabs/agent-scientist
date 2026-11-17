# Agent Scientist — Boltzmann Labs

Agent Scientist combines the complete pinned Hermes runtime with Boltzmann Labs scientific integrations.

## Start this independent installation

Run `./bin/sci-prototype --cli` from the distribution directory, or `./bin/sci-prototype dashboard --no-open` for the SCI browser application. This prototype uses its own data and Python environments.

## Connect and select a model

Use `/boltzmann_login` (also `/add_boltzmann` or `/add_boltz`) and enter the API key in the masked field. Get a key at https://app.boltzmann.co/home. Successful verification displays email and credits. Start `/new` after setup; choose qwen, discoveryrsi, glm or codex through `/model`. Other Hermes providers remain available through native model setup.

## Scientific work

Use `/boltzmann_tools` to inspect scientific domains and modules. Tools remain locked until this profile is authorized. Uploaded inputs are validated; validation receipts use separate profile storage and retain unresolved job references. Jobs are never resubmitted automatically after an uncertain response.

## Projects and specialists

`/Create_profile`, `/Update_profile`, `/profiles_list` and `/activate` manage native profiles. `/Create_subagent`, `/Update_subagent` and `/subagents` manage saved specialists. Every conversation keeps its own prompt, tool snapshot and profile credentials.

## Conversations

`/resume` restores saved user and assistant messages. `/btw` or Ctrl+/ opens the independent side view; F6 is an alternative shortcut. `/bg` uses Hermes background work. Review errors before repeating any scientific operation.
