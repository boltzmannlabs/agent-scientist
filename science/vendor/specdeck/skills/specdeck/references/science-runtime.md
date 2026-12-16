# Scientific Python

Read this for runtime setup, diagnosis or specialist software beyond the supplied environment.

Use the absolute path to this plugin's scientific launcher, including from an installed cache:

```sh
sh "<plugin-root>/scripts/science" python prepare.py --input /path/to/data
sh "<plugin-root>/scripts/science" runtime setup
sh "<plugin-root>/scripts/science" runtime doctor
```

In Windows PowerShell, use `& "<plugin-root>\scripts\science.cmd"` with the same arguments. Both MCP and scientific commands use the packaged Node launcher. It reuses a saved compatible Node selection or discovers Codex’s bundled Node / Node 22+ on PATH; if none is available, it installs a pinned, checksum-verified private Node runtime automatically. No global Node installation or shell-profile edits are needed.

`python` automatically prepares the locked runtime before executing ordinary Python arguments. It preserves the working directory, stdin, stdout, stderr and exit status; `python -- ...` is also accepted. Quote paths containing spaces. Use this for preparation, analysis and plotting with the supplied libraries. No activation, global Python, old SpecDeck installation, pip or npm installation is needed.

The plugin ships exact Python/package versions and wheel hashes in `runtime/`. NumPy, SciPy, NMRGlue, NMR-ESPy (`import nmrespy`), RDKit, Matplotlib and MessagePack are supplied, including their locked dependencies. This provides tools, not a required scientific algorithm. Run custom scripts and choose processing, fitting and integration methods appropriate to the experiment. Report those choices with the data. Additional specialist software may use a separate explicit environment; do not change packages inside the managed environment or silently substitute its numerical stack.

## Provisioning and diagnosis

MCP tools only use an already prepared runtime. On `runtime_unavailable`, execute the returned `setup_command` using the host execution tool, then retry the tool; setup remains subject to the host’s normal permissions. This keeps cold dependency downloads outside MCP call deadlines.

Run the packaged setup skill after installation. Plugin download alone does not execute the installer. The first `python` invocation also provisions it when needed. System `tar` (`tar.exe` on Windows) is required. Setup downloads a checksum-verified pinned uv, managed CPython, and the locked packages into a user-owned directory. It does not change shell profiles, system Python or the original SpecDeck runtime. A full scientific check must pass before activation. A running Python process keeps its environment when another one is prepared.

Supported bootstrap targets are Apple Silicon macOS 12+, Linux x64/arm64 with glibc 2.28+, and Windows x64 with `tar.exe` (Windows 10/11). Other platforms can still use the Node viewer. Native validation status is recorded in the repository's runtime documentation; a configured target is not proof of a native test.

Default storage is `~/Library/Application Support/SpecDeck2/science` on macOS, `%LOCALAPPDATA%\SpecDeck2\science` on Windows and `${XDG_DATA_HOME:-~/.local/share}/SpecDeck2/science` on Linux. Set `SPECDECK_SCIENCE_HOME` to choose a different writable location. Keep it outside the plugin cache and do not move an already-built environment: Python environments contain absolute paths. Plugin updates reuse the runtime when its definition and bootstrap implementation are unchanged.

The launcher honours `MPLCONFIGDIR`. Without an override, Matplotlib uses a cache under the science directory, or a reusable private OS temporary directory when sandbox permissions block that location. This disposable cache contains plotting configuration/font metadata, not reports or spectra.

Use `runtime doctor` to check an existing environment without downloading. Use `runtime repair` to build and verify a replacement; failed repairs leave the previous activation intact. Missing network access, unsupported wheels or failed checks must be reported accurately. Do not claim successful processing or fall back silently to an unrelated Python. Setup needs network access to GitHub and PyPI; in a sandbox, request the host's permissions for those downloads and runtime-directory writes. A ready runtime works offline; `SPECDECK_SCIENCE_OFFLINE=1` explicitly forbids provisioning. An interrupted setup may leave an unactivated candidate, which is never used.

Runtime environments and downloaded packages are intentionally retained across plugin updates. Old inactive directories can be removed once no process uses them. This launcher never deletes an existing working environment during repair.
