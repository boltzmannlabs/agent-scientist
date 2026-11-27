# Subagent menus and automatic matching

This ports the requested behavior from original Agent Scientist commit
`0785ef1866eb55a5c1f73e0a48671b9387bef52d`, authored by Dileepkumar-486,
into the SCI-owned layers of the Hermes distribution. No Hermes patch or
runtime replacement is needed.

## Creation and editing

`/Create_subagent`, `/Update_subagent` and `/subagent edit` use the same review
workflow. The review no longer offers **Add capabilities** or **Use standard
tools**. It retains **Edit skills/tools**, **Add for this subagent only**,
instructions, references, private-capability review/removal and approved-child
selection.

New subagents still receive the available standard tools from their owning
profile. Saving an existing subagent without changing its tools preserves its
selections. To change them, choose **Edit skills/tools** and review the result
before saving.

Profile-wide setup is separate: use `/Add_skill`, `/Add_tool`, `/Add_mcp` or
`/boltzmann_login`. Empty skill/tool lists and missing Boltzmann access now point
to those commands and to **Add for this subagent only**. The removed nested
profile-setup dispatcher is deleted rather than left as an unused route.

## Automatic and explicit use

Automatic matching and explicit invocation are supported by default for:

- New wizard definitions and updates.
- Direct `Specialist(...)` creation and persisted definitions.
- Existing definitions that contain `automatic: false` or omit the field.
- Copies, duplicates, exports and imports.
- Installed package leaves and hierarchies, including older manifests with
  `automatic: false`.

The store validates input types first, then normalizes legacy routing to
`automatic=True` in memory. `load()` and `inventory()` do not rewrite a saved
definition. The next explicit save persists the normalized value. Persisted
conversation snapshots are normalized on read without rewriting the snapshot
file or rebuilding its cached prompt.

Managed-package definitions keep their local-edit protection. The normalized
definition receives an adjusted package definition digest only when the old
digest actually matched the original definition. A locally edited definition
retains the mismatch, so normalization cannot make it eligible for an
unreviewed managed update. Package manifests and checksums are not rewritten
merely to change routing defaults. The prototype's existing definition format
and version validation remain in place.

Automatic matching remains model-driven; a matching question does not guarantee
a delegation call. A new conversation loads newly saved specialists. Existing
conversations retain their prompt, tool and permission snapshots.

## Permissions and review

`automatic=True` does not enable an unavailable or unreviewed definition.
Copies/imports remain disabled and require destination review. They continue to
exclude private capability grants, credentials, source references and approved
children. Incomplete packages remain disabled with `needs_review=True` until
their requirements are resolved and reviewed.

Profile scope, selected tools, scientific authorization, execution approvals,
child grants, revocation checks and reference boundaries retain their existing
enforcement. No tool or scientific job runs during this routing normalization.

## Implementation

| SCI-owned source | Responsibility |
| --- | --- |
| `science/specialists/store.py` | Default, legacy normalization, digest protection and copied definitions |
| `science/integrations/hermes/cli_layer/specialist_wizard.py` | Shared simplified review and direct setup guidance |
| `science/integrations/hermes/cli_layer/specialist_editor_state.py` | Draft retention; removed nested setup helper |
| `science/integrations/hermes/cli_layer/specialist_commands.py` | Portable export/import defaults |
| `science/integrations/hermes/cli_layer/subagent_package_install.py` | Automatic routing for reviewed package definitions |

## Verification

The regression invariants first failed against the previous assembled runtime
for its false default and obsolete menu actions. Focused checks cover fresh
homes A → B → A, real loaders and atomic saves, read-only legacy migration,
strict booleans, managed-update eligibility, copies/imports/exports, new-tool
defaults, unchanged existing selections, retained drafts and frozen prompts.
Existing child-execution and private-permission tests use controlled model
responses. Package tests exercise false-valued manifests for ready and
setup-required hierarchies.

```bash
python3 distribution/scripts/test.py candidate
python3 distribution/scripts/test.py baseline
python3 evals/compatibility/science_management_ui.py --runtime candidate
python3 evals/compatibility/science_management_ui.py --runtime baseline
python3 distribution/scripts/verify.py candidate
python3 distribution/scripts/verify.py baseline
```

The terminal qualification checks the actual creation/update menu choices and
the persisted automatic flag. All qualification uses fresh prototype homes and
controlled responses, with no copied live profiles, chats or credentials, no
production model calls and no production scientific jobs. Results, source
hashes and per-runtime evidence are retained in the workspace's
`evidence/subagent-defaults-parity/REPORT.json`.

Final results on Hermes v0.23.1 (candidate) and v0.23.0 (baseline): **562 SCI
tests passed per runtime**, with zero failures or skips. Each real Linux
terminal qualification passed 78 dialogs and 73 selected-row color checks,
including the simplified subagent creation/update reviews and persisted
automatic setting. Assembly verification matched all 714 SCI-owned files on
each runtime. The existing 43/46 candidate/baseline Hermes patches are unchanged.
The maintained source matches the independent test snapshot.

Restart `sci-prototype` to load the new code. After saving or enabling a
specialist, start `/new` to use it in a fresh conversation. No commit or push is
part of this request.
