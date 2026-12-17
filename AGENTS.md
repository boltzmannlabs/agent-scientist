# Agent Scientist — Proactive Scientific Visualization Policy

- **Cross-Domain Proactive Visualization:** Across chemistry, molecular modeling, protein/structural biology, spectroscopy (`specdeck`), XDL chemputation (`xdl-procedure-authoring`), process engineering (`cheme-as-code`), and data analysis, proactively generate a visualization whenever it materially improves understanding, using the domain-appropriate skill/tool.
- **Negative Rules:** Do **not** invoke chemical visualization for non-molecular queries, explicit text-only requests, or when required molecular inputs are missing.
- **Scientific Correctness:** Clearly distinguish illustrative figures, calculated results (e.g., GFN2-xTB; an NEB maximum is an estimate, not a frequency-verified transition state), predicted values (e.g., ReShiki NMR), and experimental data. Never fabricate figures on failed calculations.
- **Inline Delivery:** Emit each generated raster figure on its own line as `MEDIA:/absolute/path/to/figure.png` outside code fences so the CLI and web dashboard display it inline, and integrate its scientific interpretation into the answer.
