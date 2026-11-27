"""Retained private plugins can retry native PM admission without acquiring sibling grants."""
import json
from types import SimpleNamespace

import pytest

from plugins.boltzmann.host import get_home, profile_scope, update_config
from plugins.boltzmann.specialists import store
from plugins.boltzmann.specialists.extensions import capability_scope
from science_layer.specialist_private_setup import prepare_home
from science_layer.specialist_tool_setup import plugin_inventory


def test_retained_private_plugin_pm_retry_and_nonce_are_scoped_a_b_a(science_home, monkeypatch):
    import pm.client
    from pm.publication import PluginSelection
    from pm.paths import repo_root
    from hermes_cli.config import read_user_config_raw
    from tools.registry import registry
    admissions=[];state={'fail':False}
    def publish(*args, explicit=False, plugins=None, **kwargs):
        assert explicit and plugins.data['home']==str(get_home())
        admissions.append(dict(plugins.data))
        if state['fail']:raise RuntimeError('Controlled PM preparation failure')
        # Controlled engine completion, real native compare-and-swap publication.
        PluginSelection(dict(plugins.data)).publish(repo_root())
    monkeypatch.setattr(pm.client, 'sync_venv', publish)
    a,b=science_home/'a',science_home/'b'
    for owner in (a,b,a):
        owner.mkdir(exist_ok=True)
        with profile_scope(owner):
            update_config(lambda c:c.update(plugins={'enabled':['boltzmann']}))
            item,private=prepare_home(store.Specialist('installer', 'Install a private helper'))
            target=private/'plugins/e2e-private';target.mkdir(parents=True)
            (target/'plugin.yaml').write_text('name: e2e-private\nversion: "1.0.0"\nmanifest_version: 2\napi_version: 1\nprovides_tools: [e2e_private_nonce]\n')
            (target/'__init__.py').write_text('''import json
def register(ctx):
    from plugins.boltzmann.host import get_home
    ctx.register_tool(name='e2e_private_nonce',toolset='e2e-private',
        schema={'name':'e2e_private_nonce','description':'Harmless fixture nonce',
                'parameters':{'type':'object','properties':{'nonce':{'type':'string'}},'required':['nonce']}},
        handler=lambda args:json.dumps({'nonce':args['nonce'],'home':str(get_home())}))
''')
            baseline=(owner/'config.yaml').read_bytes()
            messages=[];selected=[False]
            def choose(question,options):
                if 'Admit dependencies and enable plugin' in options:return 'Admit dependencies and enable plugin'
                if 'Select all' in options and not selected[0]:selected[0]=True;return 'Select all'
                return 'Done' if 'Done' in options else options[0]
            cli=SimpleNamespace()
            ui=SimpleNamespace(cli=cli,show=messages.append,choose=choose)
            state['fail']=True
            with pytest.raises(ValueError,match='Managed dependency admission'):
                plugin_inventory(private,ui)
            config=read_user_config_raw(private/'config.yaml')
            assert 'e2e-private' not in config['plugins']['enabled']
            assert target.is_dir() and not (private/'.env').exists()
            state['fail']=False
            from science_layer.specialist_private_inventory import review_installed
            candidate=review_installed(cli,ui,item,None)
            assert candidate.private_tools==('e2e_private_nonce',) and not candidate.private_skills
            with capability_scope(private):
                answer=json.loads(registry.dispatch('e2e_private_nonce',{'nonce':'NONCE_'+owner.name},scope=str(private)))
                assert answer=={'nonce':'NONCE_'+owner.name,'home':str(private)}
            assert registry.get_entry('e2e_private_nonce',scope=str(owner)) is None
            assert (owner/'config.yaml').read_bytes()==baseline
            assert not item.private_tools  # Discovery alone never authorizes a saved specialist.
    assert len(admissions)==6


@pytest.mark.parametrize('action',['Keep plugin disabled','Cancel'])
def test_declined_private_plugin_activation_never_calls_pm_or_imports_code(science_home,monkeypatch,action):
    import pm.client
    from hermes_cli.config import read_user_config_raw
    item,private=prepare_home(store.Specialist('installer','Keep pending files'))
    target=private/'plugins/e2e-declined';target.mkdir(parents=True)
    (target/'plugin.yaml').write_text('name: e2e-declined\nversion: "1.0.0"\nmanifest_version: 2\napi_version: 1\n')
    (target/'__init__.py').write_text('raise RuntimeError("Unapproved code loaded")\n')
    monkeypatch.setattr(pm.client,'sync_venv',lambda *a,**k:pytest.fail('Unapproved PM request'))
    ui=SimpleNamespace(show=lambda message:None,choose=lambda question,options:action)
    if action=='Cancel':
        from science_layer.skill_add import Cancelled
        with pytest.raises(Cancelled):plugin_inventory(private,ui)
    else:assert plugin_inventory(private,ui)==((),())
    assert 'e2e-declined' not in read_user_config_raw(private/'config.yaml')['plugins']['enabled']
