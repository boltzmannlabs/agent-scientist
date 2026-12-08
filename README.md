# Agent Scientist

Agent Scientist combines a pinned Hermes runtime with Boltzmann Labs' scientific tools, skills, and workspaces. One installer sets up everything under `~/.sci` and gives you the `sci` command: terminal chat, a web dashboard, profiles, scientific skills, model providers, and voice.

The source of truth is this repository: a pinned upstream Hermes version (v0.23.1), SCI-owned source (`science/`, `distribution/`, `ui/`), and a small numbered patch set, assembled into a versioned release at install time. Nothing upstream is renamed; everything SCI adds lives at the edges.

## Requirements

- Git and Python **3.11+** (3.13/3.14 recommended)
- Node.js 20.12+ and pnpm (the installer provisions its own managed copies when possible)
- ~4 GB of disk for the release, plus internet access for the first build
- A Boltzmann API key for models (free local transcription needs no key)

## Install

```bash
git clone https://github.com/boltzmannlabs/sci_test.git sci-hermes-lab/distribution
cd sci-hermes-lab/distribution
./install-sci.sh
sci --version
sci
```

Windows (PowerShell):

```powershell
git clone https://github.com/boltzmannlabs/sci_test.git sci-hermes-lab\distribution
cd sci-hermes-lab\distribution
powershell -NoProfile -ExecutionPolicy Bypass -File .\install-sci.ps1
```

The console stays quiet: each step prints one line when it finishes (with a live status line while it runs on a terminal). The complete output of every step is still written to a log under the release — `<release>/evidence/installation/<step>.log`, beside the installation record — so nothing is lost. If a step fails, the installer stops there and prints the last lines of that step's log with its path.

Pass `--verbose` to stream every line to the terminal as it happens instead.

`install-agsci.sh` / `install-agsci.ps1` are accepted aliases of `install-sci.sh` / `install-sci.ps1`.

### What the installer decides automatically

Run `./install-sci.sh --plan` first to preview exactly what would happen on your machine without writing anything. The installer inspects `~/.sci` from several independent signals — never a single marker file — and picks one of four modes:

| What `~/.sci` contains | What the installer does |
|---|---|
| Nothing | Fresh installation. |
| A legacy SCI installation | Stops its processes and gateway service, moves the whole home and its launchers to a backup (nothing is deleted), then installs fresh. If the installation fails, the legacy installation is restored exactly. |
| An Agent Scientist installation | Upgrades in place. Chats, profiles, logins, memories and files are not touched; a new release is added under `~/.sci/runtime/releases` and selected atomically. The previous release stays for rollback. |
| Anything unrecognized | Changes nothing and explains why. |

Options:

- `--backup-dir DIR` — where a legacy home is archived (default: `~/.sci.legacy-<timestamp>`, instant rename). Copy-verified before the original is removed.
- `--stop-running` — stop legacy SCI processes gracefully before replacing the home.
- `--force-stop` — also end legacy processes that ignore the graceful stop (after a 30-second grace period). Implies `--stop-running`.
- `--allow-dependents` — continue when another program uses an interpreter installed inside the legacy home; the installer names it and refuses otherwise.
- `--non-interactive` — skip Quick Setup (for scripts).
- `--verbose` — stream every build line to the terminal instead of the one-line-per-step view.
- `--surface cli|web|desktop` — the default includes the CLI and web dashboard.

Windows path-length problems are handled automatically: the upstream reference clone sets `core.longpaths` itself.

### What you get

```
~/.sci/
├── .sci-install                  ownership marker
├── runtime/
│   ├── current.json              selects the active release
│   └── releases/<id>/            immutable releases; previous ones kept for rollback
├── state.db                      your conversations (main profile)
├── profiles/<name>/              one data home per named profile
├── config.yaml .env SOUL.md      settings, secrets, persona
├── workspace/                    your files and outputs
└── skills/ memories/ hooks/      skills, memories, hooks
```

Commands: `sci` (chat/CLI), `agent-sci` and `agent-scientist` (aliases), `sci-acp` (ACP server for editors), `sci-agent` (scripted runner). On Windows they live in `~/.sci\bin`; on Linux/macOS in `~/.local/bin`.

## First session

```bash
sci setup --quick        # Boltzmann login + model pick (or: sci boltzmann-login)
sci dashboard --no-open  # web interface on http://127.0.0.1:9129
```

- **Models**: Boltzmann models are the default provider; **Inkling** is selected for new conversations on first connection (its gateway route has no reasoning-effort control). Switch anytime with `/model` — the picker loads provider catalogs by itself, no manual refresh needed. Qwen, DiscoveryRSI, GLM, Codex and NVIDIA NIM routes are available.
- **Voice**: the microphone button in the dashboard transcribes locally with faster-whisper — bundled with the installation, no API key. The first transcription downloads the model once; cloud STT/TTS providers can be configured in speech settings instead.
- **Files**: the dashboard Files tab previews images, audio, video, PDF, text, CSV (grid) and PDB/SDF structures, downloads any file, and every result has a **Show in Files** link. The path box accepts file paths (it opens the folder with the file highlighted) and the search box finds files by name under the current folder.
- **Profiles**: `sci profile create my-profile` then `sci -p my-profile`. `/Create_profile` adds the reviewed capability/credential wizard.

Common commands:

```text
/new /resume /model /compact /plan /goal /usage /side (terminal) /capabilities /skills /tools
```

## Updating

Run the installer again from a pulled checkout:

```bash
git pull
./install-sci.sh
```

This is an in-place upgrade: chats, profiles, logins and files are preserved, a new release is built and verified first, and the switch is atomic. Old releases stay under `~/.sci/runtime/releases` — delete old ones to reclaim space once the new one works. If a running dashboard shows an update notice, close it and start `sci dashboard` again.

**Rollback a legacy replacement**: move the backup's `dot-sci` back to `~/.sci` and copy the launchers from its `local-bin` back to `~/.local/bin` (the backup manifest includes exact instructions).

## Development

Keep the checkout named `distribution` inside a dedicated workspace. The dev launcher runs the live source instead of a release:

```bash
./bin/sci-prototype --cli        # edits under science/ go live on the next launch
```

Tests run through the canonical runner with temporary homes; see `docs/TESTING.md`. Upstream patches live in `distribution/patches/` (each new change is a new numbered file; see `distribution/patches/README.md`).

## Documentation

- [Installation and recovery](docs/INSTALLATION.md)
- [Quick start walkthrough](docs/QUICK_START.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Upgrades](docs/UPGRADES.md)
- [Patch register](distribution/patches/README.md)
- [Feature parity](docs/FEATURE_PARITY.md) · [Verification report](docs/REPORT.md)

## Scope notes

- The managed Linux install is verified day-to-day; fresh Windows installs are exercised continuously, and macOS/desktop surfaces still need qualification.
- The default includes the CLI and web dashboard; pass `--surface desktop` for the Electron build (desktop needs the OS sandbox provisioned; see `docs/DESKTOP.md`).
- No telemetry: shared metrics are off by default.
