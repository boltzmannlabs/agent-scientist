---
name: molecular-figure-rendering
description: "Render a local PDB or mmCIF structure as a PNG using PyMOL."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/visualization
    tags: [science, visualization, pymol]
  upstream:
    url: https://github.com/google-deepmind/science-skills
    revision: 370f8f33e5bb27dffe8289ea9bdec436686613ce
---

# Molecular Figure Rendering

Use an existing local `.pdb`, `.cif`, or `.mmcif` file and the bundled `scripts/render_structure.py` helper. The renderer uses an interpreter with open-source PyMOL and writes a local PNG.

## Setup

Use an existing PyMOL environment if it imports `pymol2`. If needed, prepare an isolated environment through SCI's package manager when the user approves the installation. The command returns the interpreter path.

```text
sci --run-module pm.cli environment science-pymol --requirement "pymol-open-source==3.2.0a0.post5859"
```

Run that command with the `sci` launcher (or `sci-prototype` in a source checkout). If the package manager reports that this pin is unavailable for the host, use an existing compatible PyMOL interpreter or report the missing dependency.

## Render

Invoke the helper using the approved interpreter and the resolved path to the skill directory.

```text
<pymol-python> <skill-dir>/scripts/render_structure.py <structure.cif> <figure.png>
```

Verify the PNG opens before reporting it. Give the output path and indicate which local coordinate file was rendered. The image displays the supplied coordinates.

## Sources

- [DeepMind PyMOL workflow](https://github.com/google-deepmind/science-skills/blob/370f8f33e5bb27dffe8289ea9bdec436686613ce/skills/pymol/SKILL.md)
- [Open-source PyMOL package](https://pypi.org/project/pymol-open-source/3.2.0a0.post5859/)
