"""A specialist's own private tools stay out of tool search.

A package's plugin is installed into its specialist's private home and enabled only there. Those
tools are the specialist's own: behind the search bridge the default model spent its first turns
finding them and wrote a large call as text. The engine keeps the toolsets of the enabled saved
specialists' private homes out of search, except those the owning profile has enabled itself, so
Main's own tool list is unchanged. The tests use a stand-in plugin and specialists."""

import hashlib
from pathlib import Path

PLUGIN = "probe_private_plugin"
TOOL = "probe_private_tool"
OWNER = ["file", "shared_plugin"]


def _save(name, private=(), *, enabled=True, toolsets=("file", PLUGIN)):
    """A saved specialist; with private tools it has a private home whose config enables *toolsets*."""
    from hermes_constants import get_hermes_home

    from plugins.boltzmann.specialists.store import Specialist, save

    extension = hashlib.sha256(name.encode()).hexdigest()[:32] if private else ""
    if private:
        home = Path(get_hermes_home()) / "subagent-data" / extension
        home.mkdir(parents=True, mode=0o700)
        (home / "config.yaml").write_text(
            "platform_toolsets:\n  cli:\n" + "".join("    - " + member + "\n" for member in toolsets))
    return save(Specialist(name=name, purpose="Propose routes from literature for a target molecule.",
                           tools=tuple(private), private_tools=tuple(private), extension_id=extension,
                           enabled=enabled))


def _private_config(name):
    from plugins.boltzmann.specialists.extensions import extension_home
    from plugins.boltzmann.specialists.store import load

    return extension_home(load(name)) / "config.yaml"


def test_the_source_names_only_what_enabled_saved_specialists_have_privately(science_home):
    from plugins.boltzmann.host import update_config
    from plugins.boltzmann.specialists import toolsets

    # The owning profile names its own toolsets, as every profile does.
    update_config(lambda config: config.update(platform_toolsets={"cli": list(OWNER)}))
    assert toolsets.toolsets() == ()
    _save("probe-proposer", [TOOL])
    assert toolsets.toolsets() == (PLUGIN,), "the plugin only the specialist has is kept out of search"
    _save("plain-advisor")
    assert toolsets.toolsets() == (PLUGIN,), "a specialist without a private home adds nothing"
    _save("disabled-proposer", [TOOL], enabled=False)
    assert toolsets.toolsets() == (PLUGIN,), "a disabled specialist adds nothing"
    # A toolset the owning profile has enabled itself is not named: Main's list stays as it is.
    _save("sharing-proposer", ["shared_tool"], toolsets=("file", "shared_plugin"))
    assert toolsets.toolsets() == (PLUGIN,)
    # A private home's config is read again when it changes.
    _private_config("probe-proposer").write_text(
        "platform_toolsets:\n  cli:\n    - file\n    - another_private_plugin\n")
    assert toolsets.toolsets() == ("another_private_plugin",)


def test_asked_inside_a_specialists_private_home_the_answer_is_about_that_home(science_home):
    from plugins.boltzmann.host import update_config
    from plugins.boltzmann.specialists import toolsets
    from plugins.boltzmann.specialists.extensions import capability_scope, extension_home
    from plugins.boltzmann.specialists.store import load

    update_config(lambda config: config.update(platform_toolsets={"cli": list(OWNER)}))
    _save("probe-proposer", [TOOL], toolsets=("file", PLUGIN, "shared_plugin"))
    private = extension_home(load("probe-proposer"))
    assert toolsets.toolsets() == (PLUGIN,)
    # The engine classifies a specialist's tools while its private home is the profile in scope,
    # where there are no saved specialists to ask about.
    with capability_scope(private):
        assert toolsets.toolsets() == (PLUGIN,), "only what the owning profile does not have itself"
    assert toolsets.toolsets() == (PLUGIN,)


def test_without_a_list_of_its_own_the_profile_leaves_every_tool_where_it_is(science_home):
    from plugins.boltzmann.specialists import toolsets

    _save("probe-proposer", [TOOL])
    assert toolsets.toolsets() == (), "nothing tells a private toolset from one the profile uses"


def test_the_engine_keeps_a_specialists_own_tools_out_of_tool_search(science_home):
    from hermes_cli.plugins import discover_plugins
    from tools.registry import registry

    discover_plugins(force=True)
    from model_tools import get_tool_definitions
    from plugins.boltzmann.host import update_config
    from plugins.boltzmann.specialists import toolsets
    from tools.tool_search import _DIRECT_TOOLSET_SOURCES, is_deferrable_tool_name

    update_config(lambda config: config.update(platform_toolsets={"cli": list(OWNER)}))
    registry.register(name=TOOL, toolset=PLUGIN,
                      schema={"name": TOOL, "description": "Start the probe tool.",
                              "parameters": {"type": "object", "properties": {}}},
                      handler=lambda args, **kw: "{}", override=True)
    # Loading the SCI plugin registers the source once; asking again changes nothing.
    assert _DIRECT_TOOLSET_SOURCES.count(toolsets.toolsets) == 1
    assert toolsets.register() is True
    assert _DIRECT_TOOLSET_SOURCES.count(toolsets.toolsets) == 1

    def direct(enabled):
        return [tool["function"]["name"] for tool in
                get_tool_definitions(enabled_toolsets=enabled, disabled_toolsets=[], quiet_mode=False)]

    # No specialist uses the plugin: its tool sits behind the search bridge as usual.
    assert is_deferrable_tool_name(TOOL) is True
    assert TOOL not in direct([PLUGIN])
    _save("probe-proposer", [TOOL])
    assert is_deferrable_tool_name(TOOL) is False
    assert direct([PLUGIN]) == [TOOL]
    assert TOOL not in direct(list(OWNER)), "an agent without the toolset sees nothing new"
    # The same while the specialist's private home is the profile in scope, where the engine
    # classifies the specialist's tools.
    from plugins.boltzmann.specialists.extensions import capability_scope, extension_home
    from plugins.boltzmann.specialists.store import load

    with capability_scope(extension_home(load("probe-proposer"))):
        assert is_deferrable_tool_name(TOOL) is False
    # An operator's explicit defer entry still wins.
    assert is_deferrable_tool_name(TOOL, frozenset({TOOL})) is True
