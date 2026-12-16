# Native spectrum preparation

Read this for raw/image inputs or preparation failures. Select the processing version explicitly.

For raw-only inputs, choose suitable processing and record its parameters and limitations; a labelled FID view is acceptable while processing continues. For image/PDF-only spectra, retain PNG, WebP or static SVG in an [image view](contract.md#image-views); render PDF pages first. Visually check and orient image/PDF display copies upright before analysis and annotation; preserve source files. Numerical plotting requires arrays or explicitly labelled approximate digitization. Do not invent format semantics or undertake unbounded reverse-engineering.

A returned batch is `ready` when all selected inputs load, `partial` when some load, and `failed` with `package_path: null` when none load. Report each omitted input’s reason; never describe partial as complete. Per-source failures include `code` and `message`. Unsupported formats should normally go straight to external preparation, without probing this tool.

Runtime setup and repair are described in [scientific runtime](science-runtime.md).

Repeated preparation creates distinct dataset IDs without overwriting report state or original files.

When processing or transforming data, verify coordinate–sample correspondence; transpose or reverse grids and coordinate vectors together. For NMR processing or suspected import errors, check axis assignment, FFT sign/centering, quadrature and referencing against source metadata or an independent feature. Record derivation and uncertainty; never alter data to force an expected diagonal or structure. Separate display settings from processing; preserve existing annotation coordinates when replacing data, or create a distinct derived dataset.

## Example: selected inputs to a visible report

1. After discovering inputs with host tools, call `prepare_spectra`:

```json
{"sources":[{"format":"bruker-pdata","path":"/data/sample/1/pdata/1","title":"¹H NMR"},{"format":"bruker-pdata","path":"/data/sample/6/pdata/1","title":"HSQC"}],"title":"Sample spectra"}
```

2. Read `structuredContent.result`. If status is `ready` or `partial`, call `open_report` with its actual `package_path`:

```json
{"package_path":"<package_path returned by prepare_spectra>"}
```

For `partial`, show the loaded spectra and report each omitted input's reason. For `failed`, there is no package to open; address the reported cause or prepare the data externally without inventing missing metadata.

3. Retain the returned `report_id` for updates. When useful, `inspect_report` sections `datasets` and `views` provide numerical bounds and resolved directions. Opening already validates the data; there is no separate mandatory validation call.

For unsupported formats or custom processing, write a document using the [array contract](contract.md) in a separate writable directory with the [scientific launcher](science-runtime.md), then enter the same sequence at `open_report`. Native decoding is an optional convenience. To extend an already open report, use `write_datasets` with the prepared path and current revision instead of opening another viewer.
