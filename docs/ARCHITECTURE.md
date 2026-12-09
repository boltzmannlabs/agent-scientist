# Architecture and ownership

Agent Scientist is assembled from exact Hermes commits plus SCI-owned packages/resources. The official reference is external and fetch-only. Disposable runtime trees are not maintained forks. Existing installed applications and state remain untouched.

SCI-owned source is maintained independently in `https://github.com/boltzmannlabs/Agent-Scientist.git`. Official Hermes source is acquired from the repository and commits in `distribution/upstream.lock.yaml`; it is not vendored into the SCI Git history. Installation creates the reference, generated runtimes and private application data as siblings of this source checkout.

```text
upstream/hermes/  (official origin; push disabled)
         | exact commit in distribution/upstream.lock.yaml
         v
builds/<pin>/  <- science/ + distribution assets + reviewed compatibility patches
         |
         +-- native Hermes agent, gateway owner, database and execution backends
         +-- SCI plugin/provider, CLI subclass and frontend contributions
         |
         v
independent PM environments + dedicated prototype data/<generation>/<pin>/
```

## Source ownership

| Location | Owns |
| --- | --- |
| `science/boltzmann/` | Authorization, API contracts, validation, five connector operations, scientific catalog, receipts, models/account display and existing job APIs |
| `science/specialists/` | Definitions, grants, source libraries, revision snapshots and native delegation adapter |
| `science/skills/` | Distributable scientific instructions and resources, including four AgriFormulations instruction bundles |
| `science/vendor/` | Versioned, checksum-verified AgriFormulations wheel and provenance; dependencies installed through PM |
| `science/templates/` | Reviewed specialist/package authoring templates |
| `science/integrations/hermes/` | Host adapter, provider profile, CLI subclass, shared inference policy and dashboard/desktop contributions |
| `distribution/branding/` | SCI identity, soul, SVGs, CLI skin and dashboard theme |
| `distribution/patches/` | Generic native seams needed by concrete SCI consumers; older-pin official RPC backport |
| `distribution/scripts/` | Assembly, PM builds, UI preparation, integration qualification and provenance verification |
| `ui/web/`, `ui/apps/shared`, `ui/apps/ui` | SCI browser application and its design system |
| `ui/native/`, `ui/native-baseline/` | Ignored generated current Hermes desktop workspace, with reviewed SCI overlays |
| `tests/plugins/`, `evals/compatibility/` | Scientific behavior, authorization, isolation, compatibility and upgrade gates |

The source distribution uses an assembler; `pip install .` is not a qualified standalone SCI installer. Assembly places owned source/resources at the native plugin and wrapper import locations and creates distribution entry-point metadata. It does not replace Hermes's agent loop, scheduler, database, delegation engine or desktop framework.

## Runtime boundaries

Hermes remains the single gateway/session writer. CLI profile changes detach one view and reconnect the wrapper to the selected native profile. Each terminal `/side` captures the current main context in memory. The gateway scopes it to the authenticated connection, profile and parent session. Side turns use their own agent, approval prompts and response buffers, with the same workspace as main. The CLI reads those buffers over a scoped RPC. Side history and drafts live in memory and are released when their side or owning connection closes.

Side output follows its own prompt-toolkit surface, including output arriving while another side is selected. Main output waits for the main view. Mouse reporting follows the visible screen. Attachments move to a new side only when explicitly sent with `/side`.

Profiles separate configuration, research-service keys, authorization, workspaces and histories. The explicit inference-library policy shares LLM availability/authentication only. Main and every profile keep their selected models; a shared definition does not silently change an existing conversation. Native frozen session configuration remains frozen, while revocation checks and rotating Codex credential references are resolved at request time.

New scientific profiles obtain their complete execution policy from the distribution's branding asset through the host adapter. Existing private personas are preserved during updates. Credential verification failures are a distinct pre-publication error: the CLI can retain a draft and request an explicit retry or another key without treating an I/O failure as authentication. Copies snapshot the reviewed source key, with the secret excluded from its representation.

