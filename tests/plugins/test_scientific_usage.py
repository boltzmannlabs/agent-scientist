"""Usage comes from the owning gateway and the actual main-model request."""
from types import SimpleNamespace


def test_usage_reads_the_conversation_owner_and_highlights_account_fields(science_home,monkeypatch):
    from contextlib import redirect_stdout
    from copy import deepcopy
    from datetime import timedelta
    from io import StringIO
    from rich.console import Console
    from rich.ansi import AnsiDecoder
    from science_layer.cli import ScientistCLI
    from science_layer.rpc import register
    from plugins.boltzmann import onboarding
    from plugins.boltzmann.authentication import AuthenticationResult
    from plugins.boltzmann.host import profile_scope
    from plugins.boltzmann.model_response import remember_response
    from plugins.boltzmann.model_gateway import endpoint
    from gateway.session_context import scoped_current_session_id
    from hermes_cli.gateway_agent import GatewayAgent
    from hermes_cli.gateway_connection import SessionState
    from hermes_state import SessionDB
    from cli import datetime

    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(True,'verified'))
    handlers={};register(SimpleNamespace(register_rpc=lambda name,handler:handlers.update({name:handler})))
    homes=[science_home/'a',science_home/'b']
    for home in homes:
        home.mkdir()
        with profile_scope(home):
            onboarding.login(token='fixture-'+home.name)
        with SessionDB(home/'state.db') as db:
            db.create_session('owned-session','cli',system_prompt='frozen-'+home.name)
            db.append_message('owned-session','user',content='hello')
            db.append_message('owned-session','assistant',content='saved answer')
    for home in (homes[0],homes[1],homes[0]):
        with profile_scope(home),SessionDB(home/'state.db') as db:
            model,limit,used,balance=('qwen',131072,42000,99.97) if home==homes[0] else ('glm',202752,31000,12.34)
            key='fixture-'+home.name
            before_key=(home/'.env').read_bytes()
            response=SimpleNamespace(id='request-'+home.name,
                usage=SimpleNamespace(prompt_tokens=200,completion_tokens=30,total_tokens=230),
                billing={'input_credits':'0.02','output_credits':'0.01','total_credits':'0.03','status':'submitted',
                         'managed_by':'boltzmann_gateway','pricing_model':model,'currency':'INR'},
                account={'email':home.name+'@example.test','credits':balance,'freezedCredits':5})
            with scoped_current_session_id('owned-session'):
                remember_response(home,endpoint(),key,model,response)
            state=SessionState('owned-session')
            state.info={'model':model,'provider':'boltzmann_models','context_length':limit}
            state.usage={'input_tokens':99821,'output_tokens':237,'prompt_tokens':152813,'completion_tokens':237,
                'total_tokens':153050,'api_calls':4,'last_prompt_tokens':used,'context_length':limit,
                'context_source':'provider_usage','compression_count':2}
            calls=[]
            def call(method,**params):
                calls.append((method,params))
                if method=='config.set':return {}
                assert method=='plugin.boltzmann.account.get'
                assert params=={'session_id':'owned-session'}
                return handlers['account.get']({},**params)
            connection=SimpleNamespace(state=lambda session:state,call=call,epoch='fixture')
            agent=GatewayAgent(connection=connection,session_id='owned-session',model=model,provider='boltzmann_models')
            ui=ScientistCLI.__new__(ScientistCLI)
            ui.agent=agent;ui._session_db=connection;ui.session_id='owned-session';ui.verbose=False
            ui.session_start=datetime.now()-timedelta(seconds=61)
            ui.conversation_history=db.get_messages('owned-session')
            history=deepcopy(ui.conversation_history)
            stream=StringIO();console=Console(file=stream,width=140,force_terminal=True,color_system='truecolor')
            painted=[]
            def paint(value):painted.append(value);console.print(value)
            ui._console_print=paint
            # The native guard is retained; no Nous account exists for this profile.
            ui._print_nous_credits_block=lambda:False
            with redirect_stdout(stream):ui._handle_usage_command('/usage')
            plain='\n'.join(row.plain for row in AnsiDecoder().decode(stream.getvalue()))
            assert 'Session Token Usage' in plain and '99,821' in plain and '152,813' in plain
            assert f'{used:,} / {limit:,}' in plain and 'Compressions:' in plain
            assert '  📈 Boltzmann account · gateway response' in plain
            assert f'  Available credits: {balance:,.2f}' in plain and '  Frozen credits: 5.00' in plain
            assert home.name+'@example.test' in plain
            assert ('b@example.test' if home==homes[0] else 'a@example.test') not in plain
            assert key not in plain
            account=next(value for value in painted if 'Email:' in value.plain)
            assert len([span for span in account.spans if 'bold ' in str(span.style)])==3
            assert [method for method,_ in calls if method.startswith('plugin.')]==['plugin.boltzmann.account.get']
            assert ui.conversation_history==history and db.get_session('owned-session')['system_prompt']=='frozen-'+home.name
            assert (home/'.env').read_bytes()==before_key



