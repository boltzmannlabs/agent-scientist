# Specialist contribution starter

Copy this directory to `science/subagent-catalog/<your-package-id>` on a contribution
branch based on dev. Replace identity, purpose, instructions, output, capabilities,
fixtures and license/provenance. Include complete supporting skill resources.

Use [the contribution guide](../../subagent-catalog/README.md) and
[package specification](../../../docs/SUBAGENT_PACKAGES.md). For a coordinator use
[the hierarchy example](../subagent-hierarchy.md).

Test the installed package in a fresh profile, inspect actual outputs, and fill the
local checks in `tests/validation.json`. The starter is not evidence that your package
works. After merge to dev, test that build and inform maintainers in the existing PR;
no evidence-only follow-up PR or integrated JSON receipt is required.

Never include keys, authorization receipts, chats, private profile data or installed
environments. Release snapshots and integrity locks are maintainer work.
