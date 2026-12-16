## Reader: bruker-pdata

Select the exact processed directory containing 1r or 2rr, procs and (for 2D) proc2s. Acquisition parameters at the conventional ../../acqus and ../../acqu2s locations are optional and used for labels. The reader records checksums for every consumed file. It supports int32 and float64, both byte orders, and regular submatrix layouts reconstructed by nmrglue. It applies the recorded NC_proc scale, preserves signs, and derives ppm from OFFSET, SW_p, SF and SI with the endpoint excluded. It returns the real component only. Other components remain in the originals.

Raw fid/ser, 3D, inconsistent sizes, ambiguous or unsupported partial/padded layouts, and missing calibration metadata receive explicit failures. They can be processed externally; native coverage does not restrict the common viewer contract. No phasing, baseline correction, normalization, referencing change or Fourier transform is performed. Pulse-program-based names are suggestions, not proof of experiment identity. Override labels as needed.

## SpectralWorks LC–MS

`spectralworks-swx` supports the checked directory-based header layout and compressed float64 centroid scans. It preserves all nonempty scans, per-channel TIC/BPC, retention times in minutes, and channel labels. Suggested views show each channel's chromatograms and a scan at its highest stored TIC; this is a display default, not a component assignment. Empty scans are recorded in diagnostics without invented points. Section 9 auxiliary vectors are retained with unknown units/identity. Other uninterpreted sections remain in the source and are reported.

`spectralworks-swrx` supports the checked MessagePack root/channel/peak array layout. Stored chromatograms and peak-associated spectrum fields 27/31 are preserved. They are vendor-processed results, potentially selected subsets; do not describe them as complete raw scans or infer processing algorithms. The reader does not automatically match these files to SWX scans. Unknown layouts receive explicit unsupported results. These are layout-scoped readers, not a claim of support for every vendor version.

Results include `dataset_count`, `view_count`, a compact `summary`, `warnings` and `diagnostics_path` per loaded input. The diagnostics file lists dataset IDs, channel/scan metadata, array hashes and validation results. SWX TIC/BPC comparisons are representation-specific consistency checks; differences are reported without altering either stored chromatograms or scans. Both readers limit files to 512 MiB. SWX additionally limits scans to 20,000 and total centroid pairs to 20 million.

Stored scans do not imply an interactive chromatogram-to-scan selector.
