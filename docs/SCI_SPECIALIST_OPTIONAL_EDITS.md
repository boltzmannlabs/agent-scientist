# Optional subagent edits and instruction navigation

The SCI integration already contains the handlers from original Agent Scientist
commit `159146332ddecaee1cf459dc060ea5eebfceef52`, authored by Dileepkumar-486.
Their function bodies match that commit after adapting the specialist-source
import path. This follow-up adds full modal/store regression coverage and real
terminal qualification rather than a second implementation.

## Blank and missing input

The terminal represents an explicitly submitted empty free-text answer as
`None`. `SpecialistUI.ask(..., allow_blank=True)` converts that answer to `""`.
The editor interprets it as keeping the existing purpose, output or instruction
text. Required fields continue asking until a nonblank answer is supplied.

A missing answer key is not an empty submission. Missing answers prompt again;
cancelled or skipped interactions raise cancellation, and timed-out interactions
raise the existing input-timeout signal. None of these outcomes authorizes a
save or supplies an implicit answer to a closed-choice menu.

## Additional instructions

When a specialist has saved instruction text, **Additional instructions** opens:

| Option | Result in the draft |
| --- | --- |
| Keep current instructions | Return to review unchanged |
| Replace instructions | Use entered text or the readable contents of an instruction file |
| Append instructions | Retain existing text and append the new text/file contents |
| Clear instructions | Clear the instruction text and its source label |
| Back / Done | Return to review unchanged |
| Cancel | Cancel editing, retaining the draft and leaving the saved definition unchanged |

Blank replacement or append input preserves the current text. With no existing
instructions, the editor asks for text or a file directly. The existing `none`
shortcut clears text only when replacing; the explicit Clear action remains the
primary menu control.

Native pasted-text references are expanded to their actual readable file
contents before saving. An unreadable paste reference prompts again; the
placeholder is not stored as instructions. Markdown/text input files are read
as instruction content, never executed.

Purpose, output and instruction edits stay in the active CLI/profile draft
until **Save and enable for the next conversation**. Cancellation does not
overwrite the saved JSON. Reopen `/Update_subagent <name>` in the same CLI and
choose **Resume draft** to continue. Drafts do not survive restarting the CLI.
Saved changes apply to a new conversation; current prompts, tools and retained
conversation messages remain unchanged.

The previous subagent-menu and routing changes remain in place: no **Add
capabilities** or **Use standard tools** action, private additions remain
available, and automatic matching defaults to true while review and execution
permissions remain enforced.

## Implementation and verification

Existing source handlers:

- `science/integrations/hermes/cli_layer/specialist_editor_state.py`: optional
  answer conversion, missing-answer/cancel/timeout handling and paste expansion.
- `science/integrations/hermes/cli_layer/specialist_source_setup.py`: instruction
  navigation, file content loading and blank-purpose preservation.
- `science/integrations/hermes/cli_layer/specialist_wizard.py`: review-only edits,
  blank-output preservation and explicit final save.

The new `test_scientific_specialist_optional_input.py` exercises the real
modal-to-wizard adapter and store using temporary homes A → B → A. It verifies
optional versus required input, all navigation actions, file replacement and
append, native paste expansion, byte-identical saved files before explicit
consent, cancel/timeout draft retention and resumed saving. Existing helper,
menu, review and routing tests remain enabled.

The terminal evaluator now sends actual blank Enter submissions, navigates
Keep/Back/Done, appends a Markdown file, cancels, resumes the retained draft,
clears instructions explicitly and restores file-based instructions. Both
Hermes pins use fresh fixture profiles and a loopback transport, with no
production model calls, scientific jobs or copied live state.

Evidence, the source-parity comparison, source hashes and results are recorded
in the workspace's `evidence/specialist-optional-edits/REPORT.json`.

Final results: **564 SCI tests passed on each maintained Hermes version**,
with zero failures or skips. Both real Linux terminal qualifications passed
109 dialogs and 98 selected-row color checks, including all added optional-edit
flows. Both assemblies matched all 714 SCI-owned files; the existing 43/46
candidate/baseline patches are unchanged. No production runtime handler needed
rewriting, and the maintained source matches the independent test snapshot.

No commit or push is part of this request. Restart `sci-prototype` if running an
older process; save your specialist and use `/new` to load updated instructions.