Profile activation reads retained history through native read-only `SessionDB`. A newly published database may still be receiving its schema from its native owner, so missing-schema reads receive a short bounded retry on the same connection. The adapter does not repair or initialize that database. Persistent/unreadable history leaves the current profile active and reports the problem; it cannot silently become a new empty conversation.

Codex file reuse stores a reviewed source/account reference. Codex owns refresh; SCI does not duplicate or rotate that client's refresh token. Authentication success is confirmed with a read-only check. Different account/workspace identities require review. OS keychain storage is not falsely treated as a readable file store.

Boltzmann credentials never inherit from another profile. The native provider obtains its current authorized key through the SCI client wrapper, including asynchronous auxiliary work. The model gateway owns billing; SCI only displays returned usage/account fields.

Specialists delegate through Hermes with frozen instructions and grants. Private scientific capability homes use the owning profile's model authentication. Copies/imports require destination review and omit credentials, source references and run history. Saving a new definition does not rewrite a live conversation's prompt.

## Upgrade boundary

Every generic core modification is a checked patch, not a scientific conditional hidden in Hermes. Candidate currently uses 33 patches; baseline adds two official RPC compatibility backports and one older-signature title-search patch (36 registered patches in total). Ordered-series verification reverses/reapplies patches in scratch space, checks changed upstream files against the manifest, and checks owned-source parity. See the patch register for exact consumers and removal criteria.

The complete current native desktop is generated from the selected pin. Both renderer and Electron main are bundled from that prepared workspace, so SCI branding changes reach the running application. Its plugin API supplies scientific navigation/onboarding. The SCI browser renderer remains a separate build against adapted native endpoints.

## Protected state

Launcher, environments, XDG directories, gateway locks, workspaces, build/cache output and evidence are rooted under the prototype. No automatic migration reads existing live credential stores. An explicit Codex reuse choice is the only supported external credential reference; qualification uses fake file stores. Live-state migration remains a separate, reviewed copy-only operation.

The launcher explicitly sets Electron's existing `HERMES_DESKTOP_USER_DATA_DIR` to the owning profile's `desktop/`. The generic Python GUI-data reader honors that same override, so data-only cleanup plans do not pick a separate installation's default desktop directory. Linked desktop destinations are refused before initialization. Native sealed-tree ownership already refuses code update/uninstall; SCI does not add a replacement remover or bypass that protection. The current assembly keeps the native external-update stamp.

## Current parity additions

The SCI provider owns exact retired-gateway migration, authorized model discovery,
wire-only DiscoveryRSI normalization and returned account presentation. Native context
compression consumes provider-owned context/output limits. Scoped scientific YOLO policy
uses the existing clarification mechanism; explicit provider/user approvals have no timeout.

Specialists add frozen assignments, recorded submission effects and reviewed child grants
over native delegation. Hierarchy packages install child-first and require destination review.
No second scheduler, model loop, scientific database or service billing implementation is added.

The owned browser adds voice controls, editable FIFO queues, reference-only side forks,
cooperative chat handoff, ranked title search and scoped artifact previews/downloads. Native
transport identity, canonical ownership, request idempotency and file-ticket authorization
remain the boundaries. Saved main model effort uses the existing single config save.

Profile activation and `/login` use native contexts. The optional Omics starter creates a new
reviewed native profile with instruction bundles; it copies no existing user profiles or chats.
AgriFormulations receives an explicit owning workspace rather than using a legacy home fallback.

See [the implementation ledger](IMPLEMENTATION_PROGRESS.md) for step-specific acceptance and
[the qualification report](PARITY_REPORT.md) for final evidence and remaining release gates.

Running-task choices reuse native modal rendering and gateway detach. SCI adds its
Ctrl+C menu in the CLI subclass; native Ctrl+D continues to work. Closing this viewer
does not create another worker/service or resubmit the model request. Explicit detach
also closes temporary side conversations and interrupts their local turns.
