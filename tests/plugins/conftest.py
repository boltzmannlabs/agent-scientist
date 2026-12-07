"""Fixtures stay in prototype data; scientific tests cannot reach remote services."""
from pathlib import Path
import uuid
import pytest

@pytest.fixture
def tmp_path():
    # Keep SCI's explicitly activated fixture homes in the independent workspace.
    # The native runner still owns separate per-file subprocess/temp roots.
    from plugins.boltzmann.host import prototype_root
    path=prototype_root()/'data/tests'/('fixtures-'+uuid.uuid4().hex)
    path.mkdir(parents=True,mode=0o700)
    return path

@pytest.fixture(autouse=True)
def no_external_network(monkeypatch):
    import httpx, requests, socket, io, json
    attempts=[]
    def blocked(*args,**kwargs):
        import traceback
        attempts.append([frame.filename+':'+frame.name for frame in traceback.extract_stack(limit=9)])
        raise AssertionError('Scientific tests must use controlled transport responses.')
    async def blocked_async(*args,**kwargs):return blocked()
    monkeypatch.setattr(httpx.HTTPTransport,'handle_request',blocked)
    monkeypatch.setattr(httpx.AsyncHTTPTransport,'handle_async_request',blocked_async)
    monkeypatch.setattr(requests.adapters.HTTPAdapter,'send',blocked)
    monkeypatch.setattr(socket,'create_connection',blocked)
    # Public catalogs are ancillary to these tests; their absence is a controlled response.
    from agent import model_metadata, model_metadata_http, models_dev
    from contextlib import contextmanager
    def catalog_response(*a,**kw):
        return httpx.Response(200,json={'data':[]},request=httpx.Request('GET','https://catalog.example.test/models'))
    @contextmanager
    def catalog_stream(*a,**kw):yield catalog_response()
    monkeypatch.setattr(model_metadata_http,'get',catalog_response)
    monkeypatch.setattr(model_metadata_http,'stream',catalog_stream)
    monkeypatch.setattr(model_metadata,'fetch_model_metadata',lambda *a,**kw:{})
    monkeypatch.setattr(model_metadata,'fetch_endpoint_model_metadata',lambda *a,**kw:{})
    monkeypatch.setattr(model_metadata,'detect_local_server_type',lambda *a,**kw:None)
    monkeypatch.setattr(models_dev,'_fetch_models_dev_from_network',lambda **kw:({},''))
    # Native provider discovery is a separate urllib transport. Ordinary tests
    # have a controlled catalog; wire tests replace this with a loopback server.
    from hermes_cli import urllib_security
    def model_catalog(request,**kwargs):
        if not request.full_url.rstrip('/').endswith('/models'):return blocked()
        return io.BytesIO(json.dumps({'data':[{'id':name} for name in
            ('qwen','glm','discoveryrsi','codex','inkling')]}).encode())
    monkeypatch.setattr(urllib_security,'open_credentialed_url',model_catalog)
    yield
    assert not attempts, 'Uncontrolled request stacks: '+str(attempts)

@pytest.fixture(autouse=True)
def science_home(monkeypatch,tmp_path, _isolate_hermes_home):
    from plugins.boltzmann.host import prototype_root, profile_scope
    home=prototype_root()/'data/tests'/uuid.uuid4().hex
    home.mkdir(parents=True,mode=0o700)
    monkeypatch.setenv('HERMES_HOME',str(home))
    monkeypatch.setattr(Path,'home',lambda:home)
    with profile_scope(home):
        from plugins.boltzmann.host import update_config
        update_config(lambda c:c.update(plugins={"enabled":["boltzmann"],"entries":{"boltzmann":{"settings":{"shared_inference":True}}}}))
        yield home
