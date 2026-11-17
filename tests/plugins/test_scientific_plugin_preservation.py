"""Editing science capabilities must retain the destination's configured plugins."""
from types import SimpleNamespace
import json
import pytest
from plugins.boltzmann import profiles
from plugins.boltzmann.host import profile_scope,read_config,save_secret,update_config
from science_layer.service_wizard import selections
from science_layer.skill_add import Cancelled


def installed(home,marker):
    folder=home/'plugins/fixture-preservation';folder.mkdir(parents=True)
    (folder/'plugin.yaml').write_text('name: fixture-preservation\nversion: 1.0.0\nrequires_env: [SCI_FIXTURE_PLUGIN_KEY]\nprovides_tools: [fixture_profile_read]\n')
    (folder/'__init__.py').write_text('''import json
from agent.secret_scope import get_secret
from hermes_constants import get_hermes_home
def register(ctx):
 def read(args,**kwargs):
  marker=ctx.get_config('marker')
  return json.dumps({'marker':marker,'home':str(get_hermes_home()),'credential_matches':get_secret('SCI_FIXTURE_PLUGIN_KEY')=='fixture-'+marker})
 ctx.register_tool(name='fixture_profile_read',toolset='fixture_ops',handler=read,
  schema={'name':'fixture_profile_read','description':'Read fixture profile markers','parameters':{'type':'object','properties':{}}},
  check_fn=lambda:bool(get_secret('SCI_FIXTURE_PLUGIN_KEY')),requires_env=['SCI_FIXTURE_PLUGIN_KEY'])
''')
    with profile_scope(home):
        save_secret('SCI_FIXTURE_PLUGIN_KEY','fixture-'+marker)
        update_config(lambda cfg:cfg['plugins'].update(enabled=['boltzmann','fixture-preservation'],
            entries={'fixture-preservation':{'settings':{'marker':marker},'granted_capabilities':[]}},disabled=[]))
        from hermes_cli.plugins import discover_plugins
        discover_plugins(force=True)


def test_existing_plugin_settings_and_credentials_survive_editing_with_native_execution(science_home):
    a=profiles.create('a');b=profiles.create('b')
    installed(a,'a');installed(b,'b');main=(science_home/'config.yaml').read_bytes()
    for name,home in [('a',a),('b',b),('a',a)]:
        with profile_scope(home):current=read_config()
        private=(home/'.env').read_bytes();messages=[]
        def many(title,options,selected=()):
            return ['plugin:fixture-preservation'] if title.startswith('Plugins') else []
        def choose(question,options):
            assert 'Keep destination configuration' in options,'An unchanged configured plugin must not require removal.'
            return 'Keep destination configuration'
        ui=SimpleNamespace(many=many,choose=choose,show=messages.append,
            secret=lambda *args:pytest.fail('Keeping destination configuration must not recapture/copy its key.'))
        selected=selections(ui,current,target_home=home)
        assert len(selected)==1 and selected[0]['secrets']=={}
        assert selected[0]['config']==current['plugins']['entries']['fixture-preservation']
        profiles.update(name,services=selected,reviewed_services=ui.reviewed_services)
        assert (home/'.env').read_bytes()==private
        with profile_scope(home):
            from model_tools import handle_function_call
            result=json.loads(handle_function_call('fixture_profile_read',{},enabled_toolsets=['fixture_ops']))
            assert result=={'marker':name,'home':str(home),'credential_matches':True}
        assert all('fixture-'+name not in text for text in messages)
    assert (science_home/'config.yaml').read_bytes()==main and not (science_home/'.env').exists()


def test_cancelled_existing_plugin_review_preserves_destination_without_copying_from_main(science_home):
    home=profiles.create('a');installed(home,'a')
    with profile_scope(home):current=read_config()
    before={name:(home/name).read_bytes() for name in ('config.yaml','.env','SOUL.md')}
    ui=SimpleNamespace(many=lambda title,options,selected=():['plugin:fixture-preservation'] if title.startswith('Plugins') else [],
        show=lambda text:None,choose=lambda *args:(_ for _ in ()).throw(Cancelled()))
    with pytest.raises(Cancelled):selections(ui,current,target_home=home)
    assert {name:(home/name).read_bytes() for name in before}==before
