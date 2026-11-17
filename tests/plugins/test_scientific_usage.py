"""Usage comes from the owning gateway and the actual main-model request."""
from types import SimpleNamespace


def test_usage_reads_the_conversation_owner_and_highlights_account_fields(science_home):
    from science_layer.cli import ScientistCLI
    cli=ScientistCLI.__new__(ScientistCLI)
    calls=[];painted=[]
    def call(method,**params):
        calls.append((method,params))
        return {'authorized':True,'details':['Email: scientist@example.test','Available credits: 99.97','Frozen credits: 5.00']}
    cli._session_db=SimpleNamespace(call=call);cli.session_id='owned-session'
    cli._agent_or_self=lambda name:'boltzmann_models';cli._console_print=painted.append
    assert cli._print_account_limits()
    assert calls==[('plugin.boltzmann.account.get',{'session_id':'owned-session'})]
    text=painted[0]
    assert 'scientist@example.test' in text.plain and 'Available credits: 99.97' in text.plain
    assert len([span for span in text.spans if span.style=='bold'])==3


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
