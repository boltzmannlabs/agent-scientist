"""SCI UI routes share profile authorization and never execute scientific operations."""
import importlib.util
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient
from plugins.boltzmann import __file__ as plugin_file


def test_read_only_dashboard_catalog_and_account_do_not_expose_credentials(science_home):
    path=Path(plugin_file).parent/'dashboard/plugin_api.py'
    spec=importlib.util.spec_from_file_location('scientific_ui_api',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    app=FastAPI();app.include_router(module.router,prefix='/api/plugins/boltzmann')
    with TestClient(app) as client:
        response=client.get('/api/plugins/boltzmann/catalog?query=enzyme')
        assert response.status_code==200 and response.json()['tools'] and not response.json()['authorized']
        account=client.get('/api/plugins/boltzmann/account').json()
        assert not account['available'] and not account['authorization']
        assert 'api_key' not in str(account).lower()
        assert client.post('/api/plugins/boltzmann/catalog').status_code==405


def test_overview_distinguishes_live_tools_from_pending_and_unconnected_services(science_home):
    from plugins.boltzmann import services
    from plugins.boltzmann.host import update_config
    update_config(lambda c:c.update(mcp_servers={'company':{'enabled':True,'url':'https://fixture.invalid/mcp'}},
        platform_toolsets={'cli':['boltzmann']}))
    # A saved choice does not claim that an unprobed MCP is connected, or that
    # credentials grant access in an existing conversation's frozen toolset.
    output=services.capability_overview(conversation_tools={'read_file'})
    assert 'mcp:company: enabled for new conversations; dependencies/connection not probed' in output
    assert 'tool:read_file · available in this conversation' in output
    assert 'tool:boltzmann_submit · missing profile authorization; execution blocked' in output
    assert 'api_key' not in output.lower()


def test_rejected_replacement_login_is_failure_even_when_previous_key_remains_authorized(science_home,monkeypatch):
    from types import SimpleNamespace
    from plugins.boltzmann import auth,onboarding
    from science_layer import rpc
    from plugins.boltzmann.authentication import AuthenticationResult
    from plugins.boltzmann.host import profile_scope
    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(
        key=='fixture-approved','Verified' if key=='fixture-approved' else 'Replacement rejected'))
    monkeypatch.setattr(auth,'validate_api_key',lambda key:key=='fixture-approved')
    path=Path(plugin_file).parent/'dashboard/plugin_api.py'
    spec=importlib.util.spec_from_file_location('scientific_login_api',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    app=FastAPI();app.include_router(module.router)
    methods={};rpc.register(SimpleNamespace(register_rpc=lambda name,handler:methods.update({name:handler})))
    a=science_home/'profiles/a';b=science_home/'profiles/b'
    for home in (a,b):home.mkdir(parents=True)
    with profile_scope(a):
        assert onboarding.verify_and_save(token='fixture-approved').authenticated
        before=(a/'.env').read_bytes()
        assert auth.available()
        with TestClient(app) as client:
            result=client.post('/login',json={'api_key':'fixture-rejected'}).json()
        assert result['authorized'] is False and result['ok'] is False
        assert result['message']=='Replacement rejected'
        rpc_result=methods['login']({'api_key':'fixture-rejected'})
        assert rpc_result['authorized'] is False and rpc_result['message']==result['message']
        assert (a/'.env').read_bytes()==before and auth.available()
    with profile_scope(b):
        assert not methods['login']({'api_key':'fixture-rejected'})['authorized']
        assert not (b/'.env').exists() and not auth.available()
    with profile_scope(a):
        assert auth.available() and (a/'.env').read_bytes()==before


def test_distribution_update_status_is_truthful_and_never_updates_a_runtime(science_home,monkeypatch):
    import json,subprocess
    from plugins.boltzmann.host import profile_scope,save_secret
    path=Path(plugin_file).parent/'dashboard/plugin_api.py'
    spec=importlib.util.spec_from_file_location('scientific_distribution_api',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    app=FastAPI();app.include_router(module.router,prefix='/api/plugins/boltzmann')
    metadata=json.loads((path.parents[3]/'.sci-build.json').read_text())
    def forbidden(*args,**kwargs):raise AssertionError('A managed-distribution status request must not run commands')
    monkeypatch.setattr(subprocess,'run',forbidden)
    homes=[science_home/'profiles'/name for name in ('a','b')]
    for home in homes:home.mkdir(parents=True)
    for home in [*homes,homes[0]]:
        with profile_scope(home):
            save_secret('SCI_FIXTURE_PRIVATE_TOKEN','private-'+home.name)
            before=(home/'.env').read_bytes()
            with TestClient(app) as client:
                response=client.get('/api/plugins/boltzmann/distribution/update/check?force=true')
                assert response.status_code==200
                status=response.json()
                assert status['current_version']==metadata['distribution_version']
                assert status['runtime_release']==metadata['release']
                assert status['runtime_commit']==metadata['commit']
                assert status['behind'] is None and not status['update_available'] and not status['can_apply']
                refused=client.post('/api/plugins/boltzmann/distribution/update').json()
                assert refused['ok'] is False and refused['error']=='managed_distribution'
                assert 'private-'+home.name not in str(status)+str(refused)
            assert (home/'.env').read_bytes()==before
