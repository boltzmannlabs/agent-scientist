---
name: scientific-writing
description: Draft evidence-grounded scientific manuscripts and export Markdown, LaTeX, and PDF in a preprint or conference format.
version: 2.1+sci.2
author: K-Dense Inc.; Sci adaptation for Agent Scientist
license: MIT
platforms:
  - linux
metadata:
  version: '2.1'
  skill-author: K-Dense Inc.
  sci:
    category: science/research
    tags:
      - science
      - research
    related_skills:
      - citation-management
      - scientific-critical-thinking
      - scientific-visualization
      - llm-wiki
  upstream:
    url: https://github.com/K-Dense-AI/scientific-agent-skills
    revision: 49c6e97775eaa18ba791bebe23162a70ae601c18
---

# Scientific Writing Skill

Draft scientific manuscripts with traceable evidence. This package adapts K-Dense's workflow and helpers to the Agent Scientist runtime.

If asked for a paper, preprint, or manuscript, produce a full manuscript in the workspace and deliver the artifact paths. Use the active conversation's relevant study details, user-supplied sources, and the actual outputs of completed experiments. Read result files and analysis records before reporting their findings. An explicit request for an abstract or an outline can be answered at that scope.

For full-paper requests, read `references/manuscript_export.md`. Default to Markdown, LaTeX, and PDF and use the general preprint layout when no venue is named. Match the official kit and edition for AAAI or NeurIPS. Confirm what is missing rather than inventing research to fill a section. If the renderer or requested style is unavailable, save the completed Markdown and identify the specific missing dependency or style.

## When to Use

Use when the request needs the capability above. Apply the relevant steps to the user's scope; do not turn a small analysis into an unrelated end-to-end project.

## Prerequisites

- An approved isolated Linux scientific Python environment (Python 3.12 was used for the original validation). Resolve and verify its interpreter on this machine; no environment or dependency is installed by this skill.
- Reference dependency versions (check availability and compatibility before execution): Python standard library or guidance only.
- Optional prerequisites: No additional service is required for the core workflow.
- Companion skills (check availability with `skills_list`): `citation-management`, `scientific-critical-thinking`, `scientific-visualization`, `llm-wiki`
- Other skills named in upstream references are optional and may be absent. Use `skills_list` before loading one; a Python package is not a skill dependency.

## How to Run

Replace `<science-python>` in the examples with the verified interpreter path; it is a placeholder, not a shell command. Resolve `SCI_SKILL_DIR`, where used, to this installed skill directory. Check current tools first: prefer an authorized matching scientific tool, including Boltzmann when applicable. Use local execution only when appropriate or explicitly requested, and explain any fallback.

Use Sci `read_file` and `search_files` for inspection and `terminal` for execution. Read `references/upstream-workflow.md` and the relevant API reference before implementing an unfamiliar operation.

Run helpers with the verified interpreter and the absolute skill directory supplied by Sci:

```bash
"<science-python>" "${SCI_SKILL_DIR}/scripts/<helper>.py" --help
```

Choose an actual helper from the list below; the placeholder is not a command to execute. For Python snippets in references, use the same interpreter. Shell examples assume the skill directory as their working directory; use absolute task input/output paths and write artifacts to the task workspace, never into the installed package. Do not use bare `python`, automatic `uv run` environment creation, or upstream installation examples in place of the verified interpreter.

## Quick Reference

- `scripts/audit_claims.py` — CLI
- `scripts/check_consistency.py` — CLI
- `scripts/check_references.py` — CLI
- `scripts/lint_manuscript.py` — CLI
- `scripts/scaffold_manuscript.py` — CLI
- `scripts/export_manuscript.py` — CLI for reviewed Markdown, LaTeX, and PDF
- `scripts/select_reporting_guidelines.py` — CLI
- `scripts/validate_authorship.py` — CLI
- `scripts/validate_manifest.py` — CLI

## Procedure

1. Confirm manuscript type, audience, available evidence, and reporting guidelines; scope checks to the requested draft or revision.
2. Build an evidence outline and preserve the supplied methods, numbers, units, uncertainty, limitations, and provenance. Never invent studies, results, approvals, or references.
3. Use the local consistency, claim, reference, and manifest tools where applicable; report unresolved evidence and retain human responsibility for authorship and submission.

## Pitfalls

- Preserve input identifiers, units, provenance, sample hierarchy, and the distinction between retrieved facts, computed outputs, and interpretation.
- Do not assume optional services, datasets, credentials, GUI backends, or companion skills are configured. Explain a missing prerequisite before the dependent step.
- Examples in references include historical package versions. Verify the actual environment and record its dependency versions; changing packages requires approval and revalidation.

## Verification

Check exit status and scientific payload, not just whether a command ran. Verify shapes, units, record counts and identities, numerical tolerances, and output artifacts as applicable. Report methods, versions, assumptions, and unresolved limitations. Successful local tests do not establish live-service availability or scientific validity for a new dataset.

Detailed workflow: `references/upstream-workflow.md`. Upstream notices and revision are in `LICENSE.upstream.md` and `provenance.json`.
