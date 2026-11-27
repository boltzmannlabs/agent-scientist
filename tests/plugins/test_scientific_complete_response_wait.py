"""Complete-JSON adapters outlive chunk deadlines without losing Stop or explicit limits."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
import math
import socket
import threading
import time
from types import SimpleNamespace

import httpx
import pytest

# Capture the real transports before the per-test external-network prohibition.
_REAL_SEND=httpx.HTTPTransport.handle_request
_REAL_CONNECT=socket.create_connection


@pytest.mark.parametrize('streaming',[False,True])
def test_complete_response_waits_and_remains_interruptible(science_home,monkeypatch,streaming):
    from plugins.boltzmann import auth,onboarding,model_context
    from plugins.boltzmann.authentication import AuthenticationResult
    from plugins.boltzmann.host import update_config
    from run_agent import AIAgent
    from agent.chat_completion_helpers import _StreamingCall,_resolve_nonstream_watchdogs
    from agent.chat_completion_nonstream import _NonStreamRequest
    from agent.memory_provider import spawn_context_thread
    state={'requests':[]};entered=threading.Event();release=threading.Event()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_POST(self):
            body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            assert self.path=='/v1/chat/completions' and body['stream'] is False
            state['requests'].append(body);entered.set();assert release.wait(10)
            value={'id':'wait-fixture','object':'chat.completion','created':1,'model':'glm',
                   'choices':[{'index':0,'message':{'role':'assistant','content':'Verified delayed fixture'},'finish_reason':'stop'}]}
            raw=json.dumps(value).encode();self.send_response(200);self.send_header('Content-Length',str(len(raw)))
            self.send_header('Content-Type','application/json');self.end_headers()
            try:self.wfile.write(raw)
            except (BrokenPipeError,ConnectionResetError):pass  # Stop closes only its owned request socket.
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    origin='http://127.0.0.1:'+str(server.server_port)+'/v1'
    def send(self,request):
        assert request.url.host=='127.0.0.1' and request.url.port==server.server_port
        return _REAL_SEND(self,request)
    def connect(address,*args,**kwargs):
        assert address==('127.0.0.1',server.server_port)
        return _REAL_CONNECT(address,*args,**kwargs)
    monkeypatch.setattr(httpx.HTTPTransport,'handle_request',send)
    monkeypatch.setattr(socket,'create_connection',connect)
    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(True,'fixture'))
    monkeypatch.setattr(auth,'validate_api_key',lambda key:True)
    monkeypatch.setattr(model_context,'model_limits',lambda model:model_context.ModelLimits(131072,4096,'fixture'))
    update_config(lambda c:c.update(providers={'boltzmann_models':{'base_url':origin}}))
    onboarding.login(token='fixture-wait')
    agent=AIAgent(model='glm',provider='boltzmann_models',api_key='fixture-wait',base_url=origin,
                  api_mode='chat_completions',enabled_toolsets=[],quiet_mode=True,skip_context_files=True,
                  skip_memory=True,skip_background_review=True,max_iterations=2)
    kwargs={'model':'glm','messages':[{'role':'user','content':'fixture'}]}
    try:
        assert math.isinf(_resolve_nonstream_watchdogs(agent,kwargs).stale_timeout)
        for stop in (False,True):
            entered.clear();release.clear();agent._interrupt_requested=False
            request=_StreamingCall(agent,kwargs,None) if streaming else _NonStreamRequest(agent,kwargs)
            outcome={}
            def work():
                try:outcome['response']=request.run()
                except BaseException as exc:outcome['error']=exc
            worker=spawn_context_thread(work,name='controlled-complete-response');worker.start()
            try:
                assert entered.wait(5),outcome
                if streaming:
                    assert math.isinf(request._stream_stale_timeout) and request._stream_timeouts()[1] is None
                    request.last_chunk_time['t']=time.time()-10_000
                else:request.call_start=time.time()-10_000
                if stop:
                    agent.interrupt('Stop from controlled test',hard_cancel=True);worker.join(5)
                    assert not worker.is_alive() and isinstance(outcome.get('error'),InterruptedError),outcome
                    assert 'response' not in outcome
                else:
                    release.set();worker.join(5)
                    assert not worker.is_alive() and 'error' not in outcome,outcome
                    assert outcome['response'].choices[0].message.content=='Verified delayed fixture'
            finally:release.set();worker.join(5)
        assert len(state['requests'])==2,'A silent complete response must not be replayed.'
        update_config(lambda c:c['providers']['boltzmann_models'].update(request_timeout_seconds=7,stale_timeout_seconds=9))
        assert _resolve_nonstream_watchdogs(agent,kwargs).stale_timeout==9
        request=_StreamingCall(agent,kwargs,None);request._resolve_stale_timeout()
        assert request._stream_stale_timeout==9 and request._stream_timeouts()[1]==7
    finally:release.set();agent.close();server.shutdown();server.server_close()


def test_only_declared_complete_adapters_use_complete_wait(science_home,monkeypatch):
    from agent.completion_wait import waits_for_complete_response,complete_response_stale_timeout
    from agent.chat_completion_helpers import _resolve_nonstream_watchdogs
    from agent.chat_completion_wait_notice import wait_notice_text
    class Complete:completion_response_mode='complete'
    agent=SimpleNamespace(client=SimpleNamespace(),provider='fixture',model='fixture',base_url='https://fixture.invalid/v1',
                          api_mode='chat_completions',_compute_non_stream_stale_timeout=lambda kwargs:17)
    assert not waits_for_complete_response(agent)
    assert _resolve_nonstream_watchdogs(agent,{}).stale_timeout==17
    agent.client=Complete()
    assert math.isinf(_resolve_nonstream_watchdogs(agent,{}).stale_timeout)
    monkeypatch.setenv('HERMES_API_CALL_STALE_TIMEOUT','11')
    assert complete_response_stale_timeout(agent,streaming=False)==11
    from plugins.boltzmann.host import update_config
    update_config(lambda c:c.update(providers={'fixture':{'stale_timeout_seconds':13}}))
    assert complete_response_stale_timeout(agent,streaming=False)==13
    text=wait_notice_text('fixture',61,'complete_response')
    assert 'complete response' in text and 'stream' not in text and 'auto-reconnect' not in text
