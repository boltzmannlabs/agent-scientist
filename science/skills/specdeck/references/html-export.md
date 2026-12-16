# HTML export

Create HTML exports only when the user explicitly requests an HTML export
of a SpecDeck report or collection. Requests to open, view, analyse, or
create an interactive SpecDeck report do not authorise an HTML export.

## Saved reports

Use `export_html`. Obtain report IDs from SpecDeck; do not guess them.

- For one self-contained HTML file, use `mode: "report"` with one report
  and a new absolute `.html` output path.
- For a collection, use `mode: "collection"` with the selected reports,
  a new absolute output directory, and an optional collection title.
  The exporter creates `SpecDeck-library.html` and linked report files.
- Supply `expected_revision` when exporting a revision you have inspected.
  If it conflicts, inspect the current report before retrying.
- Supply `view_id` only when a particular opening view is wanted.

Use compact quality unless the user requests lossless numerical values.
Both modes use compression. Compact reduces intensity precision and
suppresses 2D values below 0.1% of each grid’s maximum magnitude; it does
not change the original report.

Use the exporter directly. Do not recreate the report in custom HTML.

## Existing portable packages

Packages outside the library can be exported without importing them.
Use the installed plugin’s launcher:

macOS/Linux:
```sh
sh "<plugin-root>/scripts/export-html" --package "/absolute/report.json" --output "/absolute/report.html"
```

Windows:
```powershell
& "<plugin-root>\scripts\export-html.cmd" --package "C:\absolute\report.json" --output "C:\absolute\report.html"
```

Add `--quality lossless` when requested. Keep the complete input package,
including its assets and numerical arrays, available during export.

## Deliver the result

Name the collection folder and ZIP after its title, replacing spaces and
filename-unsafe characters with hyphens (for example,
`Chemistry-investigations.zip`). Keep the numbered report filenames.

Deliver a single report as a downloadable `.html` file. For a collection,
package the complete exported folder as a ZIP and provide a download link;
tell recipients to extract it and open `SpecDeck-library.html`. Include the delivered
file’s size and any export warnings. Do not promise a fixed maximum file size.

Open a browser preview only when requested. A preview does not replace
the downloadable file.

Recipients should download the files and open them in a browser.
Email previews may not run interactive HTML.

Exports support interactive viewing, not AI assistance or saved editing.
They contain report content and retained metadata; compression does not
anonymise them. Creating an export does not authorise uploading or sending it.

Use `export_report` for portable data packages and the PDF-report skill
for explicitly requested PDF reports.
