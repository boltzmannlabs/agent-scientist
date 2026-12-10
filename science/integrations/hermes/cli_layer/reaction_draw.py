"""Run the pinned chemical renderer in a locked, isolated PM environment."""
from __future__ import annotations

import argparse
import math
import os
from pathlib import Path
import subprocess
import sys

ENVIRONMENT = "reaction-draw"


def bundle_root() -> Path:
    return Path(__file__).resolve().parent / "vendor" / "reaction_draw"


def _find_managed_chromium(browsers_root: str | None) -> str | None:
    if not browsers_root:
        return None
    root = Path(browsers_root)
    if not root.is_dir():
        return None
    patterns = (
        "chromium-*/chrome-linux*/chrome",
        "chromium-*/chrome-mac*/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
        "chromium-*/chrome-mac*/Chromium.app/Contents/MacOS/Chromium",
        "chromium-*/chrome-win*/chrome.exe",
    )
    for pattern in patterns:
        matches = sorted(root.glob(pattern), reverse=True)
        for match in matches:
            if match.is_file():
                return str(match)
    return None


def _runtime(*, check_only: bool, explicit: bool):
    import pm

    if check_only:
        python = pm.environment_python(ENVIRONMENT)
        if python is None:
            raise RuntimeError("Drawing dependencies are not prepared. Run: sci reaction-draw --setup")
        if not pm.is_installed("chromium"):
            raise RuntimeError("Managed Chromium is not prepared. Run: sci reaction-draw --setup")
        browser_env = pm.env_for("chromium")
    else:
        python = pm.ensure_project_environment(
            ENVIRONMENT, bundle_root() / "runtime", explicit=explicit
        )
        browser_env = pm.ensure("chromium", explicit=explicit).env
    environment = dict(browser_env)
    # The application's import paths and venv must not leak into its isolated renderer.
    # Also drop XDG_DATA_HOME so Fontconfig can discover user-installed Liberation/Arial fonts.
    for key in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "XDG_DATA_HOME"):
        environment.pop(key, None)
    # On POSIX, Chromium's SingletonSocket inside --user-data-dir fails with SIGTRAP if
    # TMPDIR is a deep profile path that pushes the socket path past Linux's 108-byte limit.
    if os.name == "posix":
        for key in ("TMPDIR", "TEMP", "TMP"):
            val = environment.get(key)
            if val and len(val) > 40:
                environment.pop(key, None)
    environment["VIRTUAL_ENV"] = str(python.parent.parent)
    environment["PATH"] = str(python.parent) + os.pathsep + environment.get("PATH", "")
    environment["PYTHONIOENCODING"] = "utf-8"
    if not environment.get("AGENT_BROWSER_EXECUTABLE_PATH"):
        managed = _find_managed_chromium(environment.get("PLAYWRIGHT_BROWSERS_PATH"))
        if managed:
            environment["AGENT_BROWSER_EXECUTABLE_PATH"] = managed
    return python, environment


def run_command(args) -> int:
    check_only = bool(args.check_env)
    setup = bool(args.setup)
    if (check_only or setup) and (args.input is not None or args.out is not None):
        print("Environment checks do not take input/output paths.", file=sys.stderr)
        return 2
    if not (check_only or setup):
        if args.input is None or args.out is None:
            print("Supply INPUT.json and --out DIR, or use --check-env / --setup.", file=sys.stderr)
            return 2
        if not args.input.is_file():
            print(f"Input file does not exist: {args.input}", file=sys.stderr)
            return 2
        if args.out.exists() and not args.out.is_dir():
            print("The output path must be a directory.", file=sys.stderr)
            return 2
    for name in ("dpi", "png_width"):
        value = getattr(args, name)
        if value is not None and (value <= 0 or (isinstance(value, float) and not math.isfinite(value))):
            print("Image resolution must be a finite positive value.", file=sys.stderr)
            return 2
    from pm import InstallError

    try:
        python, environment = _runtime(check_only=check_only, explicit=setup)
        command = [str(python), str(bundle_root() / "upstream" / "scripts" / "draw_figure.py")]
        if check_only or setup:
            command.append("--check-env")
        else:
            command.extend([str(args.input.resolve()), "--out", str(args.out.resolve())])
            for flag, value in (("--dpi", args.dpi), ("--png-width", args.png_width)):
                if value is not None:
                    command.extend([flag, str(value)])
            if args.quiet:
                command.append("--quiet")
        return subprocess.call(command, env=environment)
    except (InstallError, RuntimeError, OSError) as exc:
        print(f"Reaction drawing unavailable: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Reaction drawing cancelled; inspect the saved check status before using any output.", file=sys.stderr)
        return 130


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sci reaction-draw",
        description="Render chemical structures, reaction schemes and curved-arrow mechanisms.",
    )
    parser.add_argument("input", nargs="?", type=Path, help="Input JSON specification file.")
    parser.add_argument("--out", type=Path, default=None, help="Output directory for rendered artifacts.")
    parser.add_argument("--dpi", type=float, default=None, help="PNG render DPI.")
    parser.add_argument("--png-width", type=int, default=None, help="PNG render width in pixels.")
    parser.add_argument("--quiet", action="store_true", help="Suppress renderer progress output.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check-env", action="store_true", help="Verify drawing dependencies without installing.")
    mode.add_argument("--setup", action="store_true", help="Install or repair managed drawing dependencies.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return run_command(args)


if __name__ == "__main__":
    raise SystemExit(main())
