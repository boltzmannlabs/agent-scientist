# Try the independent SCI application

All commands below run the prototype. Your installed `sci` command and its state remain separate.

```bash
cd /home/boltzmann20/storage2/sci-hermes-prototype/distribution
./bin/sci-prototype --cli
```

The default home is `../data/application-v4/candidate`. A fresh home has no imported service credentials.

To run standalone guided onboarding first, use `./bin/sci-prototype setup --quick`. Boltzmann login/models is the first option. Cancelling the menu or secret prompt exits cleanly; an empty/rejected key reports failure without saving it. Once a key has been verified, cancelling model selection keeps that login and leaves the previous model settings unchanged. The completion message distinguishes these outcomes.

`./bin/sci-prototype boltzmann-login` authorizes Boltzmann without changing the selected model. Its masked prompt also cancels cleanly. Empty/rejected replacement keys return failure and preserve the working key, authorization and unrelated credentials.

1. Use `/boltzmann_login`, follow the platform link and enter the key in the masked field. Successful verification displays the account. Alternatively, `/login` opens model/provider management.
2. Start `/new` after enabling tools. `/model` lists the models returned by this authorized profile's gateway. First connection through `/boltzmann_login` selects Inkling for new conversations when available; reauthentication preserves your later choice. Quick setup keeps its explicit model picker.

Use `/boltzmann_logout` to remove the active profile's saved key and local authorization. It appears in command suggestions only when that profile has login state. This does not revoke the key on Boltzmann or cancel submitted jobs.
3. `/boltzmann_tools` shows scientific workflows. `/capabilities` distinguishes saved selections from the tools available in the current conversation. `/usage` reads the owning gateway's account snapshot.
4. `/Create_profile` selects skills, integrations, credentials and optional source access. The selectors show descriptions, counts, search and four entries per page. Their Select all/Clear selection controls cover the entire section, including hidden search results. `/Update_profile` starts with the profile's existing enabled selections. `/profile_list` opens a picker to select a native profile and restore its conversation; `/activate` also supports selecting one by name. No preparation command is required for the supported local/Docker flow.

Boltzmann credentials can be kept, explicitly copied from the active profile, or replaced with a masked new key. Verification failure offers retry, another credential, removal of tools or cancellation without repeating capability selection. Failed verification does not save the rejected key. Cancelling activation after saving leaves the new profile saved. New scientific profiles receive SCI's full execution policy; editing a profile preserves its existing persona.
5. `/Create_subagent` saves a named specialist. After `/new`, use `/subagent run NAME TASK`. `/subagent status`, `history`, `stop` and `steer` operate on owned runs. Stopping a child does not cancel a previously submitted scientific job.
6. Use `/side [prompt]` to open a temporary fork of the current conversation. You can open several and pick one with `/sides`. Ctrl+/ or F6 switches between main and the selected side. Ctrl+C copies a selection or closes the focused side when nothing is selected. Use `/rename [name]` to rename the current side. Closing a side discards its draft and interrupts its local turn. Side transcripts live in memory for the owning CLI connection. Use `/resume` and `/export-chat` for saved main conversations.

Sides can answer follow-up questions while main works. Each starts from the main context available at the moment you open it. Side clarification and one-time tool approval prompts appear in their own view. The workspace is shared, so files written or remote jobs submitted from a side follow their normal lifecycle. Use main for profile and provider changes, secret setup and other management commands.

Use PgUp/PgDn or the mouse wheel to scroll a side. Drag text to copy. Attach an image in main and send `/side Describe this attached image` to pass it to a new side. A keyboard view switch keeps unsent attachments with their original conversation.

For a fresh review home alongside an older running prototype:

```bash
./bin/sci-prototype --state-set review-20261113 --cli
```

This does not close or reuse the older view. Sign in separately in that new prototype home.

## Browser

```bash
./bin/sci-prototype dashboard --no-open
```

Use the local address printed by the server. The SCI browser includes chat, model management, profiles, scientific profile creation, skills, saved sessions and scientific workspace. A fresh backend can briefly report that its session store is initializing; it becomes available after the gateway opens.

Documentation opens the bundled local manual at `/manual`. The System page displays the SCI distribution and Hermes runtime versions separately. This prototype has no published update feed; upgrades follow the reviewed pin/rebuild procedure in [UPGRADES.md](UPGRADES.md), and the browser does not replace an assembled runtime in place.

The native updater also enforces SCI ownership through its install stamp. An attempted native in-place update is refused; upgrades require a reviewed distribution rebuild.

## Desktop

```bash
python3 distribution/scripts/desktop.py run
```

The desktop uses independent user data and the generated selected Hermes desktop framework. On this machine normal launch currently needs a working Chromium sandbox; see [desktop setup](DESKTOP.md). Both desktop versions passed real chat/reload/catalog checks under an isolated test display. This does not qualify a signed native installer.

## Switch the upstream test pin

```bash
./bin/sci-prototype --runtime baseline --cli
./bin/sci-prototype --runtime candidate --cli
```

