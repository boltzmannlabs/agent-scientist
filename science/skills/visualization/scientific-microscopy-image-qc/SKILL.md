---
name: scientific-microscopy-image-qc
description: "Review scale, acquisition metadata, and presentation integrity for supplied research microscopy images."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/visualization
    tags: [science, visualization]
  upstream:
    url: https://github.com/mims-harvard/ToolUniverse
    revision: 9b8381515637f7e6724fd698442adf0571b604f9
---

# Scientific Microscopy Image Qc

## Workflow

1. Record image modality, magnification or calibration metadata, scale, and experimental groups. Keep original files intact.
2. Inspect saturation, cropping, background, channel correspondence, and presentation transformations. Preserve a link to the source image for every panel.
3. Identify missing calibration or uncertainty before any quantitative comparison. Keep assessments at the image-quality level.

## Deliverable

Return an image QC table with calibration and presentation checks, provenance, and limitations.

## Sources

- [ToolUniverse image-analysis](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-image-analysis/SKILL.md)
- [ToolUniverse electron-microscopy](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-electron-microscopy/SKILL.md)
