"""Reviewed native plugin reuse; permissions and credentials remain profile-local."""
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from .host import prototype_root


def _is_link(path):
    from hermes_cli.profiles import _junction_target
    return path.is_symlink() or _junction_target(str(path)) is not None


def _link(source,target):
    from hermes_platform.host import facts
    if facts.os_family()=='windows':
        import _winapi
        _winapi.CreateJunction(str(source),str(target))
    else:target.symlink_to(source,target_is_directory=True)


def new_selection(row):
    manifest=row['manifest'];name=row['name']
    from .services import required_secrets
    if required_secrets(row) or row['config'].get('settings'):
        raise ValueError('Configure this plugin’s credentials/custom settings through native setup in the destination profile; unchecked private settings will not be copied.')
    if manifest.requires_plugins:
        raise ValueError('This plugin needs other plugins and joint permission review. Configure it through native setup in the destination profile.')
    if not row.get('toolsets'):
        raise ValueError('This plugin is not loaded with known native toolsets. Set it up in the source profile first; no tools are being granted.')
    config=deepcopy(row['config']);config['granted_capabilities']=list(manifest.capabilities)
    selected={'kind':'plugin','name':name,'config':config,'secrets':{},'verified':True,
        'toolsets':list(row['toolsets']),'verification':'Plugin-wide scope reviewed; authentication/execution not probed'}
    if manifest.source=='user':selected['plugin_source']=str(manifest.path)
    elif manifest.source!='bundled':
        raise ValueError('This plugin source needs a native installation in the destination; project-specific code is not implicitly shared.')
    return selected


@contextmanager
def installed_links(home,services):
    """Reuse explicitly selected code, rolling back only links created by this call."""
    created=[];home=Path(home)
    try:
        for service in services or ():
            raw=service.get('plugin_source')
            if not raw:continue
            name=Path(service['name'])
            if not name.parts or name.is_absolute() or '..' in name.parts:raise ValueError('Invalid plugin destination.')
            source=Path(raw).resolve(strict=True)
            if not source.is_dir() or not source.is_relative_to(prototype_root()/'data'):
                raise ValueError('Selected plugin code must belong to this independent installation.')
            if not any((source/filename).is_file() for filename in ('plugin.yaml','plugin.yml','plugin.json')):
                raise ValueError('Selected plugin has no native manifest.')
            target=home/'plugins'/name
            parents=[home/'plugins',*list(target.parent.parents)[:len(name.parts)-1],target.parent]
            if any(_is_link(path) for path in parents if path!=home):
                raise ValueError('Plugin destination parents cannot be directory links.')
            if not target.parent.resolve().is_relative_to(home.resolve()):raise ValueError('Plugin destination escapes its owning profile.')
            if target.exists() or target.is_symlink():
                if target.resolve()!=source:raise ValueError('A different plugin installation already occupies this destination. Review it through native setup.')
                continue
            target.parent.mkdir(parents=True,exist_ok=True)
            _link(source,target);created.append((target,source))
        yield
    except BaseException:
        for target,source in reversed(created):
            if _is_link(target) and target.resolve()==source:
                if target.is_symlink():target.unlink()
                else:target.rmdir()
        raise