These pins have separate data. Updating a pin follows [the upgrade procedure](UPGRADES.md), including rebuilding and running the same gates. Do not point either runtime at your existing `.sci` or `.hermes`.

## Execution environment during profile creation

Local profiles reuse installed host software with a separate workspace. This is not OS-level filesystem isolation. Docker profiles reuse the configured image and receive their own workspace; parent writable mounts, extra launch arguments, forwarded credentials and automatic current-directory mounting are not copied. The image is checked and pinned before the profile is published.

If the image is missing, the CLI creation flow offers retry, an explicit download approval or cancellation. Ctrl+C/Ctrl+Q during download stops the owned client and leaves the CLI open; cached layers may remain. No `/activate --prepare` is required. Browser/API creation reuses a cached image and reports unavailable setup; use the CLI flow when a download needs approval. Missing scientific dependencies are not installed merely by creating a profile.

An existing destination plugin can retain its private configuration during editing. Newly selected credentialed/custom plugins without a supported copy/authentication adapter require their native destination setup. Approved loaded plugins with reusable code use their real registered toolsets. Reused user-plugin code is linked to its installation; changing/removing that installation affects profiles using it. Plugin-wide host access is not per-tool filesystem isolation.

## Current conversation and specialist controls

- Enter queues ordinary messages while main or a side is working. Use `/steer <message>`
  to guide the active turn at its next safe boundary after the running tool batch finishes.
- The Queue row above the composer shows waiting messages. Press F9 or Alt+Q,
  or type `/queue`, to list, edit, or delete them without losing your composer draft.
  A message that already started cannot be changed through the picker. Replacing a
  waiting gateway message puts the edited message at the end of that queue.
- `/login` opens model and provider setup. Choosing a model saves it as the profile
  default and applies it to the current chat through the same checks as `/model`.
  The chat keeps its history. Finish active work first.
- `/activate omics` can offer reviewed creation of the optional Omics instruction starter
  when it does not exist. Existing profiles and disabled selections are preserved.
- Specialist instruction review supports keep, replace, append, clear, back and done.
  Markdown purpose-file contents are saved as instructions. Other source references are
  read on demand; adding a location does not approve upload.
- Hierarchy packages contain reviewed child dependencies and frozen assignment boundaries.
  Import/copy remains disabled until reviewed in its destination; no credentials or old
  conversation/run history travel with a package.

The browser provides separate chat queues, side discussion, explicit **Move chat here**
control, title search, voice input/read-aloud and artifact previews/downloads. A side fork
uses a saved snapshot; viewing history never replays tools. Moving an active chat requires
cooperation from its current owner. A foreign profile cannot take it over.

AgriFormulations runs in each profile's workspace through the managed package. See
[FORMULATIONS.md](FORMULATIONS.md) for the four skills and reproducible local commands.
The analytical wettability entry is explicitly unverified; its presence is not scientific validation.

While a main-conversation task runs with an empty composer, Ctrl+C opens **Cancel task /
Run in background / Exit**. Esc leaves the task running here. Background detaches this
terminal using the native gateway; it does not resubmit the assignment. Reopen the same
profile and use `/resume` to view its retained result. Ctrl+D retains native detach behavior.
A draft, selected side text, active voice recording or approval/setup modal keeps its existing
Ctrl+C priority. Stopping local inference does not cancel a previously submitted remote job.

Bare `/resume` and `/sessions` open the current profile's saved-conversation picker.
It uses SCI’s live Search field and Conversation / Activity columns. Type to filter,
use ↑/↓ or Page Up/Down to navigate, Enter to resume, and Esc to cancel. It loads
50 conversations initially and more as you navigate. An untouched launch does
not appear in history. Chats with messages, a saved title, or submitted work
remain selectable. Side and internal sessions are hidden.
The empty state says “No conversations found”; `/history` is not suggested.
Direct `/resume ID` or a title still uses native restoration and ownership checks.
Finish or clear queued messages before switching; the picker never discards them.

Use `/rename New conversation name` to name the current chat. Bare `/rename`
opens an input prompt. The saved name appears in `/resume`.

For an open classic CLI chat, SCI offers **Cancel** or **Move viewer**, as in
Perception Agent. The original terminal disconnects and the destination
attaches to the same CLI and running task. Use Ctrl+] to detach and `/resume`
or `sci-prototype --resume ID` to reconnect. A terminal started by an older
build or with `--no-daemon` must be disconnected from its original window first.
The web app has its own per-chat transfer, with a separate choice to wait
for or stop running work.

The picker includes saved CLI and web chats for this profile. Press Ctrl+O or F8
in an idle chat to browse its complete saved transcript. Tab jumps through tool
activity, Enter opens its saved details, and Esc returns to chat. `/export-chat`
exports the user and assistant messages, including messages retained after
compaction.

New SCI workspaces and profiles created through SCI's setup use a 90-day
retention window for ended chats. Hermes protects active and pinned chats.
Existing profiles keep their saved retention policy. Set `sessions.auto_prune`
to `false` in the owning profile to keep ended chats indefinitely.


