---
name: xdl-procedure-authoring
description: "Author, validate, and visually render .xdl chemistry procedures with inline hardware graphs and step-by-step text flowcharts."
version: 1.1.0
author: Agent Scientist
license: MIT
metadata:
  hermes:
    tags: [xdl, chemistry, chemputation, procedures, validation]
---

## When to Use
Use whenever the user asks to generate, convert, or validate an XDL (`.xdl`) chemistry procedure for a reaction or automated synthesis.

## Procedure
1. Draft a structurally valid `.xdl` file with `<XDL><Synthesis>` containing `<Metadata>`, `<Hardware>`, `<Reagents>`, and `<Procedure>` (`<Prep>`, `<Reaction>`, `<Workup>`, optional `<Purification>`). Use your chemistry and process-engineering knowledge to assign accurate `<Hardware>` component IDs (`reactor`, `separator_funnel`, `filter`, `rotavap`, `product_flask`, `waste_flask`) and accurate `<Reagents>` `role` attributes (`substrate`, `reagent`, `activating-agent`, `catalyst`, `acid`, `base`, `solvent`, `quenching-agent`, `wash`, `extract`) so `render_xdl_png.py` routes reactants to the reaction pump/valve and quench/workup reagents to the workup pump/valve accurately.
2. Validate the `.xdl` file structurally (XML parse, required sections, vessel/reagent references, per-step required attributes).
3. **ALWAYS render the hardware & fluidic graph PNG** using `scripts/render_xdl_png.py <file.xdl>` (even if the `.xdl` or `.png` already exists):
   ```bash
   python3 scripts/render_xdl_png.py <file.xdl>
   ```
   The script prints a `MEDIA:/absolute/path/to/file.png` line.

## Mandatory Inline Display Format (CLI & Dashboard)
You **MUST** deliver every XDL response in this exact order so the image renders inline in both the CLI (`chafa`/sixels) and the web dashboard:
1. Place the standalone `MEDIA:` line printed by `render_xdl_png.py` on its own line **before** the steps (never wrap it in backticks or a bullet list):
   ```
   MEDIA:/absolute/path/to/file.png
   ```
2. Immediately below the `MEDIA:` line, print a **vertical, step-by-step text flowchart** inside a fenced `text` code block (NEVER on a single line). Put each step in a uniform-width box and place every downward arrow (`↓`) at the **exact horizontal center** pointing straight down from the middle of one box to the middle of the next:
   ```text
   ┌──────────────────────────────────────────────────────────┐
   │  [1] Add salicylic_acid (10 g) -> reactor                │
   └──────────────────────────────────────────────────────────┘
                                ↓
   ┌──────────────────────────────────────────────────────────┐
   │  [2] Add acetic_anhydride (15 mL) -> reactor             │
   └──────────────────────────────────────────────────────────┘
                                ↓
   ┌──────────────────────────────────────────────────────────┐
   │  [3] Heat & stir reactor at 85 C for 30 min (500 RPM)    │
   └──────────────────────────────────────────────────────────┘
   ```
