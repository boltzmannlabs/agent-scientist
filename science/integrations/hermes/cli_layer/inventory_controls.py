"""Persist capability choices through the settings consumed by a fresh SCI runtime."""

from .side_session import busy as side_busy


def can_change(cli, ui):
    if (getattr(cli, "_agent_running", False) or side_busy(cli)
            or getattr(cli, "_science_running_worker", None)):
        ui.show("Finish the running work before changing capabilities.")
        return False
    return True


def cli_toolsets(config, *, include_default_mcp_servers=True):
    from hermes_cli.tools_config import _get_platform_tools

    return _get_platform_tools(config, "cli", include_default_mcp_servers=include_default_mcp_servers,
                               cached_plugins_only=True)


def configurable_toolsets():
    from hermes_cli.toolset_scope import toolset_allowed_for_platform
    from hermes_cli.tools_config import CONFIGURABLE_TOOLSETS, _CONFIG_ONLY_TOOLSETS

    return {key: (label, description) for key, label, description in CONFIGURABLE_TOOLSETS
            if key not in _CONFIG_ONLY_TOOLSETS and toolset_allowed_for_platform(key, "cli")}


def set_toolset_enabled(row, enabled):
    from hermes_cli.toolset_validation import parse_platform_toolsets_value
    from plugins.boltzmann.host import update_config

    if row.name == "clarify" or row.name not in configurable_toolsets():
        raise ValueError("This toolset is managed by SCI.")

    def save(config):
        platform = config["platform_toolsets"] = config.get("platform_toolsets") or {}
        saved = parse_platform_toolsets_value(platform.get("cli"))
        choices = {str(choice) for choice in saved or ()}
        defaults = {"hermes-cli", "hermes"}
        if saved is None or choices & defaults:
            # Expand the broad CLI bundle before changing one group. Carry forward
            # explicit entries, including disabled MCPs and the no_mcp sentinel.
            unrestricted = {**config, "agent": {**(config.get("agent") or {}), "disabled_toolsets": []}}
            choices = choices - defaults | cli_toolsets(unrestricted, include_default_mcp_servers=False)
        if enabled:
            choices.add(row.name)
        else:
            choices.discard(row.name)
        platform["cli"] = sorted(choices)
        known = config["known_builtin_toolsets"] = config.get("known_builtin_toolsets") or {}
        known["cli"] = sorted({*(known.get("cli") or ()), row.name})
        if (row.name in cli_toolsets(config)) != enabled:
            raise ValueError("A profile exclusion or a custom toolset controls this group. Review that setting with /tools.")

    update_config(save)


def set_skill_enabled(row, enabled):
    from agent.skill_utils import ESSENTIAL_SKILLS, parse_config_string_list
    from plugins.boltzmann.host import update_config

    identifiers = {row.name, *row.aliases}
    if identifiers & ESSENTIAL_SKILLS:
        raise ValueError("This skill is required by SCI.")

    def save(config):
        skills = config["skills"] = config.get("skills") or {}
        global_disabled = set(parse_config_string_list(skills.get("disabled")))
        cli_disabled = set(parse_config_string_list((skills.get("platform_disabled") or {}).get("cli")))
        if enabled:
            if (global_disabled | cli_disabled) & (identifiers - {row.name}):
                raise ValueError("A shared skill name is disabled. Review the shared setting in the skills configurator.")
            skills["disabled"] = sorted(global_disabled - identifiers)
            if "cli" in (skills.get("platform_disabled") or {}):
                skills["platform_disabled"]["cli"] = sorted(cli_disabled - identifiers)
        else:
            skills["disabled"] = sorted(global_disabled | {row.name})

    update_config(save)


def plugin_manifests():
    from hermes_cli.plugins_discovery import collect_directory_manifests, resolve_manifest_winners

    return resolve_manifest_winners(collect_directory_manifests())


