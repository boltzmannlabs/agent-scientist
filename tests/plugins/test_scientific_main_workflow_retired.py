"""Main gets no workflow over a specialist from a package plugin, and earlier activations are retired.

Earlier Agent Scientist versions answered a package dependency's `owner_workflow` by enabling its
plugin in the owning profile for Main, binding it to the specialist and adding its toolset to Main's.
The specialist is the entry point now: the prompt and the per-message note offer every saved
specialist for dispatch whatever the configuration still holds, and a binding left by an earlier
installation is unbound, disabled and removed. The tests use a stand-in plugin and specialist."""

import sys

import pytest

PLUGIN = "probe_workflow_plugin"
OTHER = "second_workflow_plugin"
REVISION = "a" * 40
SOURCE = "https://example.test/probe-workflow"


def _install_workflow(config, plugin=PLUGIN, specialist="probe-worker", *, keep=False):
    """Record a workflow plugin the way the earlier activation left it: enabled for Main, bound to
    the specialist, its toolset in Main's list."""
    plugins = config.setdefault("plugins", {})
    plugins["enabled"] = sorted(set(plugins.get("enabled", [])) | {"boltzmann", plugin})
    plugins["disabled"] = [name for name in plugins.get("disabled", []) if name != plugin]
    settings = {"enabled": True, "backend_python": sys.executable, "workflow_specialist_name": specialist}
    if keep:
        settings["keep"] = "unchanged"
    plugins.setdefault("entries", {})[plugin] = {"settings": settings}
    cli = config.setdefault("platform_toolsets", {}).setdefault("cli", ["file", "science_specialists"])
    if plugin not in cli:
        cli.append(plugin)


def _install_copy(home, plugin, *, pinned=True):
    """A plugin directory in the profile, with or without the package installer's pinned record."""
    from utils import atomic_json_write

    target = home / "plugins" / plugin
    target.mkdir(parents=True)
    (target / "__init__.py").write_text("")
    (target / "plugin.yaml").write_text("name: " + plugin + "\n")
    if pinned:
        atomic_json_write(
            home / "plugins/.install-metadata.json",
            {plugin: {"pinned": True, "revision": REVISION, "source": SOURCE}},
            mode=0o600,
        )
    return target


def _metadata(home):
    import json

    path = home / "plugins/.install-metadata.json"
    return json.loads(path.read_text()) if path.exists() else {}


def _save(name, purpose):
    from plugins.boltzmann.specialists.store import Specialist, save

    return save(Specialist(name=name, purpose=purpose, output="A short report."))


def _note(session, turn="t1", first=True):
    from plugins.boltzmann.specialists import runtime

    note = runtime.capture_request(session_id=session, turn_id=turn, user_message="Find routes for vanillin",
                                   is_first_turn=first)
    return note["context"] if note else None


def test_the_prompt_and_note_offer_every_saved_specialist_whatever_a_stale_binding_says(science_home):
    from plugins.boltzmann.host import update_config
    from plugins.boltzmann.specialists import runtime

    _save("probe-worker", "Propose routes from literature for a target molecule.")
    _save("plain-advisor", "Answer scheduling questions.")
    # A profile that has not loaded since the update still holds the earlier binding.
    update_config(lambda config: _install_workflow(config))
    session = "stale-binding-session"
    rule = runtime.prompt({"session_id": session})
    assert rule.startswith("Saved SCI specialists: plain-advisor: Answer scheduling questions.; probe-worker: Propose "
                           "routes from literature for a target molecule.. Use sci_specialist_run for a named specialist. "
                           "Match relevant assignments when appropriate: automatic delegation is the default,")
    assert "outranks dispatch" not in rule and "is a worker" not in rule, "no specialist is held back for a workflow"
    assert _note(session) == ("[Automatic delegation. Saved specialists: plain-advisor: Answer scheduling questions.; "
                              "probe-worker: Propose routes from literature for a target molecule.. A request in a "
                              "specialist's subject, in any form, goes to that specialist through sci_specialist_run; "
                              "check this before using your own tools.]")
    later = _note(session, turn="t2", first=False)
    assert later == ("[Automatic delegation. Saved specialists: plain-advisor; probe-worker. A request in a specialist's "
                     "subject, in any form, goes to that specialist through sci_specialist_run; check this before using "
                     "your own tools.]")


