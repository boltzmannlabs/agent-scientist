"""Desktop layouts are data; dependency links are exercised on the actual host."""
import importlib.util
import pytest
from plugins.boltzmann.host import prototype_root


def desktop_paths():
    path=prototype_root()/'distribution/distribution/scripts/desktop_paths.py'
    spec=importlib.util.spec_from_file_location('prototype_desktop_paths',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def test_native_electron_layouts_stay_in_the_selected_dependency_tree(science_home):
    module=desktop_paths()
    for platform in ('linux','win32','darwin'):
        root=science_home/platform
        executable=module.electron_executable(root,platform)
        assert executable.is_relative_to(root/'node_modules/electron/dist')
        assert not executable.exists()
    assert module.electron_executable(science_home,'win32').suffix=='.exe'
    assert 'Electron.app' in module.electron_executable(science_home,'darwin').parts
    with pytest.raises(ValueError,match='Unsupported'):module.electron_executable(science_home,'unknown')


def test_dependency_links_reuse_only_the_owning_tree_and_preserve_foreign_files(science_home):
    module=desktop_paths()
    target=science_home/'prepared packages/node_modules';target.mkdir(parents=True)
    marker=target/'unchanged';marker.write_text('owned package')
    link=science_home/'build with spaces/node_modules'
    module.link_dependencies(link,target)
    assert link.resolve()==target.resolve() and (link/'unchanged').read_text()=='owned package'
    module.link_dependencies(link,target)
    foreign=science_home/'another installation/node_modules';foreign.mkdir(parents=True)
    with pytest.raises(ValueError,match='another workspace'):module.link_dependencies(link,foreign)
    assert marker.read_text()=='owned package' and not list(foreign.iterdir())
