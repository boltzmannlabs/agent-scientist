"""Specialist editing/package installation use actual native imports and private storage."""
from dataclasses import replace
import importlib,json,pkgutil
from pathlib import Path
import pytest
from plugins.boltzmann.host import profile_scope,read_config
from plugins.boltzmann.specialists import store


def test_authoring_adapters_import_and_local_package_publish_is_scoped(science_home):
    import science_layer
    for row in pkgutil.iter_modules(science_layer.__path__):
        if row.name.startswith(('skill_add','specialist','subagent_package')):
            importlib.import_module('science_layer.'+row.name)
    from science_layer.subagent_package_install import install
    package=science_home/'package';package.mkdir()
    (package/'instructions.md').write_text('Return a cited evidence table from supplied data.')
    manifest={'schema_version':1,'id':'fixture-reviewer','name':'fixture-reviewer','version':'1.0.0',
        'authors':['SCI verification'],'license':'MIT','description':'Review supplied evidence.',
        'sci_requires':'>=0,<1','instructions':'instructions.md','output':'Evidence table',
        'tools':[],'skills':[],'dependencies':[],'references':[],'fixtures':[],
        'limits':{'max_iterations':5,'timeout_seconds':30},'platforms':['any']}
    (package/'input.txt').write_text('Synthetic supplied evidence.')
    (package/'expected.json').write_text('{}')
    manifest['fixtures']=[{'input':'input.txt','expected':'expected.json'}]
    import hermes_yaml
    (package/'manifest.yaml').write_text(hermes_yaml.safe_dump(manifest))
    class UI:
        def show(self,text):pass
        def choose(self,text,choices):return choices[0]
    target=science_home/'profiles/destination';target.mkdir(parents=True)
    before=(science_home/'config.yaml').read_bytes()
    installed=install(package,target,None,UI())
    assert installed.enabled and installed.package_info['state']=='ready'
    assert (target/'subagents/fixture-reviewer.json').is_file()
    assert not store.inventory()[0]
    assert before==(science_home/'config.yaml').read_bytes()
    from plugins.boltzmann.specialists.extensions import extension_home
    with profile_scope(target):
        assert 'science_specialists' in read_config()['platform_toolsets']['cli']
        assert extension_home(installed).is_relative_to(target)
        assert not (extension_home(installed)/'.env').exists()


def test_snapshot_freezes_grants_and_skill_preload_never_installs(science_home,monkeypatch):
    from plugins.boltzmann.specialists.snapshots import capture
    from tools.skills_tool import skill_view
    skill=science_home/'skills/private-check';skill.mkdir(parents=True)
    (skill/'SKILL.md').write_text('---\nname: private-check\ndescription: Inspect data\ndeps: [ffmpeg]\nrequired_environment_variables: [MISSING_TEST_SECRET]\n---\nRead the supplied evidence.')
    import pm
    monkeypatch.setattr(pm,'ensure',lambda *a,**k:pytest.fail('Read-only preloading must not install dependencies.'))
    from tools import skills_tool
    monkeypatch.setattr(skills_tool,'_capture_required_environment_variables',lambda *a,**k:pytest.fail('Read-only preloading must not prompt for credentials.'))
    assert json.loads(skill_view('private-check',preprocess=False,allow_setup=False))['success']
    item=store.save(store.Specialist('reviewer','Review supplied data.',tools=('read_file',)))
    first=capture('conversation-a')
    changed=store.save(replace(item,tools=('read_file','terminal')),expected_revision=item.revision)
    assert capture('conversation-a')['reviewer'].tools==first['reviewer'].tools
    assert capture('conversation-b')['reviewer'].revision==changed.revision
    destination=science_home/'profiles/copied';destination.mkdir(parents=True)
    copied=store.copy_to(changed,destination)
    assert not copied.enabled and copied.needs_review
    with profile_scope(destination):assert not store.load('reviewer').enabled
    assert store.load('reviewer').enabled
