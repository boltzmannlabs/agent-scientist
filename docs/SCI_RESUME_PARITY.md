# Original SCI resume interaction in the Hermes distribution

The resume presentation is adapted from the original SCI `sci_cli/session_picker.py`.
The original repository remains read-only; no profiles, conversations or credentials
are imported. The reference file SHA-256 is `2308e59ed56b19f1534736b107f8fe32a9b9ef884fed2c9bc7a306a2d01adf2b`.

## User interaction

- `/resume` opens **Resume conversation · <profile>** with a live **Search:** field.
- Rows contain **Conversation** and **Activity**, using SCI’s selection markers,
  styles, terminal sizing and narrow-terminal layout. IDs and message counts are
  not added to the visible rows.
- Type to search titles or IDs. Arrow keys move one row; Page Up/Down move ten.
  Fifty conversations load initially; moving beyond them loads another fifty.
- Enter resumes the exact selected ID. Esc or Ctrl+C cancels. An empty result says
  **No conversations found**. `/sessions`, `/sessions list`, `/sessions ls` and
  `/sessions browse` open the same picker.
- Side and internal conversations stay hidden. Current, unnamed and empty native
  sessions remain included, matching the original SCI picker.
- The selected conversation renders its retained user/assistant history. Saved tool
  calls are not rerun; model context and native compression remain separate from
  the displayed transcript.

## Integration boundary

`science/integrations/hermes/cli_layer/resume_picker.py` owns the picker. Its native
store adapter scans through side-only batches so old main conversations remain
reachable. `cli.py` passes the selected ID to native Hermes resume; authorization,
ownership and actual restoration remain native. Running main/side work or pending
messages block switching. Pending messages arriving while selecting are checked
again and kept in their original conversation. Merely searching or cancelling
never rebuilds the model prompt or changes the active session.

Direct `/resume <ID-or-title>` remains supported. This is SCI’s presentation with
an adapter to the current Hermes runtime, rather than a copied fork of the old
SCI conversation engine.

## Verification

Current evidence is retained outside the source tree under
`../evidence/sci-resume-parity/`. Both full SCI suites pass **500 tests**, with
**zero failures**, against the same maintained-source fingerprint. Actual Linux
terminal journeys pass on both pins (three loopback requests each). A real Windows
11 ConPTY journey passes seven loopback requests, including live-search resume,
complete retained human history, A → B → A switching, side views and background
completion/resume. Both assemblies verify 676 SCI edge files against their sources.
See `report.json` for the fingerprint and retained evidence files. Focused tests exercise real native SQLite stores in A → B → A homes,
205 newer side sessions, more than fifty main conversations, actual picker keys,
cancellation and pending-message guards. Real terminal journeys use loopback-only
inference with new profiles; no production scientific jobs are submitted.

## Load the change

Existing Python viewers keep already imported code. When idle, exit normally and
restart the same new-architecture installation:

```bash
cd /home/boltzmann20/storage2/sci-hermes-prototype/distribution
./bin/sci-prototype --state-set parity-review --cli
```

The existing new-installation login and conversations remain in that state set.
Do not copy the old SCI home, profiles or chats. No commit or push is part of this
UI change.
