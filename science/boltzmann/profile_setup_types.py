"""Reviewed service preparation result; credentials are never represented in logs."""
from dataclasses import dataclass,field
@dataclass
class Service:
    name: str
    kind: str
    config: dict = field(default_factory=dict)
    secrets: dict = field(default_factory=dict, repr=False)
    tools: list[str] = field(default_factory=list)
    credential_choice: str = "none"
    plugin_path: str = ""
    verified: bool = False
    oauth_home: str = ""
    toolsets: list[str] = field(default_factory=list)