def test_retire_unbinds_disables_and_removes_the_workflow_an_earlier_version_activated(science_home):
    from hermes_cli.config import read_user_config_raw
    from science_layer.subagent_package_legacy_workflow import retire

    _install_copy(science_home, PLUGIN)
    # A plugin the user configured on their own has no pinned record from the package installer.
    _install_copy(science_home, OTHER, pinned=False)
    _install_copy(science_home, "plain-plugin", pinned=False)

    def earlier(config):
        _install_workflow(config, PLUGIN, "probe-worker")
        _install_workflow(config, OTHER, "second-worker", keep=True)
        config["plugins"]["enabled"].append("plain-plugin")
        config["plugins"]["entries"]["plain-plugin"] = {"settings": {"keep": "unchanged"}}
        config["unrelated"] = {"keep": "UNCHANGED"}

    from plugins.boltzmann.host import update_config

    update_config(earlier)
    shown = []
    retired = retire(type("UI", (), {"show": staticmethod(shown.append)})())
    assert retired == [(PLUGIN, "probe-worker"), (OTHER, "second-worker")]
    config = read_user_config_raw(science_home / "config.yaml")
    plugins = config["plugins"]
    assert plugins["enabled"] == ["boltzmann", "plain-plugin"]
    assert {PLUGIN, OTHER} <= set(plugins["disabled"])
    # The entry the activation wrote is gone; a setting anyone else left in an entry stays.
    assert PLUGIN not in plugins["entries"]
    assert plugins["entries"][OTHER] == {"settings": {"keep": "unchanged"}}
    assert plugins["entries"]["plain-plugin"] == {"settings": {"keep": "unchanged"}}
    assert config["platform_toolsets"]["cli"] == ["file", "science_specialists"]
    assert config["unrelated"] == {"keep": "UNCHANGED"}
    # The pinned copy is removed; files that are not the installer's stay where they are.
    assert not (science_home / "plugins" / PLUGIN).exists()
    assert (science_home / "plugins" / OTHER / "plugin.yaml").is_file()
    assert (science_home / "plugins" / "plain-plugin" / "plugin.yaml").is_file()
    assert set(_metadata(science_home)) == set()
    assert len(shown) == 2 and "retired" in shown[0] and "probe-worker" in shown[0]
    # Nothing left to retire: a second call changes nothing.
    assert retire() == []


def test_while_the_profile_loads_its_plugins_the_copy_goes_on_a_later_load(science_home):
    from hermes_cli.config import read_user_config_raw
    from plugins.boltzmann.host import update_config
    from science_layer import subagent_package_legacy_workflow as legacy

    target = _install_copy(science_home, PLUGIN)
    (target / "__init__.py").write_text("TOOLS = ['start_the_workflow']\n")
    update_config(lambda config: _install_workflow(config))
    # First load: the plugin manager still has the plugin on its list, so the directory stays and
    # only its entry module is emptied, which loads as a plugin without tools.
    assert legacy.retire_on_load() == [(PLUGIN, "probe-worker")]
    config = read_user_config_raw(science_home / "config.yaml")
    assert PLUGIN not in config["plugins"]["enabled"] and PLUGIN in config["plugins"]["disabled"]
    # The other settings stay until the copy is gone: the plugin manager checks them while loading it.
    assert config["plugins"]["entries"][PLUGIN] == {"settings": {
        "enabled": True, "backend_python": sys.executable, legacy.RETIRED_SETTING: "probe-worker"}}
    assert config["platform_toolsets"]["cli"] == ["file", "science_specialists"]
    assert target.is_dir() and (target / "__init__.py").read_bytes() == b""
    # A later load, or the installer, finds the kept copy, removes it and can still say whose it was.
    assert legacy.retire_on_load() == [(PLUGIN, "probe-worker")]
    assert not target.exists() and set(_metadata(science_home)) == set()
    config = read_user_config_raw(science_home / "config.yaml")
    assert PLUGIN not in config["plugins"].get("entries", {})
    assert legacy.retire_on_load() == []


def test_retire_leaves_a_profile_without_a_binding_alone(science_home):
    from hermes_cli.config import read_user_config_raw
    from plugins.boltzmann.host import update_config
    from science_layer.subagent_package_legacy_workflow import bound, retire

    # Settings the activation also wrote, but for a plugin nobody bound to a specialist.
    update_config(lambda config: config["plugins"].setdefault("entries", {}).update(
        {"plain-plugin": {"settings": {"enabled": True, "backend_python": sys.executable}}}))
    before = read_user_config_raw(science_home / "config.yaml")
    assert bound(before) == [] and retire() == []
    assert read_user_config_raw(science_home / "config.yaml") == before


def test_a_failure_while_a_profile_loads_is_logged_and_never_raised(science_home, monkeypatch, caplog):
    import logging

    from science_layer import subagent_package_legacy_workflow as legacy

    def broken(*args, **kwargs):
        raise RuntimeError("profile state is unavailable")

    monkeypatch.setattr(legacy, "retire", broken)
    with caplog.at_level(logging.WARNING):
        assert legacy.retire_on_load() == []
    assert "were not retired" in caplog.text and "profile state is unavailable" in caplog.text
