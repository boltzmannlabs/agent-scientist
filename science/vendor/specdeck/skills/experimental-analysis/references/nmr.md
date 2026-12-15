# NMR analysis

Check chemical-shift referencing before assignment or annotation. Where a reliable chemical-shift reference supports correction, shift the dataset’s ppm coordinates and update any existing annotations and reported shifts consistently. Record the reference and applied shift in `details.processing`; state when referencing cannot be verified.

Record distinct resolved resonances separately, including solvent and impurity resonances within the analysis scope. A multiplet may be one observation with its resolved line measurements; separate carbon resonances remain separate observations even when assigned to the same component.

Use measured shifts, multiplicities, supported couplings, useful integrals and correlations to establish assignments. Preserve overlap and assignment ambiguity. Connect observations of the same resonance across experiments through shared entities, and assign them to supported atoms or groups.

## Comprehensive analysis

- Account for every discernible signal across every supplied spectrum, including analytes, solvents, impurities and unresolved features. Publish an observation in each spectrum where a signal occurs, even when its identity is already known from another spectrum. Multiplets and coherent artifact regions may be grouped; do not count noise fluctuations as separate resonances.
- Record measured chemical shifts and, for 1D signals, resolved line positions, line shape/multiplicity, widths, supported coupling measurements and useful integrals. Fit line shapes where the data support reliable estimation; NMR-ESPy is available, but the method must suit the data. Distinguish measured line spacings, fitted parameters and inferred proton counts; record overlap or resolution limits rather than inventing measurements.
- Link NMR observations through shared resonances (stored as entities) and assign them to supported component atoms or groups. Preserve unassigned resonances and explicit ambiguity, including unresolved stereospecific assignments. Document condition-dependent chemical-shift differences. See [evidence representation](../../specdeck/references/evidence.md) when encoding links.
- Investigate the structures of minor components as well as the main analyte. Show supported solvent and impurity structures and assignments in the viewer; label tentative identities and leave insufficiently constrained components unidentified.
- Investigate stereochemistry where relevant, testing alternative configurations against the available experimental evidence. Show supported stereochemical assignments and link their supporting observations; distinguish relative from absolute configuration.
- Before describing the analysis as complete, reconcile the observed signals with the published evidence in every spectrum. Report unaccounted regions, unresolved structures/assignments and unavailable measurements explicitly. Annotation counts alone do not establish completeness. Deliver a concise account of identified components, evidence, uncertainty and remaining gaps.

Choose methods and investigation order appropriate to the data. Complete signal accounting does not guarantee unique structures: pursue unresolved evidence, then state what prevents resolution and what additional evidence would help.