def plugin_setup_requirements(name, manifest, config, secrets):
    from hermes_cli.plugin_capabilities import pending_capabilities

    required = [item if isinstance(item, str) else item.get("name") for item in manifest.requires_env]
    missing = [key for key in required if key and not secrets.get(key)]
    pending = (pending_capabilities(name, manifest.capabilities, config)
               if manifest.source != "bundled" else [])
    return missing, pending


def set_plugin_enabled(ui, row, enabled):
    from hermes_cli import plugins_cmd as pc
    from hermes_cli.plugins_admission import AdmissionRefused
    from hermes_cli.relay_plugin_cutover import LEGACY_RELAY_PLUGIN_KEYS

    manifest = plugin_manifests().get(row.name)
    if not manifest or manifest.kind != "standalone" or row.name in LEGACY_RELAY_PLUGIN_KEYS:
        raise ValueError("This plugin is managed outside the capability menu.")
    if enabled:
        from agent.secret_scope import build_profile_secret_scope
        from plugins.boltzmann.host import get_home, read_config

        missing, pending = plugin_setup_requirements(
            row.name, manifest, read_config(), build_profile_secret_scope(get_home()))
        if row.name == "boltzmann":
            from plugins.boltzmann.auth import available
            if not available():
                raise ValueError("Choose Configure to connect your Boltzmann account first.")
        if missing or pending:
            raise ValueError("Choose Configure to review the plugin's setup before enabling it.")
        ui.choose(f"Enable {row.name}? Plugin code runs with access to this host. "
                  "Its declared dependencies may need managed installation.",
                  ["Enable plugin", "Cancel"])
    try:
        # Native admission publishes both the dependency selection and the config.
        # Leave immediate activation, reload and existing toolset grants alone.
        pc._activate_key(row.name, enable=enabled)
    except (AdmissionRefused, pc.PluginOperationError) as error:
        raise ValueError(f"The plugin change was refused by SCI's plugin manager ({type(error).__name__}).") from None


def configure_plugin(cli, ui, name):
    if name == "boltzmann":
        cli._sci_login("")
        return
    from agent.secret_scope import build_profile_secret_scope
    from hermes_cli.config import save_env_value_secure
    from hermes_cli.plugin_capabilities import CAPABILITY_REGISTRY, record_consent
    from plugins.boltzmann.host import get_home, read_config
    from .wizards import Wizard

    manifest = plugin_manifests().get(name)
    if not manifest or manifest.kind != "standalone":
        raise ValueError("This plugin is no longer available for setup here.")
    missing, pending = plugin_setup_requirements(name, manifest, read_config(), build_profile_secret_scope(get_home()))
    if pending:
        descriptions = "\n".join(f"{cap} — {CAPABILITY_REGISTRY[cap].description}" for cap in pending)
        ui.choose(f"{name} requests these permissions\n{descriptions}\n"
                  "Granting them trusts the plugin with these host capabilities.",
                  ["Grant these permissions", "Cancel"])
    secret_ui = ui if hasattr(ui, "secret") else Wizard(cli)
    values = {key: secret_ui.secret(key, f"Enter {key} for {name}") for key in missing}
    for key, value in values.items():
        save_env_value_secure(key, value)
    if pending:
        record_consent(name, pending, manifest.capabilities)
    ui.show(f"Saved setup for {name} in this profile. Changes load with a fresh runtime.")


def toggle(cli, ui, row):
    enabled = not row.switch_enabled
    if row.kind == "MCP":
        from .inventory_setup import set_connection_enabled
        return set_connection_enabled(cli, ui, row.name, enabled)
    if not can_change(cli, ui):
        return False
    try:
        if row.kind == "plugin":
            set_plugin_enabled(ui, row, enabled)
        else:
            {"skill": set_skill_enabled, "toolset": set_toolset_enabled}[row.kind](row, enabled)
    except ValueError as error:
        ui.show(str(error))
        return False
    state = "Enabled" if enabled else "Disabled"
    ui.show(f"{state} {row.name} in this profile. Start a new conversation with /new to apply it.")
    return True
