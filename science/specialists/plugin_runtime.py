"""Use the native plugin host with the admitted private Python, never hot-swap parent imports."""
import os
import sys

from plugins.boltzmann.host import get_home

MODULE = 'plugins.boltzmann.specialists.plugin_runtime'


def selected_python():
    from pm.environments import committed_venv, install_state_dir, venv_python
    from pm.paths import repo_root
    home = get_home()
    if home.parent.name != 'subagent-data':
        raise PermissionError('Managed private plugin execution requires a specialist-private home.')
    environment = committed_venv(repo_root())
    if environment is None or not environment.resolve().is_relative_to(install_state_dir(repo_root()).resolve()/'environments'):
        raise ValueError('No admitted private plugin environment is available. Review its PM setup first.')
    python = venv_python(environment)
    if not python.is_file():
        raise ValueError('The admitted private plugin interpreter is unavailable. Repair its PM environment.')
    return python


def configured(config):
    from hermes_cli.plugin_isolation import host_launcher, isolation_mode
    return isolation_mode(config) == 'host' and host_launcher(config)[-2:] == ['-m', MODULE]


def ready_host(manager):
    """A live host keeps its generation; a new one takes the current committed selection."""
    python = str(selected_python())
    recorded = getattr(manager, '_sci_private_host_python', None)
    if manager._plugin_host().alive and recorded != python:
        return False
    manager._sci_private_host_python = python
    return True


def configure(ui, manager, manifests):
    from hermes_cli.config import read_user_config_raw, atomic_config_replace
    from hermes_cli.plugin_isolation import host_launcher
    from hermes_cli.plugins_loader import missing_python_dependencies, installed_in_selected_environment
    from science_layer.skill_add import Cancelled
    home = get_home()
    path = home/'config.yaml'
    config = read_user_config_raw(path)
    if configured(config):
        if not ready_host(manager):
            raise ValueError('Private dependencies were prepared in a new environment. The existing private plugin '
                'host keeps its current environment. Stop its running specialists and restart SCI before reviewing '
                'these new tools. No new tool grants were saved.')
        return
    missing = sorted({req for manifest in manifests.values() for req in missing_python_dependencies(manifest)})
    if not missing:
        return
    if not installed_in_selected_environment(missing):
        raise ValueError('Private plugin dependencies are not present in the admitted environment. Retry its PM setup.')
    python = selected_python()
    ui.show('Private dependencies are installed in: ' + str(python) + '\n'
        'The parent conversation keeps its existing interpreter. The native plugin host can run standalone '
        'private plugins in this managed environment. This is process separation, not an OS sandbox. '
        'Existing sandbox-launcher options are preserved. Native plugin-host API compatibility still applies; '
        'bundled SCI hooks stay in process. No model key is copied.')
    action = ui.choose('Run private plugins with their admitted dependencies?',
        ['Use managed private plugin host', 'Keep setup pending', 'Cancel'])
    if action == 'Cancel':
        raise Cancelled()
    if action != 'Use managed private plugin host':
        raise ValueError('Private dependency setup remains pending. Existing saved tool grants were kept.')
    # Re-read after consent so unrelated concurrent config edits are retained.
    fresh = read_user_config_raw(path)
    if fresh.get('plugins', {}).get('host') != config.get('plugins', {}).get('host') or fresh.get('plugins', {}).get('isolation') != config.get('plugins', {}).get('isolation'):
        raise ValueError('Private plugin execution settings changed during review. Review the current settings again.')
    plugins = fresh.setdefault('plugins', {})
    plugins['isolation'] = 'host'
    plugins.setdefault('host', {})['launcher'] = [*host_launcher(config), sys.executable, '-m', MODULE]
    atomic_config_replace(path, fresh)
    if not ready_host(manager):
        raise ValueError('The private plugin host is already running. Stop its specialists and restart SCI to load '
                         'the reviewed managed interpreter. Private files remain available.')


def main(arguments=None):
    args = list(sys.argv[1:] if arguments is None else arguments)
    if len(args) != 3 or args[1:] != ['-m', 'hermes_cli.plugin_host_child']:
        raise ValueError('This launcher accepts only the native private plugin-host command.')
    python = selected_python()
    os.execv(str(python), [str(python), '-m', 'hermes_cli.plugin_host_child'])


if __name__ == '__main__':
    raise SystemExit(main())
