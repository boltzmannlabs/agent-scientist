# Install Agent Scientist as `agsci`

The side-by-side installation uses `~/.agentsci` for profiles, chat databases, credentials,
workspaces, and logs. Its generated Hermes runtime lives under
`~/.agentsci/runtime/releases/<id>/`. The installer builds the pinned Hermes revision with SCI
extensions, verifies the selected surface, and publishes `agsci` only after verification.
The source checkout remains in its original directory.

On Linux and macOS, from this checkout:

```bash
./install-agsci.sh --plan
./install-agsci.sh
agsci
```

Use `--surface cli` for the terminal alone or `--surface desktop` to also build the desktop.
The default includes CLI and web. `agsci dashboard` starts at port 9129 and tries the next
port when it is occupied. Use `--port N` to set the starting port or `--no-open` to skip
opening the browser. For a desktop installation, run `agsci desktop`.

On Windows, from PowerShell:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install-agsci.ps1
```

The Windows script registers `~/.agentsci/bin` on the user PATH. Reopen the terminal afterward.
On Linux and macOS the command is installed in `~/.local/bin`.

New managed installations enable ToolUniverse, PubMed, ClinicalTrials.gov, Open Targets, and
g:Profiler in the main profile. All five ship with reviewed tool allowlists and require no
separate key or sign-in. The installer provisions the pinned ToolUniverse package in an
isolated environment. PubMed uses the configured third-party endpoint
`https://pubmed.caseyjhand.com/mcp` for literature requests. Open `/capabilities` →
**MCP connections** to review, disable, or re-enable any connection. Named profiles choose
their MCP connections during profile setup.

After publishing the launcher, an interactive install opens Quick Setup if the main profile
needs a model provider. Choose Boltzmann login and models, another provider, or the full
Hermes wizard. A profile with a configured provider skips Quick Setup. For unattended installs,
pass `--non-interactive` on either platform. A terminal with redirected input or output also
skips the wizard. If you cancel or defer setup, the software stays installed. Run
`agsci setup --quick` when ready, or use `/login` or `/boltzmann_login` in a chat.

Existing `sci`, `agent-sci`, and `sci-prototype` installations retain their original homes.
A repeated install for the same surface verifies the existing launcher.
Build logs for each attempt are under its release directory in `evidence/installation/`.
A later production update workflow or explicit transfer of older chats and profiles is separate.

For a checkout-linked development installation, `agsci` and `bin/sci-prototype`
use the same assembled Hermes build. The link and refresh receipts live in
`~/.agentscientist/runtime/`. Edit the Git checkout and reopen either launcher
to refresh SCI code. Opening the dashboard rebuilds its frontend when the
source changes. An upstream pin change, or a revision to an already applied
Hermes patch, still requires a fresh assembly. In the linked installation,
`agsci` uses its `~/.agentsci` profiles. After an explicit migration, a linked
checkout can map a retired prototype state-set name to those profiles using
`installed_state_aliases` in the local checkout link. Other state sets retain
their isolated profiles. Opening a terminal reuses a compatible running gateway.
Gateway-side changes take effect the next time that gateway starts. Open
conversations continue with their running processes.

## Install the development prototype

This installs the prototype into its own workspace. It does not replace your installed `sci`, register a global command, import live credentials, or use your existing `.sci`/`.hermes` as its data directory.

## Workspace and prerequisites

Use a dedicated directory with the reviewed distribution source in a child named `distribution`:

```text
sci-hermes-lab/
  distribution/       reviewed source checkout or extracted source archive
  upstream/           installer-managed, push-disabled Hermes reference
  builds/             generated pinned runtimes
  environments/       PM-managed Python/tool environments
  cache/              dependency/build caches
  data/               independent application/profile data
  evidence/           build checks and installation journals
```

