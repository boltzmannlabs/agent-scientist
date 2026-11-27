# SCI profile creation in the Hermes distribution

`/Create_profile` now follows the original SCI creation wizard. The prototype
previously reused its update editor for creation. That introduced a separate
Boltzmann module selection, interleaved connection setup with selection, and
delayed credential verification until after Save. Hermes does not require those
differences; they were choices in the replacement SCI extension.

## Restored creation flow

1. Choose a unique profile name, or pass `/Create_profile "name"`.
2. Select scientific skills with descriptions, search, Select all, Clear
   selection and individual toggles.
3. Select MCP connections, then plugins with clearly labeled plugin-wide access.
   Finish both selection sections before entering credentials or connecting.
4. Configure the selected services. Reuse an existing source key, enter a new
   masked key, or remove the service. Validate Boltzmann with a read-only
   authentication request and show its account summary. Approve MCP execution,
   OAuth and discovery before those operations occur, then select an exact
   allowlist of discovered tools. Missing default integrations retain their
   dependency-installation consent.
5. Add optional sources and choose each source's access. Setup does not read,
   upload, index or download their contents.
6. Review the reused execution environment and separate workspace. No additional
   preparation command is needed. Docker keeps approved local sources read-only
   under `/sources`; unrelated source-profile mounts and secret passthrough are
   excluded.
7. Review one summary, then choose **Create profile** or **Cancel**.
8. Choose **Stay in current profile**, **Activate now**, or **Cancel**. Cancelling
   this final navigation leaves the newly created profile saved.

Selecting Boltzmann in either profile wizard enables all five connector
operations and all scientific modules after key verification. There is no
separate module picker. Existing native profiles with a saved Boltzmann
selection and a matching local authorization receipt receive the same access.
Profiles that opted out or need authorization keep their existing settings.

## State and runtime boundaries

The extension calls native `hermes_cli.profiles.create_profile` with a staging
callback. Configuration, selected skills, private service credentials and newly
authorized MCP OAuth state are prepared before native publication. Only the
selected MCP connection's staged OAuth files are copied, using atomic writes and
private permissions. Main's OAuth tokens, unrelated credentials, chats, memory
and workspace are not copied. Temporary setup state is removed after completion
or cancellation; cleanup failures report the remaining private path accurately.

Model selections and supported shared credential references are preserved.
Inline model keys and credential commands require review rather than being
copied into the new profile. Legacy native model-name settings remain supported.
The publication backend rechecks the selected Boltzmann credential with another
read-only request; it does not add another confirmation dialog or run a job.

Creation checks that the source configuration still matches the reviewed
version. Navigation happens after leaving the main-source scope, so creating a
profile from another profile cannot silently switch the wrong conversation.
Current conversation messages, tools and cached prompt remain unchanged.

The creation flow is SCI-owned code under `science/`. Generic patch 0044 supplies
the native MCP cancellation API required by this flow; see
[the discovery fix](SCI_MCP_PROFILE_SETUP.md). Restart `sci-prototype` to load it; no existing profile or
credential migration is required.

## Verification

```bash
python3 distribution/scripts/sync_edges.py candidate baseline
python3 distribution/scripts/test.py candidate
python3 distribution/scripts/test.py baseline
python3 evals/compatibility/science_management_ui.py --runtime candidate
python3 evals/compatibility/science_management_ui.py --runtime baseline
```

Focused invariants cover selection order, existing/new/invalid credentials,
private namespaced MCP secrets, selected OAuth publication, cancellation,
source/backend preservation, native publication, named-profile navigation and
unchanged cached prompts. They use fresh temporary homes and controlled
authentication/discovery responses. The management evaluation drives real Linux
terminal dialogs and checks the shared SCI pickers' RGB colors and selected-row
styling. No production scientific job or model request is submitted.

Final results and file hashes are recorded in the prototype workspace's
`evidence/profile-creation-parity/REPORT.json`.

Both maintained Hermes pins passed **544 SCI tests** with zero failures. Native
regressions passed **240 tests on v0.23.1** and **238 on v0.23.0**, with three
host-specific skips per pin. Each real terminal run passed 78 dialogs, including
73 exact selected-row RGB/bold checks. Assembly verification matched 709 SCI-owned
files on each pin. Those results preceded the subsequently reported native MCP
probe signature mismatch; the discovery-fix report above contains its real
handshake regression and updated qualification results.
