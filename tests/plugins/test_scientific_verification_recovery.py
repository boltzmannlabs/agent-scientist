"""A verification-service failure is not a verdict on the key and must not end running work."""
import importlib
import json
import time
from types import SimpleNamespace

import httpx
import pytest
import requests

from plugins.boltzmann import auth, authentication, job_monitor, model_client, model_context, model_gateway, nodeapi_helpers, tools
from plugins.boltzmann.host import PluginState, profile_scope, save_secret, update_config
from plugins.boltzmann.model_client import BoltzmannClient


class Response:
    """The slice of ``requests.Response`` the verifier reads."""
    def __init__(self, status=200, payload=None, raw=None):
        self.status_code=status
        self.raw=raw if raw is not None else json.dumps(payload if payload is not None else {'success': True}).encode()
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def iter_content(self, chunk_size): yield self.raw


def serve_verification(monkeypatch, answers, log=None):
    """Answer each verifier request with the next entry (raised when it is an exception), repeating the last.

    Every request is recorded in ``log``, so one list can count across several installed answers."""
    log=[] if log is None else log
    def get(url, **kwargs):
        assert url == authentication.AUTHENTICATE_URL and kwargs['allow_redirects'] is False
        log.append(kwargs['json']['apiToken'])
        answer=answers[min(len(log), len(answers))-1]
        if isinstance(answer, Exception): raise answer
        return answer
    monkeypatch.setattr(requests, 'get', get)
    return log


def hold_verification_clock(monkeypatch):
    """A gate clock the test moves by hand, so a trusted check expires exactly when meant."""
    clock=[1000.0]
    monkeypatch.setattr(auth, 'time', SimpleNamespace(monotonic=lambda: clock[0]))
    return clock


def test_verification_failure_is_not_a_key_verdict_and_starts_no_work(science_home, monkeypatch, capsys):
    from agent.error_classifier import classify_api_error
    from providers import get_provider_profile
    get_provider_profile('boltzmann_models')
    monkeypatch.setattr(nodeapi_helpers, '_REJECT_CONFIRM_SECONDS', 0)
    clock=hold_verification_clock(monkeypatch)
    save_secret('BOLTZMANN_API_KEY', 'fixture-key'); auth.authorize_saved_key()
    def stored(): return (science_home/'.env').read_bytes(), PluginState('boltzmann').path.read_bytes()
    before=stored()
    untrusted=requests.exceptions.SSLError("Max retries exceeded (Caused by SSLError(SSLCertVerificationError(1, "
        "'[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: private diagnostic')))")
    cases=[  # verifier answer, failure kind, its HTTP status, agent verdict, retryable
        (requests.Timeout('private diagnostic'), 'timeout', None, 'timeout', True),
        (requests.ConnectionError('private diagnostic'), 'connection', None, 'timeout', True),
        (untrusted, 'tls', None, 'ssl_cert_verification', False),
        (Response(503), 'server_error', 503, 'overloaded', True),
        (Response(500), 'server_error', 500, 'server_error', True),
        (Response(429), 'rate_limit', 429, 'rate_limit', True),
        (Response(408), 'server_error', 408, 'server_error', True),
        (Response(200, raw=b'not-json'), 'invalid_response', 200, 'server_error', True),
        (Response(200, payload={'success': False}), 'not_confirmed', 200, 'server_error', True),
        (Response(302), 'http_error', 302, 'unknown', False),
    ]
    for answer, kind, http_status, reason, retryable in cases:
        serve_verification(monkeypatch, [answer])
        assert authentication.authenticate('fixture-key').failure_kind == kind
        with pytest.raises(ConnectionError) as blocked: auth.require_authorized()
        assert 'fixture-key' not in str(blocked.value) and 'private diagnostic' not in str(blocked.value)
        verdict=classify_api_error(blocked.value, provider='boltzmann_models', model='glm')
        # No model request was made, so the model API has no HTTP status to report.
        assert (verdict.reason.value, verdict.retryable, verdict.status_code) == (reason, retryable, None), (kind, verdict)
        assert not verdict.should_fallback and not verdict.should_rotate_credential
        ran=[]
        outcome=json.loads(tools._run_with_timeout(lambda: ran.append(True), 'boltzmann_submit', {}))
        assert not ran and outcome['status'] == 'not_started'
        assert outcome['authorization_required'] is False and outcome['safe_to_retry'] is retryable
        assert outcome['verification_failure'] == kind and outcome['http_status'] == http_status
        assert auth.available() and stored() == before

    # The service refuses valid keys for short windows: one 401 is not a verdict, a repeated one is.
    calls=serve_verification(monkeypatch, [Response(401), Response()])
    assert auth.require_authorized() == 'fixture-key' and calls == ['fixture-key', 'fixture-key']
    clock[0] += auth.VERIFIED_FOR_SECONDS   # let that success expire before the next checks
    serve_verification(monkeypatch, [Response(401), requests.Timeout('private diagnostic')])
    with pytest.raises(ConnectionError) as unresolved: auth.require_authorized()
    assert unresolved.value.failure_kind == 'timeout'
    serve_verification(monkeypatch, [Response(401)])
    login=authentication.authenticate('fixture-key')
    assert login.failure_kind == 'rejected' and '/boltzmann_login' not in login.message
    with pytest.raises(PermissionError) as rejected: auth.require_authorized()
    assert '/boltzmann_login' in str(rejected.value)
    verdict=classify_api_error(rejected.value, provider='boltzmann_models', model='glm')
    assert verdict.reason.value == 'auth_permanent' and not verdict.retryable
    denied=json.loads(tools._run_with_timeout(lambda: pytest.fail('Rejected key started a tool'), 'boltzmann_submit', {}))
    assert denied['authorization_required'] is True

    # The other callers of the gate report the cause; none lets it escape as a traceback or as a key problem.
    serve_verification(monkeypatch, [requests.Timeout('private diagnostic')])
    assert model_gateway.setup_model() is False
    assert 'did not answer in time' in capsys.readouterr().out
    from plugins.boltzmann.job_store import JobStore
    store=JobStore(); tracked=store.track('Random_Antibody_Generation', 'fixture-document')
    job_monitor.check(store, tracked)
    monitored=store.get(tracked['id'])
    assert monitored['state'] == 'unknown' and not monitored['stopped'] and monitored['next_check'] > time.time()
    assert 'monitoring will retry' in monitored['last_result']['error']
    assert 'authorization_required' not in monitored['last_result']
    adapter=importlib.import_module('plugins.boltzmann.boltzmann_mcp_server')
    monkeypatch.setattr(adapter.mcp, 'run', lambda **kwargs: pytest.fail('MCP server started without a verified key'))
    with pytest.raises(SystemExit) as stopped: adapter.main()
    assert stopped.value.code == 2 and 'did not answer in time' in capsys.readouterr().err


