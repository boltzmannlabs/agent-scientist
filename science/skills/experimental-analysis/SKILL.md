---
name: experimental-analysis
description: Analyse experimental chemical data in SpecDeck to identify components, elucidate structures, assign signals and evaluate chemical explanations. Use for general analysis, rapid identification, comprehensive investigation and focused interpretation; not display-only requests.
---

# Experimental analysis

Establish what the supplied experimental evidence supports, within the user’s requested scope. For general sample analysis, pursue component identification, structural elucidation and assignment across the supplied techniques. Explicit user instructions take precedence.

Use the [SpecDeck skill](../specdeck/SKILL.md) for loading, report updates, presentation and evidence-link encoding. Choose scientific methods and investigation order appropriate to the data.

## Scope and depth

Address the user’s question using the relevant experiments. A focused question can require deep analysis without expanding to the whole sample.

Use standard analysis unless the request indicates otherwise:

- **Rapid:** establish the main result from diagnostic evidence, check material contradictions and identify what remains unexamined.
- **Standard:** investigate the main components and meaningful secondary findings, establish supported assignments and reconcile the available experiments.
- **Comprehensive:** pursue minor components, unresolved features and competing explanations; account for discernible experimental features within scope and explain remaining gaps.

Depth changes the extent of investigation, not the accuracy, uncertainty or evidence-linking requirements.

Before analysis, announce the selected depth in **bold** and briefly state the scope in a progress update, then proceed without waiting for confirmation.

## Required outcome

- Base findings on the supplied measurements. Distinguish observations, derived measurements and proposed interpretations. Record limitations that affect the conclusions.
- Record separately resolved features as individual observations, even when they share an assignment. Group features when they form one meaningful measured pattern, such as a multiplet, or cannot be resolved individually. Do not merge distinct resonances simply because they belong to the same component.
- Connect observations that refer to the same underlying identity within or across experiments. Keep distinct identities separate, including different resonances or ions supporting the same molecule.
- Link findings to the most specific molecular targets supported by the evidence: atoms, groups or whole components. Preserve unassigned findings and explicit alternatives; do not force assignments.
- Reconcile supporting and contradictory evidence across techniques. Repeated scans or derived representations of the same measurement do not constitute independent confirmation.
- Publish findings on the measurements they describe. Repeated detection across scans does not require an observation for every occurrence; retain distinct components, diagnostic ions and changes that matter to the interpretation.

Before concluding, compare the reported findings with the requested scope and depth. State the established results, unresolved evidence and limits of coverage. Observation counts alone do not establish completeness.

## Technique guidance

Read the references relevant to the experiments being analysed and apply their requirements at the requested depth:

- [NMR](references/nmr.md): resonance accounting, multiplets, measurements, correlations and atom assignments.
- [MS and HRMS](references/ms.md): ions, isotope patterns, charge states, adducts, accurate masses and fragmentation evidence.
- [LC–MS](references/lcms.md): chromatographic components, correspondence between ions and elution profiles, coelution and coverage across scans. Also read MS and HRMS for ion interpretation.
- [IR](references/ir.md): band assignments and structural evidence.

For other techniques, apply the same required outcomes using appropriate scientific methods. The references refine these requirements; they do not limit analysis to the listed techniques.