The independent source repository is [boltzmannlabs/Agent-Scientist](https://github.com/boltzmannlabs/Agent-Scientist). It is private and requires an authorized GitHub account. There is no published native-installer or automatic-update feed yet.

Clone into a dedicated workspace, then install:

```bash
mkdir -p sci-hermes-lab
git clone https://github.com/boltzmannlabs/Agent-Scientist.git sci-hermes-lab/distribution
cd sci-hermes-lab/distribution
./install-prototype.sh
```

In Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force sci-hermes-lab | Out-Null
git clone https://github.com/boltzmannlabs/Agent-Scientist.git sci-hermes-lab/distribution
Set-Location sci-hermes-lab/distribution
powershell -NoProfile -ExecutionPolicy Bypass -File .\install-prototype.ps1
```

Hermes is acquired from the official upstream URL and exact release commits in `distribution/upstream.lock.yaml`. It is not a second maintained source copy in this repository.

Alternatively, the prepared source archive contains the `distribution/` directory and a per-file SHA-256 manifest. Extract it into a new workspace, keeping builds and private data outside that source directory:

```bash
mkdir sci-hermes-lab
tar -xzf /path/to/agent-scientist-hermes-prototype-0.0.1-source.tar.gz -C sci-hermes-lab
cd sci-hermes-lab/distribution
./install-prototype.sh
```

The archive contains source, instructions and qualification metadata. It excludes managed environments, generated runtimes, user data, credentials and Git metadata. It is not a signed native installer or a production release.

Install Python 3.11 or newer and Git first. Verify both before running the installer:

```bash
python3 --version
git --version
```

On Windows, use `py -3 --version` or `python --version`. Git for Windows is available at https://git-scm.com/download/win. Reopen PowerShell/VS Code after installing prerequisites. Node, pnpm, Python runtime dependencies and scientific validators are acquired through the pinned runtime's package manager; no global pip/npm installation is required.

## Linux/macOS

From the source directory:

```bash
./install-prototype.sh
```

The default installs CLI and the complete SCI browser dashboard. Select the desired surface explicitly when needed:

```bash
./install-prototype.sh --surface cli
./install-prototype.sh --surface web
./install-prototype.sh --surface desktop
```

`desktop` includes CLI and web. The desktop build still requires normal platform sandbox support. On this Linux machine sandbox provisioning remains an administrator/installer acceptance gate; see [desktop setup](DESKTOP.md). macOS native execution/signing is not qualified by the Linux rehearsal.

To inspect the plan without downloads or file creation:

```bash
./install-prototype.sh --plan --surface desktop
```

Add `--test` to run the controlled scientific compatibility suite after installation. Use `--runtime baseline` to install the earlier pin for upgrade qualification; UI builds also provision candidate's shared frontend tooling.

## Windows PowerShell

Both PowerShell installers check that Python 3.11 or newer actually runs. If a
broken launcher or Microsoft Store shortcut appears first on PATH, setup tries
the remaining Python installations on PATH. If the check finds none, install
Python with **Add Python to PATH** and reopen PowerShell or VS Code.

Run the process-scoped invocation; it does not change your saved execution policy:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install-prototype.ps1
```

For a desktop build:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install-prototype.ps1 --surface desktop
```

Organization-enforced policy may still block scripts. The Python installer can also be invoked directly:

```powershell
py -3 .\distribution\scripts\install.py --surface web
```

The PowerShell entry point, Windows venv layout and CMD launcher are implemented. The current pass has installed the candidate runtime/scientific dependencies on a real Windows 11 host and verified source parity and the CMD launcher. Full current platform outcomes, including ConPTY tests and remaining installer/signing gates, are recorded in [PARITY_REPORT.md](PARITY_REPORT.md).

Desktop preparation selects the native Electron executable layout (`electron.exe`, `Electron.app`, or Linux `electron`). Windows dependency directories use junctions rather than requiring Developer Mode for symbolic links. Windows source installation uses a separate test workspace. It does not replace the existing application or import its credentials/profiles. Signed native installers and the desktop process/UI journey need their own Windows qualification.

## What the installer does

1. Clone the exact approved Hermes tags into a temporary reference directory, verify their commit IDs, check out a clean reference and publish it. Pushes are disabled. An interrupted staging directory is not reused or silently erased.
2. Assemble Hermes plus the SCI modules and registered compatibility patches. A changed pin is refused before rewriting an existing assembly; follow [upgrading](UPGRADES.md).
3. Build independent Python environments through PM, including scientific validation dependencies. Prepared environments and existing data are reused rather than deleting user state.
4. Install/check/build the selected browser and desktop surfaces using managed tooling.
5. Verify source/patch parity and invoke the independent CLI's help command. Optional tests use the canonical test runner with isolated homes and controlled service responses.

Each step writes a separate log and an atomic status journal under `evidence/installation/<run-id>/`. The first failure stops the pipeline. Re-running creates a new record and reuses completed valid resources; it does not erase failed-attempt evidence or submit scientific work.

## Fresh-install rehearsal

The Linux rehearsal began without assembled runtimes, managed environments or copied user state. CLI and web installation completed through these entry points. Actual browser chat and eight dashboard pages passed, including scientific profile creation with a selected skill and a reference-only URL. A separate CLI chat used controlled local responses.

Two initial attempts exposed missing cache creation and source-only package metadata being mistaken for an installable dependency. Both defects were fixed, and retrying completed the installation. Failed-attempt journals remain alongside the successful records; this is explicitly a cold-start-and-recovery rehearsal, not a claim that those original attempts succeeded uninterrupted.

## Launch and sign in

Linux/macOS:

```bash
./bin/sci-prototype --cli
./bin/sci-prototype dashboard --no-open
```

Windows PowerShell/CMD:

```powershell
.\bin\sci-prototype.cmd --cli
.\bin\sci-prototype.cmd dashboard --no-open
```

Use the local launcher path. No PATH refresh or global launcher replacement is needed. The wrapper keeps the independent Python ahead of host PATH while retaining access to existing host scientific programs; host API keys are not inherited as profile credentials.

A fresh installation has no service credentials. Use `/boltzmann_login` to authorize Boltzmann in that profile, or `/login` to manage another model provider. Start `/new` after changing tools/skills. See [the usage walkthrough](QUICK_START.md).

A rejected replacement key is reported as a failed login, even if the profile already has a working saved key. Rejection/cancellation preserves that saved key and does not authorize another profile. CLI, browser and desktop use the outcome of the current verification attempt.

## Failures and recovery

- **Git/Python missing:** install the prerequisite and reopen the terminal. The installer cannot run or clone source before those programs exist.
- **Wrong upstream tag/commit:** installation stops before publishing the new reference. Review `upstream.lock.yaml`; do not bypass the mismatch.
- **Linked reference or state path:** choose a real independent directory. The installer refuses links that could redirect writes into another installation.
- **Changed pin with old output:** stop the old prototype processes and archive its generated build and environments before rebuilding. The existing SCI/Hermes installations stay separate.
- **Dependency/download failure:** inspect the failed step's log. PM owns dependency acquisition; do not repair these environments with raw pip/uv.
- **Desktop sandbox unavailable:** CLI/browser can be installed independently. Normal desktop launch needs approved host provisioning; do not use the qualification sandbox override as a production workaround.

## Current fresh-install evidence

The 2026-11-20 pass repeated CLI installation in an empty Linux workspace with new
PM environments and no copied private state. Candidate installation completed. A
separate Windows 11 workspace completed reference acquisition, runtime and scientific
dependency installation; source verification initially stopped on backslash/slash
manifest comparison, then passed after normalization. The independent CMD launcher
uses its installed bootstrap interpreter even when the host Python command is a
Windows Store alias. Original failed-attempt journals are retained.

Dependency changes create new `<pin>-science-<generation>` environments. Already
running processes keep their prior generation; restart the prototype to use the new
one. Do not delete old environments while they still have live processes.
