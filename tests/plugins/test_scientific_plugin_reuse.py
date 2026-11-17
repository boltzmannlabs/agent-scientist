"""Selected user-plugin code is reusable without sharing its owner's secrets/state."""
from pathlib import Path
from types import SimpleNamespace
import json
import pytest
from plugins.boltzmann import profiles,profile_api,profile_plugins,profile_transactions
from plugins.boltzmann.host import profile_scope,read_config,save_secret,update_config
from science_layer.service_wizard import selections


@pytest.fixture
def selected_plugin(science_home):
    source=science_home/'plugins/fixture-reuse';source.mkdir(parents=True)
    (source/'plugin.yaml').write_text('name: fixture-reuse\nversion: 1.0.0\nprovides_tools: [fixture_reused_tool]\n')
    (source/'__init__.py').write_text('''import json
from hermes_constants import get_hermes_home
from agent.secret_scope import get_secret
def register(ctx):
 ctx.register_tool(name='fixture_reused_tool',toolset='fixture_reuse_ops',
  schema={'name':'fixture_reused_tool','description':'Controlled profile marker','parameters':{'type':'object','properties':{}}},
  handler=lambda args,**kwargs:json.dumps({'home':str(get_hermes_home()),'parent_key_present':bool(get_secret('SCI_FIXTURE_PARENT_KEY'))}))
''')
    update_config(lambda cfg:cfg['plugins'].update(enabled=['boltzmann','fixture-reuse'],entries={}))
    save_secret('SCI_FIXTURE_PARENT_KEY','fixture-parent-key')
    from hermes_cli.plugins import discover_plugins
    discover_plugins(force=True)
    ui=SimpleNamespace(show=lambda text:None,choose=lambda question,options:options[0],
        many=lambda title,options,selected=():['plugin:fixture-reuse'] if title.startswith('Plugins') else [])
    selected=selections(ui,{})
    assert selected[0]['toolsets']==['fixture_reuse_ops'] and selected[0]['plugin_source']==str(source)
    return selected,source


def check(home,has_key):
    from hermes_cli.plugins import discover_plugins
    from model_tools import handle_function_call
    with profile_scope(home):
        discover_plugins(force=True)
        result=json.loads(handle_function_call('fixture_reused_tool',{},enabled_toolsets=['fixture_reuse_ops']))
        assert result=={'home':str(home),'parent_key_present':has_key}


def test_cli_and_browser_creation_reuse_approved_code_with_profile_local_grants(science_home,selected_plugin):
    selected,source=selected_plugin;before=(science_home/'config.yaml').read_bytes()
    a=profiles.create('a',services=selected)
    from plugins.boltzmann.services import fingerprint
    body={'name':'b','skills':[],'sources':[],'config_fingerprint':fingerprint(read_config()),
        'services':[{'kind':'plugin','name':'fixture-reuse','approve_scope':True}]}
    b=Path(profile_api.create(body)['path'])
    for owner in (a,b):
        assert (owner/'plugins/fixture-reuse').resolve()==source.resolve()
        with profile_scope(owner):assert 'fixture_reuse_ops' in read_config()['platform_toolsets']['cli']
        from dotenv import dotenv_values
        assert not dotenv_values(owner/'.env').get('SCI_FIXTURE_PARENT_KEY')
    for owner,key in [(science_home,True),(a,False),(b,False),(a,False),(science_home,True)]:check(owner,key)
    assert (science_home/'config.yaml').read_bytes()==before


def test_failed_update_rolls_back_only_its_link_and_refuses_linked_parent_escape(science_home,selected_plugin,monkeypatch):
    selected,source=selected_plugin;target=profiles.create('update-target')
    before=(target/'config.yaml').read_bytes();original=profile_transactions.publish
    def fail(*args,**kwargs):raise ValueError('Controlled concurrent publication failure')
    monkeypatch.setattr(profile_transactions,'publish',fail)
    with pytest.raises(ValueError,match='publication failure'):profiles.update('update-target',services=selected)
    assert not (target/'plugins/fixture-reuse').exists() and (target/'config.yaml').read_bytes()==before
    assert (source/'__init__.py').is_file()
    monkeypatch.setattr(profile_transactions,'publish',original)
    outside=science_home/'separate-code';outside.mkdir()
    profile_plugins._link(outside,target/'plugins/linked-category')
    forged={**selected[0],'name':'linked-category/escape'}
    with pytest.raises(ValueError,match='parents'):
        with profile_plugins.installed_links(target,[forged]):pass
    assert not (outside/'escape').exists()
    profiles.update('update-target',services=selected)
    check(target,False)
