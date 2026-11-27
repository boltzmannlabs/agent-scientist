"""Successful login can open a fresh native conversation; failure never resets it."""
from types import SimpleNamespace
from plugins.boltzmann import onboarding, auth
from plugins.boltzmann.authentication import AuthenticationResult
from plugins.boltzmann.host import profile_scope, save_secret
from science_layer import wizards
from science_layer.cli import ScientistCLI


def test_replacement_and_activation_follow_success_only_in_owning_profile(science_home, monkeypatch):
    messages=[]; resets=[]; prompts=[]; accept=[True]
    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(accept[0],'verified' if accept[0] else 'Rejected'))
    class UI:
        def __init__(self, cli):pass
        def secret(self,*args):return 'fixture-replacement'
        def choose(self,question,options):
            prompts.append(question)
            return 'Keep the current conversation' if 'When should' in question else options[0]
    monkeypatch.setattr(wizards,'Wizard',UI)
    cli=ScientistCLI.__new__(ScientistCLI)
    cli._console_print=messages.append;cli._cmd_new=resets.append
    cli._app=SimpleNamespace(is_running=True);cli._agent_running=False
    a=science_home/'profiles/a';b=science_home/'profiles/b'
    for home in (a,b):
        home.mkdir(parents=True)
        with profile_scope(home):save_secret('OTHER_SERVICE_KEY','fixture-preserved')
    for home in (a,b,a):
        with profile_scope(home):
            assert cli._sci_login('--replace --now') is True
            assert auth.current_key()=='fixture-replacement' and auth.available()
            assert (home/'.env').read_text().count('OTHER_SERVICE_KEY')==1
    assert resets==['/new --yes']*3 and not prompts
    with profile_scope(a):
        before=(a/'.env').read_bytes();accept[0]=False
        assert cli._sci_login('--replace --now') is True
        assert len(resets)==3 and (a/'.env').read_bytes()==before
        cli._agent_running=True
        assert cli._sci_login('--replace --now') is True and len(resets)==3
        assert 'Finish or cancel' in messages[-1]
