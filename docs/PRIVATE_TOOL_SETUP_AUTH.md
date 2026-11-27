# Private specialist tool setup and model ownership

Use `/Update_subagent <name>` → **Add for this subagent only** →
**Add tool (link or request)** to prepare an integration without enabling it
for the whole profile. The separate setup conversation uses the owning
profile's selected model and login. It does not require a second model login.

The setup agent's tools, service credentials, configuration and files remain
under that specialist's `subagent-data/<id>/` directory. Model credentials
are resolved in the owning profile, held only for inference and never copied
into the private directory or exposed through its tool secret scope. Another
profile cannot use that binding. Normal named-specialist permission checks
remain separate from setup and are unchanged.

Before this fix, the native CLI's `GatewayAgent` proxy intentionally held no
API key. Private setup tried resolving that absent key after switching into
the private directory. Boltzmann model access then looked for authorization
there rather than in the authenticated owner. Initialization raised
`ProviderNotConfiguredError`, which escaped the editor's narrower error handler.

The SCI-owned setup adapter now resolves the selected route's credentials
before changing tool scope. A temporary, context-local model-owner binding
covers setup construction, inference and cleanup. Boltzmann requests still
recheck the owner's current authorization, endpoint and available model;
the binding does not grant scientific tools or make an unauthorized owner valid.
The setup retains the selected model, transport and endpoint, with no automatic
fallback to another provider. No Hermes core modification is required.

Setup failures now return to the specialist review with a visible
**Private setup stopped** message. The saved definition is unchanged and the
draft remains available in the same CLI/profile. Approved partial downloads,
configuration or files may remain in the reported private directory. Discovery
is not automatically continued after a failed attempt. Cancel remains cancel;
it does not authorize a retry or publish grants. Cleanup restores the parent's
session and tool-resolution context even if closing the setup agent fails.

Review installed additions and choose **Save and enable for the next
conversation**, then `/new`, to use newly approved capabilities. The current
conversation's prompt, tools and history are not rebuilt by setup.

Regression coverage uses temporary homes and controlled responses through
the real native proxy, provider resolver, setup agent and file-tool dispatch.
It covers A → B → A, a second keyed provider route, private credential scope,
cross-profile rejection, saved-state and cached-prompt preservation, and
construction/run/cleanup/cancellation failures. External network transports
are blocked; no production model requests, uploads or scientific jobs run.

```sh
python3 distribution/scripts/test.py candidate --file test_scientific_private_tool_setup.py
python3 distribution/scripts/test.py baseline --file test_scientific_private_tool_setup.py
```

This fixes SCI's private setup ownership and error handling. GLM gateway
quota or rate-limit cooldowns are independent service conditions; this
change does not bypass them or qualify previously blocked live workflows.