def test_trusted_check_is_bound_to_profile_and_key_and_expires(science_home, monkeypatch):
    clock=hold_verification_clock(monkeypatch)
    calls=[]
    serve_verification(monkeypatch, [Response()], calls)
    save_secret('BOLTZMANN_API_KEY', 'fixture-key'); auth.authorize_saved_key()
    # One service check carries a run of requests.
    assert [auth.require_authorized() for _ in range(3)] == ['fixture-key']*3 and len(calls) == 1
    # The profile's own key and receipt are still read on every request.
    (science_home/'.env').unlink()
    with pytest.raises(PermissionError): auth.require_authorized()
    save_secret('BOLTZMANN_API_KEY', 'unauthorized')
    with pytest.raises(PermissionError): auth.require_authorized()
    assert len(calls) == 1
    # Neither an older key's nor another profile's success stands in for a new credential.
    save_secret('BOLTZMANN_API_KEY', 'rotated'); auth.authorize_saved_key()
    assert auth.require_authorized() == 'rotated' and len(calls) == 2
    other=science_home/'profiles'/'other'; other.mkdir(parents=True)
    with profile_scope(other):
        save_secret('BOLTZMANN_API_KEY', 'fixture-key'); auth.authorize_saved_key()
        assert auth.require_authorized() == 'fixture-key'
    assert len(calls) == 3
    # An expired check is made again, and the earlier success never covers a check that then fails.
    clock[0] += auth.VERIFIED_FOR_SECONDS
    assert auth.require_authorized() == 'rotated' and len(calls) == 4
    clock[0] += auth.VERIFIED_FOR_SECONDS
    serve_verification(monkeypatch, [requests.Timeout('private diagnostic')], calls)
    with pytest.raises(ConnectionError): auth.require_authorized()
    assert len(calls) == 5
    # A gateway refusal ends the trust at once and is itself surfaced unchanged.
    serve_verification(monkeypatch, [Response()], calls)
    assert auth.require_authorized() == 'rotated' and len(calls) == 6
    def refuse(request): return httpx.Response(401, json={'error': {'message': 'Invalid API key'}})
    client=BoltzmannClient(http_client=httpx.Client(transport=httpx.MockTransport(refuse)))
    with pytest.raises(Exception) as refused:
        client.chat.completions.create(model='glm', messages=[{'role': 'user', 'content': 'fixture'}])
    assert getattr(refused.value, 'status_code', None) == 401
    assert auth.require_authorized() == 'rotated' and len(calls) == 7


