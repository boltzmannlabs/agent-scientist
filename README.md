# Agent Scientist

Agent Scientist combines a pinned Hermes runtime with Boltzmann Labs' scientific tools, skills, and workspaces. The managed release opens with `agsci` and stores configuration, profiles, chats, and credentials under `~/.agentsci`. You can use it alongside an existing `sci` or Hermes installation.

The independent source repository is [boltzmannlabs/sci_test](https://github.com/boltzmannlabs/sci_test). It contains SCI-owned source, scientific skills, UI, branding, compatibility patches and the exact Hermes version lock. The installer fetches the official Hermes source into a separate, push-disabled reference; generated runtimes and private user data are not committed.

## Install and launch

Install Git and Python 3.11 or newer. The private repository requires an authorized GitHub account.

On Linux or macOS:

```bash
mkdir -p sci-hermes-lab
git clone https://github.com/boltzmannlabs/sci_test.git sci-hermes-lab/distribution
cd sci-hermes-lab/distribution
./install-agsci.sh
agsci --version
agsci
```

On Windows, clone the same repository and run the installer from the checkout in PowerShell:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install-agsci.ps1
```

Reopen PowerShell before running `agsci --version` and `agsci`. If the shell still has an older PATH, run `& "$HOME\.agentsci\bin\agsci.cmd"`. On Linux or macOS, the launcher is in `~/.local/bin`.

The default includes the CLI and web dashboard. Pass `--surface cli` for the terminal alone or `--surface desktop` to include the desktop build. Use `agsci dashboard` to open the web interface. The managed Linux launch has been verified. Windows 11 verification covers the prototype CLI, and fresh managed Windows and macOS installs still need qualification. [Installation details](docs/INSTALLATION.md)

The installer uses **Hermes v0.23.1** with the current SCI patch set. The newer Hermes snapshot's upgrade work and verification report remain available for the next compatibility pass. [Hermes upgrade report](docs/UPGRADE_RESOLUTION.md)

## First session

Use `/login` to choose a model for the open chat and save it as the profile default. Use `/boltzmann_login` to authorize Boltzmann for the active profile. Shared LLM availability can be enabled separately, and each profile keeps its selected model.

```text
/boltzmann_login
/new
/boltzmann_tools
/boltzmann_tools search enzyme
/capabilities
/Create_profile
/Update_profile
/profile_list
/activate
/Create_subagent
/Update_subagent antibody
/subagents
/subagent run antibody Explain antibody structure
/subagent status
/side
/resume
```

Start `/new` after changing skills, tools or specialist definitions. Existing conversations keep their prompt and tool snapshots. Open a temporary fork with `/side [prompt]`, browse open forks with `/sides`, and use Ctrl+/ or F6 to switch between main and a side. Ctrl+C closes the focused side and stops its local turn. `/resume` opens saved main conversations.

```bash
agsci setup --quick
agsci profile create my-profile
agsci -p my-profile --cli
agsci boltzmann-receipts status
agsci boltzmann-jobs status
agsci dashboard --no-open
```

`profile create` is native profile creation; `/Create_profile` adds SCI's reviewed capability/credential wizard. `main` and `default` select the root profile. A native profile literally named `main` is accessible as `profile:main` through this wrapper.

## Native desktop

```bash
python3 distribution/scripts/desktop.py run
```

This uses the current official desktop framework with SCI branding, Boltzmann-first onboarding and a visible **Scientific workspace** page. The complete SCI browser dashboard is built separately. Desktop user data and gateway ownership stay under the prototype. The private Xvfb qualification's sandbox override is not used by normal launches. This host still needs Chromium sandbox provisioning; see [desktop setup](docs/DESKTOP.md). The current pass verifies CLI/source installation and ConPTY chat/profile/resume behavior on Windows 11. Signed native installers, Windows desktop qualification and macOS execution remain outstanding; this is not a production installer release.

## Build and qualify the development prototype

Keep the checkout in a directory named `distribution` inside a dedicated workspace. The prototype installer builds sibling `upstream/`, `builds/`, `environments/`, `cache/`, `data/`, and `evidence/` directories.

```bash
./install-prototype.sh
./bin/sci-prototype --cli
```

Choose `--surface cli` or `--surface desktop` as needed. Use `--plan` to inspect the stages first. PowerShell uses `install-prototype.ps1`; the local Windows launcher is `bin\sci-prototype.cmd`. See [installation and recovery](docs/INSTALLATION.md) for prerequisites, workspace layout, platform boundaries and per-step logs. No global command or existing home is replaced.

For explicit build/qualification stages:

```bash
python3 distribution/scripts/bootstrap.py
python3 distribution/scripts/qualify.py
python3 distribution/scripts/fresh_assembly_check.py
python3 distribution/scripts/ui.py typecheck
python3 distribution/scripts/ui.py test
python3 distribution/scripts/ui.py build
python3 distribution/scripts/desktop.py check
python3 distribution/scripts/desktop.py test
python3 distribution/scripts/desktop.py build
```

Python environments and tool dependencies are managed through Hermes PM inside the prototype. Tests invoke the canonical `scripts/run_tests.sh` with temporary homes and controlled transports. See [testing](docs/TESTING.md) for real CLI/browser/desktop journeys and the separation between test evidence and production qualification.

Start with [the usage walkthrough](docs/QUICK_START.md). Read [feature parity](docs/FEATURE_PARITY.md), [acceptance audit](docs/ACCEPTANCE.md), [architecture](docs/ARCHITECTURE.md), [upgrade instructions](docs/UPGRADES.md), [patch register](distribution/patches/README.md), and [verification report](docs/REPORT.md). Remaining gates are recorded explicitly; green adapter tests alone do not establish complete migration.

## Current SCI parity pass

The current implementation ports model/gateway behavior, scientific approval policy,
profiles, specialist hierarchies, conversation controls, the latest browser features
and AgriFormulations into the owned distribution. Both pins pass the full 502-case SCI
suite; web passes 424 tests and both desktop builds pass their checks. New profiles and
loopback-only services were used for testing. Existing user profiles/chats were not copied.

Read [the implementation report](docs/PARITY_REPORT.md) and
[the 20-step ledger](docs/IMPLEMENTATION_PROGRESS.md) for exact evidence and platform gates.

The current SCI presentation audit and restart instructions are in [UI_PRESENTATION_PARITY.md](docs/UI_PRESENTATION_PARITY.md).
