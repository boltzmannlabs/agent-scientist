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
2. Start `/new` after enabling tools. `/model` selects qwen, glm, discoveryrsi or codex through `boltzmann_models` when this profile is authorized.
3. `/boltzmann_tools` shows scientific workflows. `/capabilities` distinguishes saved selections from the tools available in the current conversation. `/usage` reads the owning gateway's account snapshot.
4. `/Create_profile` selects skills, integrations, credentials and optional source access. The selectors show descriptions, counts, search and four entries per page. Their Select all/Clear selection controls cover the entire section, including hidden search results. `/Update_profile` starts with the profile's existing enabled selections. `/profiles_list` lists native profiles; `/activate` selects one and restores its conversation. No preparation command is required for the supported local/Docker flow.

Boltzmann credentials can be kept, explicitly copied from the active profile, or replaced with a masked new key. Verification failure offers retry, another credential, removal of tools or cancellation without repeating capability selection. Failed verification does not save the rejected key. Cancelling activation after saving leaves the new profile saved. New scientific profiles receive SCI's full execution policy; editing a profile preserves its existing persona.
5. `/Create_subagent` saves a named specialist. After `/new`, use `/subagent run NAME TASK`. `/subagent status`, `history`, `stop` and `steer` operate on owned runs. Stopping a child does not cancel a previously submitted scientific job.
6. Ctrl+/ or F6 toggles the side conversation. Ctrl+Q closes its view. Normal `/resume` shows retained user/assistant messages. The retired `/history` command is hidden from SCI help, the command palette and completion; typing it gives `/resume` guidance. `/export-chat` saves the human transcript as Markdown; an optional output path is supported in main and side views.
7. `/Add_tool`, `/Add_mcp` and `/Add_skill` preserve the SCI setup entry points. Configuration changes apply to new conversations; setup requests still need their normal execution and credential approvals.

In the side view, PgUp/PgDn or the mouse wheel scrolls the transcript. Drag text to copy; Ctrl+C copies an active selection rather than interrupting the chat. Main keeps its native terminal mouse/scrollback behavior.

To attach an image explicitly to a side assignment:

```text
/image /absolute/path/to/image.png
/btw Describe this attached image
```

The explicit side command transfers those attachments once. A hotkey view switch leaves pending main attachments with main. Image routing follows the selected model's vision capability/configuration. Pasted text and clarification responses stay with the visible owning conversation.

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
