# Boltzmann login and workflow registration repair

Authentication and instruction registration are separate. A valid saved key and
an authenticated account panel do not prove that a previously started gateway
registered `boltzmann:tools` in the profile's skill registry.

## Observed failure

The existing main gateway had started before the SCI registration corrections.
It exposed the five connector helpers but `skill_view('boltzmann:tools')` failed.
A new CLI or `/new` reused that gateway; neither restarted it. Newly created
profiles could succeed because they received a fresh profile-scoped registration,
which did not repair main's cached registration.

The old authorized execution prompt also told the model to request
`/boltzmann_login` for missing skills. That instruction confused a workflow setup
failure with an authentication failure and produced the reported repeated login
advice.

## Corrected behavior

- Bundled workflow instructions register independently of credentials. Execution
  still requires the owning profile's key, authorization and module permissions.
- After successful login, `finish_login` uses Hermes' existing profile-scoped
  plugin reload mechanism and checks the execution gateway's `workflow.get` RPC.
  Updating only the frontend's registry is insufficient.
- A gateway-owned login uses its already refreshed local registration rather
  than synchronously asking its own control socket to re-enter the event loop.
- A cold installation waits for normal startup. An existing gateway that cannot
  confirm registration reports the reload/restart requirement while retaining
  the successful login. It does not request another key.
- Explicitly disabled skills remain disabled. Missing registration and rejected
  authentication produce distinct outcomes.
- Existing conversations keep their cached prompt and tool schemas. Newly enabled
  tools and changed instructions apply to a new conversation.
- Authorized sessions are no longer instructed to repeat login merely because a
  workflow skill cannot be found.

The shared finalization path covers quick setup, `/boltzmann_login`, and the web/RPC login flows.

## Implementation files

- `science/boltzmann/gateway_activation.py`: native owner reload, read-only
  workflow lookup and truthful activation notices.
- `science/boltzmann/onboarding.py`: shared successful-login finalization.
- `science/boltzmann/execution_policy.py`: separate missing instructions from
  authentication failures.
- `science/integrations/hermes/plugin.py` and `cli_layer/setup.py`: route CLI and
  quick setup through the same finalization.
- `science/integrations/hermes/rpc.py`: profile-scoped `workflow.get` lookup using
  the real `skill_view` implementation without preprocessing or scientific work.
- `tests/plugins/test_scientific_gateway_activation.py`: stale-registration
  recovery, A → B → A ownership, rejected replacement, unavailable gateway,
  self-notification avoidance and explicit skill exclusions.
- `evals/compatibility/boltzmann_wire.py`: actual native gateways and controlled
  service responses, including deliberately removed registration and late login.

No Hermes core patch or new scientific tool was added for this repair.

## Applied to the running installation

The main gateway was confirmed idle, drained through its native control socket,
and restarted. No forced kill was used. Credentials, authorization, SOUL files,
all retained messages and saved system prompts were checked across three profile
homes before and after restart and remained unchanged.

The repaired execution gateway confirmed:

```json
{"authorized_locally": true, "skill_available": true, "error": null}
```

The previously failing conversation successfully resolved the real
`/boltzmann:tools` skill directive without submitting it as a model request.
Its `/boltzmann_status` handler authenticated successfully and rendered available
and frozen credits with two decimal places. The native post-login reload path
was also exercised against main, preserving its credentials, history and prompts.
No new credential was entered and no production scientific job or model request
was submitted during the repair.

Start `/new` to use the updated session instructions. The saved login is retained.

## Verification

- Six focused files: 13 passed, zero failures.
- Full owned suite: 533 passed in 94 files on each pinned Hermes runtime.
- Maintained source matches both full-suite input fingerprints.
- Native gateway wire qualification passed on both pins: three deliberate
  missing-registration recoveries in A → B → A, real control sockets/RPC and
  controlled service responses. External transports were blocked, with zero
  production jobs, model requests or deductions.

Evidence: `../evidence/gateway-skill-repair-41a79eac/`. Earlier deliberately stale
or diagnostic attempts are distinct from final passing checks. This repair does
not count overlapping focused tests as additional unique coverage. Source and
assembled edges are synchronized on both pins. No commit or push was made.
