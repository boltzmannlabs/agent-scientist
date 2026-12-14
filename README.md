<div align="center">

<!-- <picture>
  <source media="(prefers-color-scheme: dark)" srcset="distribution/branding/desktop-public/sci-mark-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="distribution/branding/desktop-public/sci-mark.png" />
  <img alt="Agent Scientist" src="distribution/branding/desktop-public/sci-mark.png" width="96" />
</picture> -->

# Agent Scientist

**A scientific AI agent that works on your machine — in the terminal, in the browser, and in your editor.**

Built by **Boltzmann Labs** on the open-source [Hermes Agent](https://github.com/NousResearch/hermes-agent) runtime (`v0.23.1`).

[![Platform: Linux | macOS | Windows](https://img.shields.io/badge/Platform-Linux%20%7C%20macOS%20%7C%20Windows-blue)](#requirements)
[![Python: 3.11 - 3.14](https://img.shields.io/badge/Python-3.11%20--%203.14-3776AB)](#requirements)
[![Command: sci](https://img.shields.io/badge/Command-sci-6D28D9)](#quick-start)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)

[Overview](#overview) · [Install](#install) · [Quick Start](#quick-start) · [Commands](#command-reference) · [Updating](#updating) · [Migrating from Old SCI](#upgrading-from-an-older-sci-installation) · [Uninstalling](#uninstalling) · [Docs](#documentation)

</div>

---

## Overview

Agent Scientist pairs a pinned Hermes Agent runtime (`v0.23.1`) with Boltzmann Labs' scientific skills, database connectors, specialist teams, and local web workspace. A single installer sets up everything under `~/.sci` — **never modifying your global Python, Node.js, or system packages** — and publishes the `sci` command.

| Capability | What ships out of the box |
| --- | --- |
| **Scientific Skills** | **105 reviewed scientific skills** across **17 domains** (agriculture, bioinformatics, chemistry, clinical research, computing, data analysis, drug discovery, genomics, mass spectrometry, mathematics, molecular simulation, proteomics, research methods, scientific software integration, single-cell, transcriptomics, and visualization). |
| **Specialist Packages** | **18 specialist packages** (**8** top-level catalog entrypoints + **10** team workers) covering RNA design, antibody research, enzyme analysis, route proposal, transcriptomics, and post-run workflow review. |
| **Scientific Databases & MCP** | **5 zero-setup databases** enabled on day one (`ToolUniverse`, `PubMed`, `ClinicalTrials.gov`, `Open Targets`, `g:Profiler`) + **7 optional providers** via `/capabilities` (`OpenAlex`, `Corollary Labs`, `Hugging Face Hub`, `Tamarind Bio`, `BioMCP`, `NVIDIA Literature`, and `NVIDIA RFD4-Proteina`). |
| **Web Dashboard** | Local browser workspace at `http://127.0.0.1:9129` with light/dark themes, **25 MB attachments** of any file type, previews for CSV grids, PDFs, images, audio/video, **Mol\* 3D** structures (`.pdb`, `.sdf`, `.mmcif`), and **retrosynthesis trees**, plus profiles, sessions, cron schedules, and webhooks. |
| **Models & Auth** | **Boltzmann models** (`Inkling` default) plus `Qwen`, `GLM`, `DiscoveryRSI`, `Codex`, or custom providers via `/model` and `/login`. |
| **Explainer Videos** | Evidence-grounded research explainer videos (`/explain_video`) built locally from claims ledgers, Mol\* structures, and local voice narration. |
| **Editor & Script Entrypoints** | `sci-acp` (ACP stdio server for editors) and `sci-agent` (scripted runner), plus `agent-sci` and `agent-scientist` command aliases. |

> **Platform status:** Linux and Windows (PowerShell) are verified. macOS uses the same POSIX installer (`./install-sci.sh`) and is not yet formally qualified.

---

## Requirements

| Requirement | Details |
| --- | --- |
| **Operating System** | Linux (`x86_64`), macOS (same POSIX installer; not yet formally qualified), or Windows 10/11 (PowerShell). |
| **Git** | Required on `PATH` (`git --version`). On Windows, [Git for Windows](https://git-scm.com/download/win). |
| **Python** | **3.11 – 3.14** (`3.15+` is not supported by the pinned runtime yet). On Windows, `install-sci.ps1` automatically checks standard Python locations (`py`, `PATH`, `Programs\Python`) and downloads a checksum-verified portable Python 3.14.9 if none is found. |
| **Disk Space** | **~9 GB** (~4 GB for the assembled release + ~4 GB for the shared package cache). |
| **Network** | Internet access for the first install to fetch the pinned Hermes runtime, Python/Node dependencies, and UI packages. |
| **Boltzmann API Key** | Get a key from [app.boltzmann.co/user-profile](https://app.boltzmann.co/user-profile) for Boltzmann models and scientific workflows (or configure another model provider via `/login`). |

> Node.js, `pnpm`, `uv`, and all Python dependencies are managed automatically inside `~/.sci` — no global `pip`, `npm`, or `node` setup is required.

---

## Install

### Linux / macOS

```bash
git clone https://github.com/boltzmannlabs/Agent-Scientist.git sci-hermes-lab/distribution
cd sci-hermes-lab/distribution
./install-sci.sh
```

### Windows (PowerShell)

Run in a **normal (non-admin) PowerShell** window:

```powershell
git clone https://github.com/boltzmannlabs/Agent-Scientist.git sci-hermes-lab\distribution
cd sci-hermes-lab\distribution
powershell -NoProfile -ExecutionPolicy Bypass -File .\install-sci.ps1
```

On Windows, the installer adds `%USERPROFILE%\.sci\bin` to your user `PATH`. Reopen PowerShell after installation to run `sci` directly.

<details>
<summary>Installer flags & script aliases</summary>

`install-agsci.sh` and `install-agsci.ps1` are accepted aliases of `install-sci.sh` and `install-sci.ps1`.

| Flag | Description |
| --- | --- |
| `--plan` | Preview the exact installation mode, launcher changes, and actions as JSON without modifying any files. |
| `--surface cli\|web\|desktop` | Select which surfaces to build and verify (default: `web`, which includes `cli`; `desktop` includes both `cli` and `web`). |
| `--non-interactive` (`--no-setup`) | Skip Quick Setup after installation (useful for scripts and CI). |
| `--verbose` | Stream every build line to the terminal instead of the compact one-line-per-step view. |
| `--backup-dir DIR` | Custom destination when archiving a legacy `~/.sci` home (default: `~/.sci.legacy-<timestamp>`). |
| `--stop-running` | Gracefully stop running legacy SCI processes before archiving a legacy home. |
| `--force-stop` | Force-stop legacy SCI processes that ignore `SIGTERM` after a 30-second grace period (implies `--stop-running`). |
| `--allow-dependents` | Proceed even when another program uses an interpreter inside a legacy `~/.sci` home. |

</details>

### What you will see

The installer keeps the terminal clean, printing one status line per step as it completes (pass `--verbose` to stream raw build output):

```text
Installing Agent Scientist: reference
✓ reference done (0m 12s)
Installing Agent Scientist: runtime-candidate
✓ runtime-candidate done (1m 45s) · 88 patches applied
Installing Agent Scientist: web-install
✓ web-install done (0m 38s)
...
```

- **Build logs:** Full output for every step is written to `~/.sci/runtime/releases/<release>/evidence/installation/<step>.log` alongside `install.json`.
- **Failed-build recovery:** If any step fails, the installer prints the tail of that step's log, saves the logs to `~/.sci/runtime/last-failed-installation`, removes the unfinished release directory so nothing is left half-installed, and keeps all downloaded packages in `~/.sci/cache` so re-running resumes without re-downloading.

---

## Quick Start

After installation finishes (or later if you skipped Quick Setup):

```bash
sci setup --quick        # Sign in to Boltzmann and choose your default model
sci --version            # Verify the installed runtime
sci                      # Start interactive terminal chat
sci dashboard            # Launch the web dashboard (http://127.0.0.1:9129)
sci -z "Summarize key clinical endpoints for GLP-1 agonists"   # One-shot query
```

You can also sign in at any time inside a chat with `/boltzmann_login`.

### Day-one highlights

- **25 MB attachments & rich previews:** Drag and drop or attach any file up to 25 MB in the web dashboard. Output file chips support **Preview**, **Download**, and **Show in Files**.
- **Parallel side discussions:** Run `/side <question>` in the terminal to fork your current conversation context in memory and ask follow-up questions while the main task continues (`Ctrl+/` or `F6` switches views).
- **Instant model switching:** Use `/model` to browse and switch between Boltzmann models (`Inkling`, `Qwen`, `GLM`, `DiscoveryRSI`) and connected providers (`Codex`, custom endpoints).
- **Resumable sessions:** Use `/resume` to search and restore saved CLI and web conversations in your active profile.

---

## Command Reference

### In a conversation (Slash Commands)

| Command | Purpose |
| --- | --- |
| `/boltzmann_login` / `/boltzmann_logout` | Authenticate or remove the active profile's Boltzmann API key. |
| `/boltzmann_tools` | Browse available Boltzmann scientific workflows and contracts. |
| `/login` | Manage external model providers (e.g., Codex, OpenAI-compatible, custom endpoints). |
| `/model` | View and switch the active conversation/profile model. |
| `/capabilities` | Inspect and toggle MCP connections, skills, built-in toolsets, and plugins (`/capabilities setup` for guided MCP setup). |
| `/Create_profile` / `/Update_profile` | Interactive wizard to configure a scientific profile's skills, MCP connections, credentials, and environment. |
| `/profile_list` / `/activate` | Switch between isolated profiles and restore their active conversation. |
| `/Create_subagent` / `/subagent` | Create custom specialists, browse `/subagent catalog`, install portable packages, and run or steer team tasks. |
| `/side [question]` / `/sides` | Open or switch to an in-memory side conversation forked from the current context. |
| `/new` / `/resume` / `/sessions` | Start a new chat or search and restore saved conversations. |
| `/rename [title]` / `/export-chat` | Rename the current conversation or export its transcript. |
| `/explain_video [direction]` | Create an evidence-grounded explainer MP4 video from conversation outputs or files. |
| `/research_depth [question]` | Pursue one research question in depth until it is answered or falsified, one recorded experiment at a time. `status`, `steer`, `resume`, `pause`, `stop`, `report` and `video` manage a run. |
| `/curriculum [goal]` | Break one high-level goal into adaptive subgoals, judge outputs iteratively, and accomplish the task. `status`, `steer`, `resume`, `pause`, `stop` and `report` manage a run. |
| `/steer <message>` / `/queue` | Guide a running turn at the next safe tool boundary, or edit/remove queued prompts (`F9` / `Alt+Q`). |
| `/yolo` | Toggle session approval bypass (hard blocks and explicit user/provider approvals still prompt). |
| `/compact` / `/plan` / `/goal` / `/usage` | Compact context, enter planning/long-horizon goal mode, or check gateway account usage. |
| `/skills` / `/tools` | View enabled skills and active tools in the current conversation. |

### From the terminal (CLI Commands)

| Command | Purpose |
| --- | --- |
| `sci` | Launch interactive terminal chat in the `main` profile. |
| `sci -z "<prompt>"` | Run a single non-interactive one-shot prompt (`--oneshot`). |
| `sci dashboard [--no-open] [--port N]` | Start the web dashboard (default port `9129`, auto-increments if occupied). |
| `sci setup --quick` | Run guided Boltzmann login and model selection. |
| `sci boltzmann-login` | Authorize Boltzmann for the active profile without changing your selected model. |
| `sci profile create <name>` | Create an isolated profile; launch with `sci -p <name>`. |
| `sci update [--status\|--pull-only\|--force]` | Update Agent Scientist in place from the recorded source repository. |
| `sci backup` | Export a zip backup of your `~/.sci` home directory. |
| `sci sessions export <output>` | Export saved sessions (`list`, `rename`, `export`, `prune`, `delete`). |
| `sci --version` | Print version and runtime information. |
| `sci-acp` / `sci-agent` | ACP stdio server for editors (`sci-acp`) and scripted runner (`sci-agent`). |
| `agent-sci` / `agent-scientist` | Command aliases for `sci`. |

---

## Profiles, Files & Models

- **Isolated profiles:** Create dedicated workspaces with `sci profile create <name>` (or `/Create_profile`) and run `sci -p <name>`. Each profile has its own `config.yaml`, `.env`, `state.db`, `workspace/`, skills, and MCP selections. Profiles can optionally share LLM authentication via `shared_inference` without leaking research-service credentials.
- **Dashboard Files tab:** Preview images, audio, video, PDFs, text/code, interactive CSV grids, Mol\* 3D structures (`.pdb`, `.sdf`, `.mmcif`), and retrosynthesis trees directly in the browser. Enter any file path in the path bar to jump to its folder with the file highlighted, search by filename, or click **Show in Files** on any chat artifact.
- **Models:** Boltzmann models are enabled by default with **Inkling** selected on first connection. Switch models anytime with `/model` or configure additional providers with `/login`.

---

## Updating

Update an existing Agent Scientist installation in place:

```bash
sci update
```

Or pull your source checkout and re-run `./install-sci.sh` (or `.\install-sci.ps1` on Windows).

- **Non-destructive:** Conversations, profiles, logins, memories, and workspace files are preserved.
- **Smart skip & cache reuse:** `sci update` skips rebuilding if the pulled source commit already matches the installed release, and reuses `~/.sci/cache` for dependencies.
- **Automatic release pruning:** Updates build a new release under `~/.sci/runtime/releases/`, switch `current.json` atomically, keep the active release plus the immediately previous release for rollback, and automatically remove older superseded releases (unless still in use by a running process).

---

## Upgrading from an Older SCI Installation

If `~/.sci` contains a legacy (pre-v0.2.0) SCI installation, inspect what the installer will do first without modifying anything:

```bash
./install-sci.sh --plan
```

The installer uses **fail-closed safety**:

1. **Refuses while active:** By default, if an older `sci` process, gateway service, or background chat is running, the installer stops and reports the active processes without modifying `~/.sci`.
2. **Wait or stop cleanly:** Wait for active background jobs to finish, then re-run with `--stop-running` (or `--force-stop` if a legacy background daemon ignores `SIGTERM` and should be terminated after a 30-second grace period):
   ```bash
   ./install-sci.sh --stop-running
   ```
3. **Atomic archive & automatic rollback:** Your legacy `~/.sci` and launchers are atomically moved to `~/.sci.legacy-<timestamp>/` (instant rename on the same filesystem, or copy-verified with `--backup-dir DIR`). If the new install fails for any reason, the installer automatically restores the legacy home and launchers exactly as they were.
4. **Recovering or exporting legacy history:** Nothing is deleted from the legacy backup. Exact restore instructions are recorded in `backup-manifest.json` inside the archive directory. Old conversations remain intact in the archive (run `sci sessions export <file>` beforehand if you want an export ready to inspect).

---

## Uninstalling

### 1. Stop running processes (and optional backup)

Close any running `sci` terminal sessions and `sci dashboard` servers. Optionally create a backup archive first:

```bash
sci backup
```

### 2. Remove Agent Scientist and launchers

**Linux / macOS:**

```bash
rm -rf ~/.sci
rm -f ~/.local/bin/sci ~/.local/bin/agent-sci ~/.local/bin/agent-scientist ~/.local/bin/sci-acp ~/.local/bin/sci-agent
```

**Windows (PowerShell):**

```powershell
Remove-Item -Recurse -Force "$env:USERPROFILE\.sci"
```

> On Windows, all managed command shims (`sci.cmd`, `agent-sci.cmd`, `agent-scientist.cmd`, `sci-acp.cmd`, `sci-agent.cmd`) live in `%USERPROFILE%\.sci\bin`, so removing `.sci` removes every launcher. Optionally remove `%USERPROFILE%\.sci\bin` from your User `PATH` in System Environment Variables.

### 3. Optional cleanup

- **Legacy migration backups:** If you previously migrated from an older SCI installation, `~/.sci.legacy-*` archives are kept intentionally until you decide to remove them (`rm -rf ~/.sci.legacy-*` on Linux / macOS, or delete `%USERPROFILE%\.sci.legacy-*` on Windows).
- **Windows portable Python cache (if bootstrapped):** Remove `%LOCALAPPDATA%\agent-scientist` if the Windows installer downloaded a standalone Python 3.14 interpreter (`Remove-Item -Recurse -Force "$env:LOCALAPPDATA\agent-scientist" -ErrorAction SilentlyContinue`).
- **Source checkout:** Delete your cloned `sci-hermes-lab/` directory if you no longer need the source tree.

---

## Privacy, Safety & Architecture

All runtime state, releases, caches, and user data live under `~/.sci`:

```text
~/.sci/
├── .sci-install                  # Managed installation ownership marker
├── bin/sci_dispatch.py           # Release dispatcher (plus .cmd shims on Windows)
├── runtime/
│   ├── current.json              # Active release pointer (atomic swap)
│   └── releases/<id>/            # Immutable assembled releases (active + previous kept)
├── cache/                        # Shared pnpm, uv, and source update caches
├── state.db                      # Conversations (main profile)
├── profiles/<name>/              # Isolated per-profile state, config, .env, and workspace
├── config.yaml  .env  SOUL.md    # Settings, isolated secrets (0600), and persona
├── workspace/                    # Working files and generated outputs
└── skills/  memories/  hooks/    # Bundled + custom skills, memories, and hooks
```

- **Secret isolation:** API keys are stored per profile in `.env` (`0600` permissions) and are never shared across profiles unless explicitly chosen. Host environment API keys are not silently imported.
- **Approval gates:** Dangerous actions and external credential/provider changes require explicit approval. Session `/yolo` mode retains hard blocks, deny rules, and non-timeout prompts for provider changes and user-required approvals.
- **Retention & telemetry:** New profiles default to 90-day auto-pruning of ended sessions (`sessions.auto_prune: true`, `retention_days: 90`, protecting active and pinned chats). Telemetry (`telemetry.shared_metrics`) is **off by default**.

---

## Troubleshooting

| Symptom | Cause & Fix |
| --- | --- |
| `Python 3.11 to 3.14` not found (Windows) | `install-sci.ps1` checks standard Python installs and downloads portable Python 3.14 automatically. If your network blocks the download, run `winget install --id Python.Python.3.13 -e --source winget` (or install from [python.org](https://www.python.org/downloads/) with **Add python.exe to PATH**), reopen PowerShell, and re-run. Disable the Microsoft Store `python.exe` alias in *Settings → Apps → Advanced app settings → App execution aliases* if it shadows Python. |
| `sci: command not found` after install | Ensure `~/.local/bin` (Linux / macOS) or `%USERPROFILE%\.sci\bin` (Windows) is on your `PATH`, and open a new terminal session. |
| Legacy upgrade refuses to start | Active legacy `sci` processes or background chats are still running. Wait for jobs to complete, then run `./install-sci.sh --stop-running` (or `--force-stop` if a daemon ignores `SIGTERM`). |
| Step fails mid-install | Inspect the printed log path (also saved under `~/.sci/runtime/last-failed-installation`) and re-run the installer — cached downloads in `~/.sci/cache` are reused automatically. |
| Dashboard shows `update` notice or old UI | Close the running dashboard and start `sci dashboard` again so the newly selected release is loaded. |
| New MCP tools or skills don't appear in chat | Start a fresh conversation with `/new` after saving changes in `/capabilities` or `/Create_profile` (active conversations freeze their prompt and toolset). |

---

## Documentation

| Guide | Topic |
| --- | --- |
| [Installation & Recovery](docs/INSTALLATION.md) | Managed installs, flags, Windows notes, and recovery details |
| [Quick Start Walkthrough](docs/QUICK_START.md) | First session, `/side`, `/resume`, `/explain_video`, and `/yolo` |
| [Scientific Skills](docs/SCIENTIFIC_SKILLS.md) | Full catalog of 105 skills across 17 scientific domains |
| [Scientific Providers](docs/SCIENTIFIC_PROVIDERS.md) | Day-one MCPs and optional providers including NVIDIA RFD4-Proteina |
| [Specialist Packages](docs/SUBAGENT_PACKAGES.md) | Portable specialist teams, manifests, and isolation rules |
| [Experiment Approvals](docs/EXPERIMENT_APPROVALS.md) | Clarification prompts, approval gates, and `/yolo` policy |
| [Architecture](docs/ARCHITECTURE.md) | Source ownership, runtime boundaries, and state layout |
| [Upgrades](docs/UPGRADES.md) | Pinning upstream Hermes revisions and qualification gates |
| [Patch Register](distribution/patches/README.md) | Numbered upstream compatibility patches and consumers |
| [Testing & Qualification](docs/TESTING.md) | Canonical test runner and compatibility journeys |

---

## For Developers

To run directly from the live source checkout without modifying your `~/.sci` installation:

```bash
./bin/sci-prototype --cli
```

Edits under `science/` take effect on the next launch. See [Testing & Qualification](docs/TESTING.md) for the canonical test suite (`python3 distribution/scripts/test.py candidate`).

---

## License

Licensed under the [MIT License](LICENSE) — Copyright (c) 2025 Nous Research & Copyright (c) 2026 Boltzmann Labs (for SCI-specific modifications).
