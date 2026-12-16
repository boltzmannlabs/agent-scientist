---
name: create-scientific-report
description: Create or revise PDF reports from SpecDeck, only when explicitly requested by the user. Not for general PDF tasks or interactive SpecDeck reports.
---

# SpecDeck PDF reports

The bundled Typst template gives the house style: two-column A4, Source Serif 4 and Inter, teal accents. The bundled
figure exporter draws spectra from saved SpecDeck views with SpecDeck's own plotting code, at their printed size.
Follow the user's requested content and scope. Choose the narrative and section order to suit the analysis; the starter is not a required report structure. Never add the user's name as an author automatically.

For single-compound characterisation reports, follow the [characterisation report reference](references/characterisation-report.md).

## Set up a workspace

1. Export the saved report with SpecDeck's `export_report` tool into `<workspace>/export`. Exporting only reads the
   report and never changes the library.
2. Copy [the blank starter](assets/starter/report.typ) and [the figure list](assets/starter/figures.json) into the
   workspace. Alternatively, revise an existing report.

Write the text from the saved report, which you can read with SpecDeck's `inspect_report` or in `export/report.json`.

## Figures

**Spectra.** Spectra, chromatograms, mass spectra, IR, UV–vis and 2D contour plots come from saved views.

1. List the views:

   ```sh
   sh <plugin>/scripts/pdf figures views export
   ```

2. Describe each figure in `figures.json`: its views, a size (`column` 90.5 mm or `full` 187 mm), a height in mm and,
   optionally, windows and panels. [The figure reference](references/figures.md) has every field.
3. Render all of them into `figs/`:

   ```sh
   sh <plugin>/scripts/pdf figures figures.json
   ```

The exporter keeps each view's saved data, display scaling, styles and observation markers. Re-render after any change;
never edit the SVGs by hand. To preview a figure at its printed size before building the report, run
`sh <plugin>/scripts/pdf build figs/name.svg`, which writes `figs/name.png`.

**Molecules.** Draw them from the export with SpecDeck's own depiction code. This keeps the saved layout and stereo
bonds, and every molecule prints at the same bond length (5.1 mm). The packaged command uses SpecDeck's managed scientific runtime.

```sh
sh <plugin>/scripts/pdf molecules export                        # list the molecules
sh <plugin>/scripts/pdf molecules export product etoac --out figs
```

Optionally highlight atoms or substructures to clarify assignments or comparisons; see the [molecule figure reference](references/molecules.md).

Optionally number atoms or adjust label positions; see the [molecule figure reference](references/molecules.md).

**Schemes.** SpecDeck's `render_view` tool returns a saved scheme view as SVG; save it in `figs/`. Do not redraw
molecules with RDKit's default styling.

**Instrument images.** Images such as printouts are files under `export/data/`, listed in `report.json` `assets[].file`.
Copy each one into `figs/` with its proper extension, and use it unchanged or cropped.

**Choose figure width for readability.** Use column width when the content is clear at that size; use full width when extra space helps show detail or compare panels.

**Placing figures.** Place every figure at its natural size with `natural(...)`. Without it, Typst can shrink a figure,
or crop it, to fit the space left on a page.

```typst
#figure(natural(image("figs/carbon.svg")), caption: [#claim[Main point.] Detail.]) <fig:carbon>
#wide-figure(natural(image("figs/protons.svg")), caption: [#claim[Main point.] Detail.], label: <fig:protons>)
```

- Use `column` figures with `#figure` and `full` figures with `#wide-figure`.
- Cite every figure and table in the main text using Typst cross-references (`@fig:…`, `@tab:…`), including the opening figure. Order figures and tables by their first mention, and check the final reading order. Remove uncited items or explain their relevance.
- Give the opening figure `lead-label: <fig:structure>` in `report.with(...)` and cite it with `@fig:structure`.
- Captions name the data, its source and any display treatment, such as windows, scaling or offsets.

Consult [the template reference](references/template.md) for the template's helpers, single-column layouts and Typst
syntax. Keep the shared template unchanged for ordinary reports.

## Build and check

Typst is included in SpecDeck's managed scientific runtime:

```sh
sh <plugin>/scripts/pdf build report.typ
```

Replace `<plugin>` with the installed SpecDeck plugin directory. On Windows PowerShell, use
`& "<plugin>/scripts/pdf.cmd"` with the same arguments.

The build writes `report.pdf` and `pages/page-N.png` beside the source.

- Inspect every figure at its printed size. Check atom labels, spectrum labels, clipped peaks, redundant titles, and unnecessary leaders. Then inspect every page for broken notation, overflowing text, and awkward gaps. Fix these before returning the PDF.
- Rebuild after corrections and check the result.
- A short final page is fine.

Return the PDF and the editable workspace: `report.typ`, `figures.json` and `figs/`.
