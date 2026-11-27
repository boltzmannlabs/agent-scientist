# Local formulation workflows

The distribution bundles AgriFormulations 1.3.0 and its provenance/checksum under
`science/vendor/agriformulations/`. PM installs a reviewed `1.3.0+sci1` derivative with the scientific dependency
set. The derivative replaces request-owner process checks with non-signalling
portable checks; it preserves the original wheel, numerical code and datasets.
The tracked patch, regenerated wheel records and input/output hashes identify it. Updating that set builds and selects a new environment; existing generations
remain available to running processes. No Boltzmann key or scientific service is
required for this local package. An LLM conversation still needs its chosen model's login.

The four instruction skills are `agri-formulation-workflow`, `agri-models-and-design`,
`agri-evidence-and-data` and `formulation-results`. Fresh ordinary profiles receive
them through the bundled science resources; reviewed skill selections and explicit
opt-outs remain authoritative. Start a new conversation after changing instructions.

For a local package availability check, create a JSON request file:

```json
{"operation":"catalogue","action":"models","payload":{}}
```

Run it through the distribution launcher:

```bash
./bin/sci-prototype --run-module agri_tool --request-file /absolute/path/request.json
```

On Windows use `bin\sci-prototype.cmd` with a Windows request path. The launcher
supplies the active profile's `agriformulations/workspace`; it does not use the
wheel's legacy home fallback. `--workspace PATH` explicitly chooses a different
store. Do not use a bare unrelated Python interpreter to run this package.

The current catalog has 22 entries, including an analytical wettability entry
that remains scientifically unverified. Controlled tests check numerical limits,
record identity, recipe linkage, recovery, scenario editing and report artifacts.
They do not establish experimental product performance or suitability for a
particular agricultural application. Preserve supplied assumptions and limitations.

The skills retain reviewed Design / AI + Physics choices, input review, explicit
Run decisions, cost/performance comparisons, and report delivery with a complete
Markdown companion where supported. A proposed plan is not an executed simulation.
Projects and artifacts are private profile state and are never part of the repository.
