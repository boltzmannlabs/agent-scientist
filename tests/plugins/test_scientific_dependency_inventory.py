"""Only installed environment packages become requirements for the science union."""
import importlib.metadata
import importlib.util
import os
import sys

from plugins.boltzmann.host import prototype_root


def test_source_discovery_metadata_is_not_resolved_as_a_registry_dependency(science_home):
    path=prototype_root()/'distribution/distribution/scripts/dependencies.py'
    spec=importlib.util.spec_from_file_location('distribution_dependency_inventory',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    source=science_home/'source';source.mkdir()
    metadata=source/'unpublished_science_fixture-0.1.dist-info';metadata.mkdir()
    (metadata/'METADATA').write_text('Metadata-Version: 2.1\nName: unpublished-science-fixture\nVersion: 0.1\n')
    env={**os.environ,'PYTHONPATH':str(source)}
    requirements=module.installed_requirements(sys.executable,environment=env)
    assert 'pytest=='+importlib.metadata.version('pytest') in requirements
    assert all(not name.startswith(('unpublished-science-fixture==','hermes-agent==')) for name in requirements)
