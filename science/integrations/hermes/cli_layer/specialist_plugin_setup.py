"""Reviewed activation of retained specialist-private plugins through native PM admission."""
from pathlib import Path


def installed(home):
    from hermes_cli.plugins_discovery import collect_directory_manifests, resolve_manifest_winners
    root = Path(home)/'plugins'
    if root.is_symlink():
        raise ValueError('Private plugin storage cannot be a symbolic link.')
    return {key: manifest for key, manifest in resolve_manifest_winners(collect_directory_manifests()).items()
            if manifest.path and Path(manifest.path).resolve().is_relative_to(root)}


def admit_pending(home, ui):
    from hermes_cli import plugins_cmd as pc
    from hermes_cli.config import read_user_config_raw, save_env_value_secure
    from hermes_cli.plugin_capabilities import record_consent
    from hermes_cli.plugins_admission import AdmissionRefused
    from pm.plugin_declarations import read_python_declaration
    from plugins.boltzmann.profile_setup_services import credential, progress
    from agent.secret_scope import build_profile_secret_scope
    for key, manifest in installed(home).items():
        config = read_user_config_raw(Path(home)/'config.yaml').get('plugins', {})
        aliases = pc._plugin_aliases(key)
        if aliases & set(config.get('enabled', [])) and not aliases & set(config.get('disabled', [])):
            continue
        target = Path(manifest.path)
        declaration = read_python_declaration(target)
        declared = pc._declared_capabilities_from_manifest(declaration.manifest, key)
        ui.show(f'Pending private plugin: {key}\nDestination: {target}\n'
                f'Python dependencies: {declaration.install_requirements or "none declared"}\n'
                f'Whole-plugin host capabilities: {declared or "none declared"}\n'
                'PM checks and, when needed, builds this private managed environment before enabling the plugin. '
                'First activation can need an environment build even for a plugin without additional dependencies. '
                'Approved preparation may download software; Node dependencies can run installation scripts. '
                'The owning profile’s model login is reused; its configuration and credentials stay in their owning scope.')
        action = ui.choose(f'Prepare and enable private plugin {key}?',
                          ['Admit dependencies and enable plugin', 'Keep plugin disabled', 'Cancel'])
        if action == 'Keep plugin disabled':
            continue
        if action != 'Admit dependencies and enable plugin':
            from science_layer.skill_add import Cancelled
            raise Cancelled()
        pc._scan_plugin_tree(target, key, force=False, scan_decision_cb=lambda scan:
            ui.choose(f'Plugin scan: {scan.verdict}. Review findings: {scan.findings}',
                      ['Accept scan warnings', 'Cancel']) == 'Accept scan warnings')
        record_consent(key, declared, declared)
        secrets = build_profile_secret_scope(home)
        for spec in declaration.manifest.get('requires_env', []) or []:
            name = spec if isinstance(spec, str) else spec['name']
            if not secrets.get(name):
                value, _ = credential(getattr(ui, 'cli', None), ui, name, '')
                if value is None:
                    break
                save_env_value_secure(name, value)
        else:
            if (target/'package.json').exists():
                from pm.workspace import install_node_sidecar
                if install_node_sidecar(target, explicit=True):
                    raise ValueError('Managed Node preparation did not complete; private plugin files were retained.')
            try:
                with progress(ui, 'Private plugin dependency admission'):
                    pc._set_plugin_enabled(key, enable=True, aliases=aliases)
            except AdmissionRefused as exc:
                raise ValueError('Managed dependency admission did not complete for ' + key + ' (' +
                    type(exc).__name__ + '). Retained files can be retried through Review installed private additions. '
                    'No new specialist tool grants were saved. PM receipt: ' +
                    str(Path(home)/'logs/update_receipts/latest.json')) from None
            ui.show(f'{key}: managed dependency admission completed. Select its current tools below; '
                    'save the specialist and start a new conversation to grant access.')
