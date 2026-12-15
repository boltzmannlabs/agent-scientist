"""Record where a catalog package's current content comes from in distribution/package-sources.lock.json.

The lock keeps, per package, the manifest and file hashes of the source it was taken from and the
files the host changed on the way (``host_adaptations``). The catalog tests compare the package's
recorded identity with the release snapshot, so a package that its contributor updated fails them
until its entry is recorded again at the commit that carries the new version:

    python distribution/scripts/record_package_source.py --check                    # what is out of step
    python distribution/scripts/record_package_source.py <package> --commit <sha>    # record it
    python distribution/scripts/record_package_source.py --support-plugin            # after the host adapter changes

``--check`` changes nothing. It exits 1 when the catalog test would fail, and only notes a package
that is ahead of the release snapshot: that is normal between a merge and the release that
regenerates the snapshot (``validate_subagent_catalog.py --write-snapshot``), after which its entry
is recorded.

The source commit must exist in this repository's git (fetch it first); the default source is this
repository at ``science/<path>``, which is also where a contributor's pull request lands.
"""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]  # the repository, whose science/ holds the catalog
REPOSITORY = ROOT
LOCK = ROOT / "distribution/package-sources.lock.json"
SNAPSHOT = ROOT / "science/integrations/hermes/cli_layer/data/subagent_catalog.json"
IDENTITY = ("id", "version", "authors", "license", "output")


def _git(*args):
    return subprocess.run(["git", *args], cwd=REPOSITORY, check=True, capture_output=True).stdout


def _files_at(commit, path):
    """Relative file path -> bytes of the package as it is at *commit*."""
    prefix = "science/" + path.strip("/") + "/"
    names = _git("ls-tree", "-r", "--name-only", "-z", commit, prefix).decode().split("\0")
    return {name[len(prefix):]: _git("show", commit + ":" + name)
            for name in names if name}


def _files_now(package):
    """Relative file path -> bytes of the package as it is tracked in the working tree."""
    folder = "science/subagent-catalog/" + package + "/"
    try:
        names = _git("ls-files", "-z", "--", folder).decode().split("\0")
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"This is not the repository's git checkout, so its tracked files cannot be listed: {exc}") from exc
    read = lambda name: (REPOSITORY / name).read_bytes()
    return {name[len(folder):]: read(name) for name in names if name}


def _manifest(text):
    """A manifest as a dict. Package manifests are JSON, or YAML that needs the engine's reader:
    the assembled prototype has it; elsewhere install PyYAML."""
    try:
        return json.loads(text)
    except ValueError:
        pass
    for home in (REPOSITORY / "builds/candidate", REPOSITORY / "builds/baseline"):
        if (home / "hermes_yaml").exists():
            sys.path.insert(0, str(home))
            break
    try:
        import hermes_yaml as reader
    except ImportError:
        try:
            import yaml as reader
        except ImportError as exc:
            raise SystemExit("This manifest is YAML and no YAML reader is available: run inside an assembled "
                             "prototype tree, or install PyYAML.") from exc
    return reader.safe_load(text)


def _identity(manifest):
    """The five fields a package keeps whichever host adapts it."""
    return {field: (manifest or {}).get(field) for field in IDENTITY}


