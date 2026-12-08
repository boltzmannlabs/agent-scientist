# Full-paper workflow and export

## Draft from evidence

1. Determine the study type, target audience and requested format. Use the current conversation and files the user provides or approves. Treat assistant summaries, example data and incomplete runs as leads. Check the recorded methods and completed artifacts before turning them into claims.
2. Inventory the research question, inputs, actual methods, result tables, figure sources, run IDs or versions, and references. Use the evidence ledger and reporting-guideline helpers. Keep a companion list of missing details and their effect on interpretation. Include only author-approved names, affiliations and disclosures.
3. Save the draft in the workspace with one title and abstract in YAML front matter and Markdown sections below. For an empirical paper include Introduction, Methods, Results and Discussion, with conclusions, relevant declarations and verified references. Choose sections appropriate to the study type. Describe limitations and missing uncertainty alongside the results they qualify. Identify fictional examples prominently.
4. Run the applicable claim, consistency, citation and reporting checks. Keep a manuscript with unresolved evidence or review requirements labeled as a draft. Formatting and compilation do not certify it for submission. Check page limits, figures and table readability, required checklists, anonymity, disclosures and authorship against the target's current rules.
5. Export and inspect the PDF. Verify that the output files exist, then deliver links or absolute paths to the PDF, Markdown and source. Summarize the unresolved reporting gaps separately.

## Manuscript input

```markdown
---
title: Evidence-Based Paper Title
author:
  - Verified Author Name
abstract: |
  The study question, methods, findings and limitations supported by the evidence.
---

# Introduction

# Methods

# Results

# Discussion
```

Use standard Markdown tables, verified inline citations and a References section.
For figures, place the approved PNG, JPEG or PDF files next to the draft in
`figures/` and reference them as `![Caption](figures/figure-1.png)`. Use ordinary
Markdown math with supported LaTeX commands. Review-mode export removes author
and date metadata. Review the actual text, figures, acknowledgments, links and
self-citations for identifying information.

## Local renderer

Use Pandoc 3.x and a local TeX installation. AAAI-27 requires pdfLaTeX.
Preprint and NeurIPS exports can also use Tectonic with a populated package cache.
Install the official tools and the venue's LaTeX dependencies through the
environment's usual approved setup. With Tectonic, prepare missing packages on a
public example with the same style. The exporter compiles locally and uses
Tectonic's cache-only mode. It
generates a new folder containing `paper.md`, `paper.tex`, `paper.pdf`,
`export.json`, and any referenced figures and approved venue style.

```bash
python3 scripts/export_manuscript.py /workspace/draft.md \
  --target arxiv --output-dir /workspace/paper-export

python3 scripts/export_manuscript.py /workspace/draft.md \
  --target neurips --style /approved-kit/neurips_2026.sty \
  --output-dir /workspace/neurips-draft

python3 scripts/export_manuscript.py /workspace/draft.md \
  --target aaai --style /approved-kit/aaai2027.sty \
  --output-dir /workspace/aaai-draft
```

| Target | Which format to use |
| --- | --- |
| `preprint` or `arxiv` | General article layout. For arXiv, keep the portable LaTeX source and its figures together. Check submission processing requirements. [arXiv TeX instructions](https://info.arxiv.org/help/submit_tex.html) |
| `neurips` | Use the official style from the requested year. Default to anonymous main-track review. Use `--mode preprint` for the venue's preprint style. Check the track's paper checklist and rules. [NeurIPS 2026 call for papers](https://neurips.cc/Conferences/2026/CallForPapers) |
| `aaai` | Use the official style from the requested year for anonymous two-column review. Complete the separate reproducibility checklist as required. [AAAI-27 submission instructions and Author Kit](https://aaai.org/conference/aaai/aaai-27/submission-instructions/) |
