# Scientific workflows

Workflow instructions and input/output contracts currently live in `../boltzmann/skills/boltzmann-tools/references/modules/` and the versioned registry/contracts beside them. General scientific instruction packages live in `../skills/`. Saved specialist recipes use `../specialists/`.

Do not create a second scientific scheduler, duplicate backend experiment database or replacement agent loop here. Add reusable workflow resources at these owned boundaries and invoke the existing Boltzmann experiment APIs through the authorized plugin. Catalog visibility never grants execution permission.
