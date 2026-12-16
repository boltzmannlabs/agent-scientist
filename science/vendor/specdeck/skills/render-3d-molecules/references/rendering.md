# Execution and exports

This skill guides local Blender scripting. It does not introduce a rendering MCP tool, install Blender, or bundle a production rendering engine. Use an available Blender executable and create or adapt a task-local Python rendering script. Preserve a working scene/style when revising an existing figure. Store generated scripts, scenes and images in the task output directory, not the plugin installation.

## Prepare coordinates

For a SpecDeck record, use `inspect_molecule` with a new absolute `export_path`, optionally guarded by `expected_revision`. Read the existing [molecule contract](../../specdeck/references/molecules.md) for graph, stereo and hydrogen correspondence. Use `scripts/molecule_io.py` from the plugin root to load that export without rebuilding its graph. A file-only render does not require a viewer report.

Run preparation through the plugin's absolute scientific launcher:

```text
sh "<plugin-root>/scripts/science" python <absolute-preparation-script>
```

On Windows PowerShell, use `& "<plugin-root>\scripts\science.cmd" python <absolute-preparation-script>`.

Resolve `<plugin-root>` from this installed skill's location. Angle-bracket paths in these examples are placeholders to replace, not literal commands. Follow [runtime guidance](../../specdeck/references/science-runtime.md) for setup and available dependencies; do not change the managed environment ad hoc. Blender runs its own Python: exchange plain scene data with the preparation process rather than assuming RDKit or the plugin's Python packages exist inside Blender.

Represent source coordinates in explicit units, normally angstroms. Keep molecule-scoped atom IDs, bonds, source method and component transforms. Use one shared frame/scale for intermolecular contacts. Preserve source coordinates separately from display transforms; reject missing references or nonfinite coordinates.

## Run Blender

Discover an existing Blender executable from PATH, known application locations or user configuration. If unavailable, explain the dependency instead of claiming an image was rendered. Record the executable/version used. Do not depend on a particular user's home directory or a mounted disk image.

Example background invocation, with resolved and correctly quoted paths:

```text
<blender-executable> --background --python-exit-code 1 --threads 4 --python <absolute-render-script>
```

Use the host's normal execution permissions. On the tested macOS setup, sandboxed Blender 4.5.9 crashed in Metal initialization before Python execution, while permitted runs outside that sandbox succeeded. When this failure is known, do not repeatedly launch in the same failing mode. Request host execution permission through the available tool where necessary; the skill grants no permissions. CPU Cycles selection does not by itself establish that Metal startup is avoided.

In the script, create a fresh scene or deliberately reuse the supplied one. Apply the [style](style.md), build atoms/bonds and requested features, set an orthographic camera, and render RGBA PNG with transparent film and no floor. Save the .blend and final camera settings. Use lower-cost previews before final quality; the prototype used Cycles with denoising and 64 samples, but evaluate visible noise rather than treating that as a universal threshold.

Set a meaningful process exit code for script errors and verify files exist. A saved .blend or exit code 0 alone does not prove that rendering or chemistry is correct.

## Choose a camera and place annotations

Generate substantially different views when a supplied view hides the requested feature. Rank feature visibility using projected endpoint separation, bond shortening, contact/covalent crossings and atom/surface occlusion. Inspect the actual images: numerical scores can prefer an unhelpful view. Preserve handedness and all interatomic distances during view changes. If retaining the original view, state that accurately.

Project anchors with Blender's `world_to_camera_view` after updating the final scene/camera. Convert normalized positions to image pixels, including the inverted image y axis. Fit visible atoms, radii, surfaces and structural labels into the frame. Scale/crop the raster and SVG anchors identically; add a modest safe margin. Avoid cropping comparison panels independently when this destroys their common physical scale.

Create SVG with an embedded transparent molecular PNG and editable structural text/leaders. With no annotations requested, omit text elements entirely. Use an available font and record its choice; do not assume a macOS-only font. Review annotation clearance and double-bond separation at intended paper size. Do not render a page-sized title/footer layout and later call it molecular artwork.

## Outputs and verification

Suggested outputs: `molecule.png` (transparent), `molecule-white.png` (same frame), `molecule.svg`, `molecule.blend`, `scene.json` and `provenance.json`. Preserve only requested structural text in image/SVG; a caption, method description, phase explanation or provenance belongs outside them. Describe SVG accurately as editable annotations over raster molecular artwork.

Record source hashes/method, atom correspondence, units, style values, Blender version, camera/display transforms, render settings and timings. For camera-only revision verify molecular distances and stereochemistry are unchanged. Recompute annotated contact values from displayed coordinates. Check transparency, clipping, output dimensions and visual correspondence between exports. Revise only the requested figure; do not run an unscoped batch annotation script over unrelated outputs.