def _released():
    """Package id -> the manifest the release snapshot carries."""
    try:
        rows = json.loads(SNAPSHOT.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return {key: row.get("manifest") for key, row in rows.items() if isinstance(row, dict)}


def _diff(one, other):
    return [(field, one.get(field), other.get(field)) for field in IDENTITY if one.get(field) != other.get(field)]


def _problems(lock, package, released):
    """(problems, notes) for the entry of *package*: problems fail ``--check``, notes do not."""
    entry = lock["packages"].get(package)
    if entry is None:
        return ["no entry in the lock"], []
    try:
        current = _files_now(package)
    except (OSError, subprocess.CalledProcessError) as exc:
        return ["package files cannot be read: " + str(exc)], []
    if "manifest.yaml" not in current:
        return ["the package has no manifest.yaml"], []
    recorded = _identity(_manifest(entry["upstream_manifest"]))
    on_disk = _identity(_manifest(current["manifest.yaml"].decode("utf-8-sig")))
    problems, notes = [], []
    if package not in released:
        problems.append("the package is not in the release snapshot")
    else:
        for field, a, b in _diff(recorded, released[package] or {}):
            problems.append(f"the catalog test fails, {field} differs from the release snapshot: "
                            f"lock={a!r} snapshot={b!r}")
        ahead = _diff(released[package] or {}, on_disk)
        if ahead:
            notes.append("the package on disk is ahead of the release snapshot ("
                         + "; ".join(f"{field}: snapshot={a!r} package={b!r}" for field, a, b in ahead)
                         + "); regenerate the snapshot when it is released, then record this entry")
    missing = sorted(name for name in entry["upstream_files"]
                     if not (REPOSITORY / "science/subagent-catalog" / package / name).is_file())
    if missing:
        problems.append("files of the recorded source are missing from the package: " + ", ".join(missing))
    return problems, notes


def record(package, commit, *, pull_request=None, status=None):
    lock = json.loads(LOCK.read_text(encoding="utf-8-sig"))
    entry = lock["packages"].get(package)
    if entry is None:
        raise SystemExit(f"{package}: not in {LOCK.name}; add its entry by hand the first time.")
    _git("cat-file", "-e", commit + "^{commit}")
    commit = _git("rev-parse", commit).decode().strip()
    source, current = _files_at(commit, entry["path"]), _files_now(package)
    if "manifest.yaml" not in source or not current:
        raise SystemExit(f"{package}: no package found at both the source commit and science/subagent-catalog.")
    sha = lambda data: hashlib.sha256(data).hexdigest()
    changed = {name: {"upstream_sha256": sha(source[name]) if name in source else None, "adapted_sha256": sha(data)}
               for name, data in sorted(current.items()) if name not in source or source[name] != data}
    updated = {"repository": entry["repository"], "commit": commit}
    for key in ("pull_request", "source_status"):
        if key in entry:
            updated[key] = entry[key]
    if pull_request is not None:
        updated["pull_request"] = pull_request
    if status is not None:
        updated["source_status"] = status
    updated.update(path=entry["path"],
                   upstream_files={name: sha(data) for name, data in sorted(source.items())},
                   upstream_manifest=source["manifest.yaml"].decode("utf-8-sig"),
                   host_adaptations=changed)
    for key in entry.keys() - updated.keys():
        updated[key] = entry[key]
    lock["packages"][package] = updated
    LOCK.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
    print(f"{package}: recorded source {commit[:12]} ({len(source)} files); "
          f"host changes: {', '.join(changed) or 'none'}")


def support_plugin_problems(lock):
    """Why the ``support_plugin`` block is out of step: its adapter hash must match the adapter file."""
    entry = lock.get("support_plugin") or {}
    adapter = entry.get("adapter")
    if not adapter:
        return []
    path = REPOSITORY / adapter
    if not path.is_file():
        return [f"adapter {adapter} is missing"]
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    return [] if actual == entry.get("adapter_sha256") else [
        f"adapter_sha256 is {str(entry.get('adapter_sha256'))[:16]}, but {adapter} hashes to {actual[:16]}"]


def check():
    lock = json.loads(LOCK.read_text(encoding="utf-8-sig"))
    released = _released()
    out_of_step = noted = 0
    for package in sorted(lock["packages"]):
        problems, notes = _problems(lock, package, released)
        for note in notes:
            noted += 1
            print(f"{package} (recorded {lock['packages'][package].get('commit', '')[:12]}): note: {note}")
        if problems:
            out_of_step += 1
            print(f"{package} (recorded {lock['packages'][package].get('commit', '')[:12]}): " + "; ".join(problems))
            print(f"  fix: python distribution/scripts/record_package_source.py {package} --commit <source commit>")
    problems = support_plugin_problems(lock)
    if problems:
        out_of_step += 1
        print("support_plugin: " + "; ".join(problems))
        print("  fix: python distribution/scripts/record_package_source.py --support-plugin")
    total = len(lock["packages"]) + bool(lock.get("support_plugin"))
    print(f"{total - out_of_step} of {total} lock entries agree with the release snapshot"
          + (f"; {noted} package(s) ahead of the snapshot" if noted else ""))
    return 1 if out_of_step else 0


def record_support_plugin():
    """Write the adapter file's current hash into the ``support_plugin`` block."""
    lock = json.loads(LOCK.read_text(encoding="utf-8-sig"))
    entry = lock.get("support_plugin")
    if not entry or not entry.get("adapter"):
        raise SystemExit("The lock has no support_plugin block with an adapter.")
    adapter = REPOSITORY / entry["adapter"]
    entry["adapter_sha256"] = hashlib.sha256(adapter.read_bytes()).hexdigest()
    LOCK.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
    print(f"support_plugin: adapter {entry['adapter']} recorded as {entry['adapter_sha256'][:16]}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("package", nargs="?", help="catalog package id")
    parser.add_argument("--commit", help="commit that carries the package's current content")
    parser.add_argument("--pull-request", type=int, help="pull request the content comes from")
    parser.add_argument("--status", help="note on the source, kept in the entry")
    parser.add_argument("--support-plugin", action="store_true",
                        help="record the hash of the support plugin's adapter file")
    parser.add_argument("--check", action="store_true", help="report entries out of step; change nothing")
    args = parser.parse_args()
    if args.check:
        sys.exit(check())
    if args.support_plugin:
        record_support_plugin()
    elif args.package and args.commit:
        record(args.package, args.commit, pull_request=args.pull_request, status=args.status)
    else:
        parser.error("give a package and --commit, or --support-plugin, or --check")
