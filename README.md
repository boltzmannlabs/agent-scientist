# Agent Scientist — independent Hermes distribution

This project assembles pinned official Hermes source with the Boltzmann Labs scientific layer. The existing SCI repository, installed `sci`, `.sci` and `.hermes` are not replaced. Each clone lives inside its own isolated workspace.

The independent source repository is [boltzmannlabs/sci_test](https://github.com/boltzmannlabs/sci_test). It contains SCI-owned source, scientific skills, UI, branding, compatibility patches and the exact Hermes version lock. The installer fetches the official Hermes source into a separate, push-disabled reference; generated runtimes and private user data are not committed.

## Clone and install in a new workspace

Install Git and Python 3.11 or newer first, then run:

```bash
mkdir -p sci-hermes-lab
git clone https://github.com/boltzmannlabs/sci_test.git sci-hermes-lab/distribution
cd sci-hermes-lab/distribution
./install-prototype.sh
./bin/sci-prototype --cli
```

The repository is private, so cloning requires an authorized GitHub account. Keep the source directory named `distribution` inside its own workspace; the installer creates sibling `upstream/`, `builds/`, `environments/`, `cache/`, `data/` and `evidence/` directories. See [installation](docs/INSTALLATION.md) for PowerShell and optional desktop setup.

This branch selects the exact **unreleased Hermes snapshot `89488a115aae2d6d5c9cbb2d8547ab4c52149112`**. Its three source conflicts and additional skill patch failure have been reconciled through commit-specific patch variants. See [the upgrade verification report](docs/UPGRADE_RESOLUTION.md). This remains an internal prototype; native platform and private-service production acceptance are separate gates.

## Run the prepared CLI

```bash
cd /path/to/your-workspace/distribution
./bin/sci-prototype --cli
```

The selected candidate is the recorded unreleased Hermes snapshot `89488a11`. Default data is `../data/application-v4/candidate`; older prototype generations remain intact. A new home contains no imported credentials. Use `/boltzmann_login` for Boltzmann, or `/login` / `/model` for other providers. Boltzmann authorization belongs to each profile. Shared LLM availability is enabled explicitly for this SCI installation; profiles retain their own selected models.

```text
/boltzmann_login
/new
/boltzmann_tools
/boltzmann_tools search enzyme
/capabilities
/Create_profile
/Update_profile
/profiles_list
/activate
/Create_subagent
/Update_subagent antibody
/subagents
/subagent run antibody Explain antibody structure
/subagent status
/btw
/resume
```

Start `/new` after changing skills, tools or specialist definitions. Existing conversations keep their prompt/tool snapshots. Ctrl+/ or F6 opens the side view; Ctrl+Q closes that view. Main and side have separate gateway connections and conversations. Normal resume shows retained user/assistant text and filters side sessions.

```bash
./bin/sci-prototype setup --quick
./bin/sci-prototype profile create my-profile
./bin/sci-prototype -p my-profile --cli
./bin/sci-prototype --runtime baseline --cli
./bin/sci-prototype boltzmann-receipts status
./bin/sci-prototype boltzmann-jobs status
./bin/sci-prototype dashboard --no-open
```

`profile create` is native profile creation; `/Create_profile` adds SCI's reviewed capability/credential wizard. `main` and `default` select the root profile. A native profile literally named `main` is accessible as `profile:main` through this wrapper.

## Native desktop

```bash
python3 distribution/scripts/desktop.py run
```

This uses the current official desktop framework with SCI branding, Boltzmann-first onboarding and a visible **Scientific workspace** page. The complete SCI browser dashboard is built separately. Desktop user data and gateway ownership stay under the prototype. The private Xvfb qualification's sandbox override is not used by normal launches. This host still needs Chromium sandbox provisioning; see [desktop setup](docs/DESKTOP.md). Signed installers and native Windows/macOS qualification are outstanding; this is not a production installer release.

## Build and qualify

Install the independent CLI/browser in one command:

```bash
./install-prototype.sh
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
