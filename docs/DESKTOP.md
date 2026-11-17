# Desktop setup and current host limitation

The prototype uses the pinned official Electron desktop framework with SCI assets, Boltzmann onboarding and a Scientific workspace navigation entry. Its renderer and Electron main bundle are built from the same prepared workspace. A normal launch uses:

```bash
python3 distribution/scripts/desktop.py run
```

On Linux the launcher now checks that an actual Chromium sandbox starts before opening the app. It first tries the user-namespace sandbox, then the configured setuid helper. It does not silently disable the sandbox, change AppArmor, request sudo or modify host files.

This machine fails both probes: the downloaded Electron `chrome-sandbox` is not root-owned with mode 4755, and its user-namespace sandbox is unavailable under the host policy. Normal desktop launch therefore reports an actionable setup error. The approved native installer/administrator must provision a working sandbox before that launch is considered qualified. No host security setting was changed during the prototype.

The private Xvfb qualification deliberately uses `--test-display` with dedicated test data and an explicit sandbox override. Actual chat, reload/context restoration and Scientific workspace search pass there. This proves the app/backend integration, not normal sandbox availability or a signed installer. Never use that test flag as the production installation method.

The CLI and complete SCI browser dashboard do not require Electron's sandbox and remain available independently. Windows/macOS installers, signing, desktop update feed and native process behavior require their own qualification.

## Prepared sandbox provisioning review

The candidate and baseline helpers were compared byte for byte with the cached Electron 44.9.3 archive. That archive matches the checksum shipped in the pinned Electron package. Both helpers currently belong to the ordinary user with mode 0755. The concrete review is recorded in `../../evidence/desktop-sandbox-provisioning-review.json`.

The proposed action affects only those two prototype helper files: ownership `root:root`, mode `4755`, followed by the normal sandbox probes and desktop application checks. This creates privileged executables and requires explicit approval. No ownership, permission or host-policy change has been made. Reinstalling Electron can replace these files, so an approved native installer must verify and provision its own helper rather than rely on a previous development setup.