def test_only_main_provider_response_is_appended_and_auxiliary_does_not_replace_it(science_home,monkeypatch):
    from plugins.boltzmann import presentation,onboarding,auth
    from plugins.boltzmann.authentication import AuthenticationResult
    from plugins.boltzmann.model_response import remember_response
    from plugins.boltzmann.model_gateway import endpoint
    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(True,'verified'))
    onboarding.login(token='fixture-key')
    def response(amount):
        return SimpleNamespace(id='fixture',billing={'input_credits':amount,'output_credits':'0.01','total_credits':amount},
            account={'email':'scientist@example.test','credits':99.97,'freezedCredits':5},
            usage=SimpleNamespace(prompt_tokens=200,completion_tokens=30,total_tokens=230))
    presentation.before_turn(session_id='fixture',turn_id='main')
    remember_response(science_home,endpoint(),'fixture-key','qwen',response('0.02'))
    presentation.after_request(provider='boltzmann_models',session_id='fixture',turn_id='main')
    remember_response(science_home,endpoint(),'fixture-key','qwen',response('0.99'))
    result=presentation.finish_reply('Answer',model='qwen',session_id='fixture',turn_id='main')
    assert 'Input credits: 0.02' in result and 'Input credits: 0.99' not in result
    presentation.before_turn(session_id='fixture',turn_id='other')
    presentation.after_request(provider='custom',session_id='fixture',turn_id='other')
    assert presentation.finish_reply('Other provider answer',model='qwen',session_id='fixture',turn_id='other') is None


def test_usage_formats_older_owner_responses_and_reports_unavailable_data(science_home):
    from science_layer.usage_view import print_account
    from hermes_cli.gateway_client import GatewayClientError
    painted=[];calls=[]
    payload={'authorized':True,'details':['Email: a@example.test','Available credits: not provided',
        'Frozen credits: 5.00','Latest gateway response: qwen · controlled-request']}
    def call(method,**params):
        calls.append((method,params))
        if isinstance(payload,Exception):raise payload
        return payload
    ui=SimpleNamespace(_session_db=SimpleNamespace(call=call),session_id='owned-session',_console_print=painted.append)
    assert print_account(ui)
    assert 'Boltzmann account · gateway response' in painted[-1].plain
    assert '  Available credits: not provided' in painted[-1].plain
    # A newer owner's empty projection must not fall back to stale legacy details.
    payload={**payload,'lines':[]};painted.clear()
    assert not print_account(ui) and not painted
    payload={'authorized':True,'details':[],
        'lines':['📈 Boltzmann account','Provider: boltzmann_models','Unavailable: verification failed']}
    assert print_account(ui)
    assert 'Unavailable: verification failed' in painted[-1].plain
    payload={**payload,'authorized':False};painted.clear()
    assert not print_account(ui) and not painted
    payload=GatewayClientError('owner unavailable')
    assert not print_account(ui)
    assert painted==['Boltzmann account snapshot is unavailable: owner unavailable']
    assert all(params=={'session_id':'owned-session'} for _,params in calls)