def test_real_agent_recovers_from_verification_outage_and_reuses_the_trusted_check_a_b_a(science_home, monkeypatch):
    from run_agent import AIAgent
    from providers import get_provider_profile
    from plugins.boltzmann.model_gateway import endpoint
    from hermes_cli.plugins import discover_plugins
    from agent import turn_api_error
    # Keep native classification and retry admission; omit only the wall-clock backoff. The gate's
    # clock is held, so a trusted check cannot lapse behind the test's back.
    waits=[]
    hold_verification_clock(monkeypatch)
    monkeypatch.setattr(turn_api_error, 'interruptible_backoff_sleep', lambda *a, **kw: waits.append(True))
    monkeypatch.setattr(model_context, 'model_limits', lambda model: model_context.ModelLimits(131072, 4096, 'fixture'))
    # The provider's own verdict must decide recovery; the built-in transport verdict for this
    # exception is ``timeout``, so ``overloaded`` proves the provider was consulted.
    profile=get_provider_profile('boltzmann_models'); classify=profile.classify_api_error; verdicts=[]
    def record(error, **context):
        verdicts.append(classify(error, **context)); return verdicts[-1]
    monkeypatch.setattr(profile, 'classify_api_error', record)
    owner=[None]; attempts={}; completions={}; sent=[]
    def verify(url, **kwargs):
        home=owner[0]; attempts[home]=attempts.get(home, 0)+1
        assert kwargs['json'] == {'apiToken': 'fixture-'+home.name}
        if attempts[home] == 1: return Response(503)
        return Response()
    monkeypatch.setattr(requests, 'get', verify)
    def handle(request):
        home=owner[0]; completions[home]=completions.get(home, 0)+1
        body=json.loads(request.content); sent.append(body)
        assert request.headers['authorization'] == 'Bearer fixture-'+home.name
        if completions[home] == 1:
            message={'role': 'assistant', 'content': None, 'tool_calls': [{'id': 'read-fixture', 'type': 'function',
                'function': {'name': 'read_file', 'arguments': json.dumps({'path': str(home/'input.txt')})}}]}
            finish='tool_calls'
        else:
            assert any('MARKER_'+home.name in str(m.get('content')) for m in body['messages'] if m['role'] == 'tool')
            message={'role': 'assistant', 'content': 'Completed using MARKER_'+home.name}; finish='stop'
        return httpx.Response(200, json={'id': 'recovery-fixture', 'object': 'chat.completion', 'created': 1,
            'model': 'glm-5.3', 'choices': [{'index': 0, 'message': message, 'finish_reason': finish}],
            'usage': {'prompt_tokens': 100, 'completion_tokens': 5, 'total_tokens': 105}})
    original=model_client.BoltzmannClient.__init__
    def initialize(self, **kwargs):
        kwargs['http_client']=httpx.Client(transport=httpx.MockTransport(handle)); original(self, **kwargs)
    monkeypatch.setattr(model_client.BoltzmannClient, '__init__', initialize)
    a,b=science_home/'a',science_home/'b'
    for home in (a,b):
        home.mkdir()
        with profile_scope(home):
            save_secret('BOLTZMANN_API_KEY', 'fixture-'+home.name); auth.authorize_saved_key()
            update_config(lambda c: c.update(model={'provider': 'boltzmann_models', 'default': 'glm'},
                compression={'enabled': False}, auxiliary={'title': {'enabled': False}}))
            (home/'input.txt').write_text('MARKER_'+home.name)
    # (profile, service checks its turn must cause, refused among them). A profile returned to inside
    # the interval needs no check at all: the success of its first visit still stands.
    for home, checks, refused in ((a, 2, 1), (b, 2, 1), (a, 0, 0)):
        with profile_scope(home):
            owner[0]=home; attempts[home]=completions[home]=0; sent.clear(); verdicts.clear(); waited=len(waits)
            before=(home/'.env').read_bytes(), PluginState('boltzmann').path.read_bytes()
            discover_plugins(force=True)
            agent=AIAgent(provider='boltzmann_models', model='glm', api_key='fixture-'+home.name,
                base_url=endpoint(), enabled_toolsets=['file'], skip_context_files=True, skip_memory=True,
                skip_background_review=True, quiet_mode=True, platform='cli', max_iterations=4, max_tokens=256)
            try:
                result=agent.run_conversation('Read '+str(home/'input.txt')+' and report its marker.')
                assert 'Completed using MARKER_'+home.name in result['final_response'], result
                assert 'rejected your API key' not in result['final_response']
                # A first visit asks the service for the check it refuses and for the one that then carries
                # both model requests; a third visit would mean the trusted check went unused.
                assert (attempts[home], completions[home]) == (checks, 2), (attempts[home], completions[home])
                assert [(v['reason'], v['retryable']) for v in verdicts] == [('overloaded', True)]*refused
                assert len(waits)-waited == refused
                assert sent[0]['messages'][0] == sent[1]['messages'][0]
                assert auth.available() and before == ((home/'.env').read_bytes(), PluginState('boltzmann').path.read_bytes())
            finally: agent.close()
    assert len(waits) == 2