SCI’s original welcome artwork, rotating Boltzmann logo, burgundy background and
profile/context status bar are now the CLI defaults. `/new` saves the departing
chat and starts a fresh viewer in the same terminal. Wait for its new welcome and
composer before typing the next request. Terminal defaults are restored on exit.
Existing viewers must be restarted normally to load updated presentation code.
See [UI_PRESENTATION_PARITY.md](UI_PRESENTATION_PARITY.md).

### YOLO command and experiment decisions

`/yolo` toggles approval bypass for the current conversation and persists it for resume. The startup `--yolo` flag keeps bypass enabled for that process. Hard blocks and explicit deny rules still apply.

With YOLO enabled, missing-input and data-change questions wait 120 seconds and use a supported recommendation only after a real timeout. Partial validation, unverified references and execution uncertainties proceed with warnings recorded. Provider switches and user-required approvals wait for an explicit answer without a timeout. Explicit approval also takes precedence over automatic experiment naming. Cancellation, skipped answers, failed or undelivered dialogs never authorize defaults. Policy decisions are recorded separately from user answers. Logout still requires an explicit Yes.

Outside YOLO, ordinary clarification behavior is preserved. Changed tool schemas apply to fresh conversations after restarting an older running gateway; existing conversation prompts remain unchanged.

### Research explainer videos

Type `/explain` in browser chat and select `/explain_video`, or run `/explain_video [optional direction]` in the terminal. Choose the suggested recent workflow, a specific starting user message, the whole retained conversation, or explicit research files and paper URLs. Review the scope and target length before confirming. For a workflow with several steps, choose its first request to include subsequent results. Only retained conversation history is available for selection. The command then asks which conclusion the video should end with: the one it takes from the session's last answer, one you type yourself, or skip, which keeps the first. The chosen conclusion is always the last thing on screen. For a 5 or 10 minute film it then asks whether to replay the dashboard in the video; the replay is drawn from the session, timed to the narration, and used only in the beat that says how the run went.

The selected evidence is frozen under the active profile’s `outputs/research-videos/<id>/evidence.json`. The ordinary agent follows the distributed `research-explainer` skill: it writes a claims ledger and a storyboard, passes the plan gate, speaks the beats with a local voice, renders the video and inspects the frames. No Boltzmann job is rerun automatically. Results stay profile scoped. The current prompt/tool cache is not rebuilt. Existing clients need reopening to load the new command; a fresh session also discovers the new skill.

The pipeline speaks protocol `sci-explainer/2`. The agent writes `claims.json`, where every number, name and conclusion points at the line of the result file that holds it, and `storyboard.json`: the beats, narration, shots and cuts for the chosen length (15, 30, 60 or 90 seconds). `sci --run-module science_layer.explain_video_backend plan <storyboard.json>` checks the storyboard against the protocol and re-reads every claim from its file. Lengths run from 15 seconds to 10 minutes; the long ones are written in chapters. `film` times every cut to the spoken words, renders, and verifies the result; beside the MP4 it writes a `.vtt` caption file, a contact sheet and `verification.json`. By default captions are not burned into the picture and the stage shows only a small epistemic badge; a storyboard can ask for either. Structures come from their coordinate files and are drawn with Mol*; a small molecule may be given as SMILES and gets a generated 3D conformer. A film opens on a cinematic 3D pass over the real molecule. Further shot kinds come from scene packs: data charts and visual tables read from result files, ligand interaction maps and 3D pocket poses, reaction routes, spectra, sequence tracks, crystal lattices, result images, , illustrative stills that move and a labelled schematic of an embryo dividing. Chart bars, large numbers, cards, pipelines and tables take their values from the claims ledger. No generative video model and no hosted speech service is used. `sci --run-module science_layer.explain_video_backend prepare-video` installs once what the first film needs: the render environment, the local voice engine and its model files, Mol* and a browser, and a small open-source depth model for illustrations with parallax. Existing speech is reused only when the narration and its settings are unchanged; an existing MP4 is never overwritten.

The agent must look at the contact sheet and the stills before it delivers; a prepared evidence bundle alone is not a finished video. Renderer dependencies live in an isolated managed environment; no separate LLM login is required. A machine without a GPU still renders: structures draw at a lower resolution without ambient occlusion, and held pictures are encoded once. The default narrator is a female voice that says science terms the way a researcher does (CRISPR as "crisper", Cas9 as "cas nine"). Every film opens on its question and ends on the conclusion the user chose. Set `"resolution": "4k"` in the storyboard for a 3840 by 2160 video. A GPU whose memory is mostly taken by other programs is handled without a blank frame: every 3D layer is drawn once before the film starts, and if the browser then withdraws its graphics contexts the film is rendered with smaller structures or in software, and the render log says so with a `note:` line. Native Windows rendering still requires platform qualification.

Storyboards written for the older protocols (`protocol_version` 2 or 3) still render through `sci --run-module science_layer.explain_video_backend run /absolute/path/storyboard.json /absolute/path/explainer.mp4`. Do not write new ones.
