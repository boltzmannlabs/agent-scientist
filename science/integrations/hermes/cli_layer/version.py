"""SCI package compatibility is independent of the pinned runtime version."""
import json
from pathlib import Path

def running_distribution_version():
    return json.loads((Path(__file__).resolve().parents[1]/'.sci-build.json').read_text())['distribution_version']
