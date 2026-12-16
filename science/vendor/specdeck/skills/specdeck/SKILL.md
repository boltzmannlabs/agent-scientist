---
name: specdeck
description: Use for spectra, experimental measurements, molecular structures, reaction schemes and SpecDeck reports. An interactive chemistry workspace for viewing, analysis, assignment, drawing and explanation. Also use to create, open, search and update interactive reports. Also use when explicitly asked to export SpecDeck reports as interactive HTML files or collections.
---

# SpecDeck

A report means an interactive SpecDeck report in the viewer. Use the installed SpecDeck MCP tools to create and update it. Explicit user instructions take precedence.

Never create exported reports or downloadable packages, including PDF, HTML or ZIP files, unless the user explicitly requests an export.

## Open and prepare data

For supplied experimental files or a data path, load all experiments within the requested scope before interpretation. Open a faithful interactive view as soon as prepared data is ready, without waiting for other inputs. Prepare only what display needs before starting peak catalogues or assignments; explain omissions.

Discover all files within the requested scope and unpack archives with host tools; preserve originals and prepare output separately. Prefer processed spectra. Label tabs by measurement type from initial loading (e.g. ¹H NMR, COSY, IR), using the available experiment information. Use overview views for large measurement collections rather than a tab for every record.

Use `prepare_spectra` for supported datasets. Otherwise, inspect and extract the supplied measurements with external tools into the viewer’s array contract. Attempt this before asking for another format. Preserve signs, units, acquisition order and provenance; record transformations and limitations. Never substitute synthetic data for missing measurements.

Use image views for supplied scientific figures or specialised renderings, not agent-drawn substitutes for spectra or native views.

Open the prepared `package_path` or authored report with `open_report`. Add remaining experiments with `write_datasets`. Once opened in this chat, update the same report without reopening unless requested. Use `specdeck_home` when the user requests the library.

## Update the report

Retain `report_id`; use `write_datasets` for data and `update_records` for field edits. The existing viewer updates automatically as the report changes. Use stable record IDs and the current `expected_revision`; inspect and reconcile conflicts. For generated batches pass `data_path` rather than reading JSON back into chat.

Use `inspect_dataset` to read numerical values from saved traces or grids. For large reads, set `output_dir` to write local analysis files; these do not count as report exports.

Publish useful findings in coherent batches as analysis progresses.

Use native selection context for “this peak/atom/region”. Selected regions are temporary context, not scientific observations or authorization for unrelated actions.

## Record and link evidence

Record findings as observations anchored to the relevant measurements. Reuse entities when observations refer to the same underlying identity, within or across experiments; entities may remain unassigned. Link observations directly or through entities to the most specific molecular targets supported by the evidence: atoms, atom groups, or whole molecules when only the component is established. Represent uncertainty and assignment ambiguity explicitly. Revise observations and their links as evidence changes. Define entity kinds as needed.

Set `classification: "non-analyte"` (red) for recognised solvent and impurity observations, including their integrals, in every spectrum where they appear. An unidentified impurity is still non-analyte. Use `"analyte"` (teal) for signals attributed to the analyte, and `"unclassified"` (grey) for experimental artifacts, signals whose role is unresolved, or expected signals not observed. Retain satellite and aliased signals; classify them by their attributed source. Attach integrals to the region observations they measure.

Retain background for future analysis in `context` on the record it describes, and supporting metadata as freeform JSON in `details`. Keep findings and caveats for the chemist in the human-facing `summary` or `explanation` on the relevant molecule, view, observation or report. Use dedicated fields for measurements where available; store additional measurements and method metadata as structured JSON in `details`. See the [observation reference](references/observations.md).

## Present findings

Present the initial analysis as an experimental workspace: clean, annotated spectrum views with clear experiment labels and simple grouping by sample, technique or condition. Present spectra as a whole rather than splitting them into focused regional views. Set initial display limits to show the main signal distribution clearly, retaining relevant weaker signals and annotations. For collections of measurements or derived traces, select views that help the chemist assess the sample rather than giving every record a tab. Reserve additional focused views for follow-up analysis.

Never dump raw records, exhaustive feature catalogues or processing diagnostics into the viewer. Do not work around table limits by splitting a collection across multiple tables or tabs, or create tabulated copies of plotted measurements solely for evidence linking. This applies regardless of the requested depth of analysis. Keep the underlying data available for inspection and present findings that a chemist can meaningfully review.

Write annotations for quick reading: aim for a short `title` stating the finding, one compact `summary` line of measurements or evidence, and optional `explanation` giving a brief interpretation or qualification. Use direct scientific language and conventional notation. Report numerical values to a precision justified by the measurements and their uncertainty; preserve full precision in the underlying data. Keep essential uncertainty visible; avoid repetition. Expand when needed for clarity.

When presenting identified or proposed components, include a molecule gallery showing them together. Use reaction schemes when they help explain the findings. Distinguish proposed explanations from established findings.

Explain findings in chat. Do not render narrative analysis as images or text-only scheme tabs.

In Codex, link key spectral findings in your explanations to the relevant observation or region using URLs returned by `get_view_link`.

Inspect the viewer when requested or when a suspected display issue needs checking.

## Runtime and references

Choose scientific methods appropriate to the data. Run Python through the installed plugin's launcher: `sh "<plugin-root>/scripts/science" python prepare.py` on macOS/Linux, or `& "<plugin-root>\scripts\science.cmd" python prepare.py` in Windows PowerShell.

On `runtime_unavailable`, execute the returned `setup_command` through the host execution tool and retry. For a missing MCP connection, report it and request reconnection; do not substitute the original SpecDeck runtime or an ad hoc MCP client.

For experimental interpretation or analysis, use [experimental analysis](../experimental-analysis/SKILL.md).

Consult details for the operation at hand:

- [Preparation](references/preparation.md): raw/image inputs and preparation failures.
- [Array/view contract](references/contract.md): authoring custom datasets or views.
- [Reaction schemes](references/schemes.md): items, groups, arrows, 2D/3D, retained artwork and preview.
- [Molecules](references/molecules.md): SMILES/CXSMILES, schemes, atom IDs and 3D. Molecule-only requests need no spectra.
- [Observations](references/observations.md): annotation fields, anchors and marker placement.
- [Evidence](references/evidence.md): optional shared entities and exact/collective/ambiguous molecular assignments.
- [Integrals](references/integrals.md): visible integration curves or scalar areas.
- [HTML export](references/html-export.md): explicitly requested interactive HTML viewing copies, single reports, and collections.
- [Runtime](references/science-runtime.md): setup, diagnostics and additional software.

These same references are available as MCP resources at `specdeck://docs/<name>`.
