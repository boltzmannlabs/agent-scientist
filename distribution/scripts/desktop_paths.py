"""Native Electron layouts and links within the disposable desktop workspace."""
from pathlib import Path
import os
import subprocess


def electron_executable(dependency_root, platform):
    layouts = {'linux': ('electron',), 'win32': ('electron.exe',),
               'darwin': ('Electron.app', 'Contents', 'MacOS', 'Electron')}
    try: parts = layouts[platform]
    except KeyError as error: raise ValueError('Unsupported Electron platform: '+platform) from error
    return Path(dependency_root)/'node_modules/electron/dist'/Path(*parts)


def link_dependencies(destination, target):
    destination, target = Path(destination), Path(target).resolve()
    if destination.exists() or destination.is_symlink():
        if destination.resolve() != target:
            raise ValueError('Desktop dependency path belongs to another workspace: '+str(destination))
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    target.mkdir(parents=True, exist_ok=True)
    if os.name == 'nt':
        # Directory junctions do not require Developer Mode / symlink privilege.
        # Expand quoted path values in cmd, rather than interpolating path text
        # as command syntax (workspace names may contain spaces or ampersands).
        subprocess.run('mklink /J "%SCI_DIST_JUNCTION_DESTINATION%" "%SCI_DIST_JUNCTION_TARGET%"',
                       shell=True, executable='cmd.exe', check=True,
                       env={**os.environ, 'SCI_DIST_JUNCTION_DESTINATION': str(destination),
                            'SCI_DIST_JUNCTION_TARGET': str(target)},
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    else:
        destination.symlink_to(target, target_is_directory=True)
