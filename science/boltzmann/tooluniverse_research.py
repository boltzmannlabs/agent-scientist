"""The reviewed, individually selectable ToolUniverse research operations."""

import json
from pathlib import Path


_manifest = json.loads(Path(__file__).with_name("tooluniverse-research.json").read_text(encoding="utf-8"))
VERSION = _manifest["version"]
OPERATIONS = tuple(sorted({operation for row in _manifest["workflows"].values() for operation in row}))
SERVER_SCRIPT = Path(__file__).with_name("tooluniverse_research_server.py").resolve()


def launch_args():
    return ["-E", "-s", str(SERVER_SCRIPT)]


def is_reviewed_config(config):
    args = config.get("args")
    command = config.get("command")
    return (
        isinstance(command, str) and "science-tooluniverse" in Path(command).parts
        and isinstance(args, list) and len(args) == 3 and args[:2] == ["-E", "-s"]
        and isinstance(args[2], str) and Path(args[2]).parts[-2:] == ("boltzmann", SERVER_SCRIPT.name)
    )


def needs_managed_setup(config):
    command = config.get("command")
    if not isinstance(command, str) or config.get("args"):
        return False
    if command == "tooluniverse":
        return True
    path = Path(command)
    return (path.is_absolute() and path.name.lower() in {"tooluniverse", "tooluniverse.exe"}
            and "science-tooluniverse" in path.parts)
