"""Cards retain native file authorization, profile ownership and bounded previews."""
from pathlib import Path
import pytest

@pytest.fixture(autouse=True)
def science_home():
    yield


def test_output_cards_use_native_session_scope_and_refuse_other_profiles(tmp_path,monkeypatch):
    from starlette.testclient import TestClient
    from hermes_cli import profiles,web_server
    from hermes_state import SessionDB
    from plugins.boltzmann.dashboard.output_api import router
    from fastapi import FastAPI
    root=tmp_path/'homes';root.mkdir()
    monkeypatch.setattr(Path,'home',lambda:tmp_path)
    monkeypatch.setenv('HERMES_HOME',str(root))
    monkeypatch.setattr(profiles,'_get_default_hermes_home',lambda:root)
    monkeypatch.setattr(profiles,'_get_profiles_root',lambda:root/'profiles')
    (root/'config.yaml').write_text('{}')
    from hermes_cli.web_routers import files
    for name in ('a','b'):
        home=root/'profiles'/name;home.mkdir(parents=True);(home/'config.yaml').write_text('{}')
        workspace=home/'work';workspace.mkdir();(workspace/'result.txt').write_text('Result for '+name)
        with SessionDB(home/'state.db') as db:db.create_session('chat-'+name,'web',cwd=str(workspace))
    app=FastAPI();app.include_router(router)
    with TestClient(app) as client:
        for name in ('a','b','a'):
            response=client.get('/outputs/read',params={'path':'result.txt','profile':name,'session_id':'chat-'+name})
            assert response.status_code==200,response.text
            import base64
            assert base64.b64decode(response.json()['data_url'].split(',')[1]).decode()=='Result for '+name
            listing=client.get('/outputs/list',params={'path':'.','profile':name,'session_id':'chat-'+name})
            assert listing.status_code==200,listing.text
            assert listing.json()['read_only'] and listing.json()['entries'][0]['name']=='result.txt'
        foreign=client.get('/outputs/read',params={'path':'result.txt','profile':'b','session_id':'chat-a'})
        assert foreign.status_code in {403,404}
