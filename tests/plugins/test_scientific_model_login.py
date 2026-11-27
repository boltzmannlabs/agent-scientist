"""Closing setup without a model selection preserves the active conversation."""
from types import SimpleNamespace
import sys
from science_layer import model_login


def test_login_child_owns_current_profile_and_leaves_conversation_frozen(science_home,monkeypatch):
    from science_layer.cli import ScientistCLI
    from plugins.boltzmann.profiles import create
    from plugins.boltzmann.host import profile_scope
    from hermes_cli.cli_factory import cli_factory
    calls=[];monkeypatch.setattr(sys.stdin,'isatty',lambda:True)
    monkeypatch.setattr(model_login.subprocess,'run',lambda argv,**kw:calls.append((argv,kw)) or SimpleNamespace(returncode=0))
    cli=ScientistCLI.__new__(ScientistCLI);cli._app=None;cli._agent_running=False
    cli.agent=SimpleNamespace(model='original',_cached_system_prompt='frozen',tools=['original'])
    cli.conversation_history=[{'role':'user','content':'keep this'}]
    before=(cli.agent.model,cli.agent._cached_system_prompt,list(cli.agent.tools),list(cli.conversation_history))
    a=create('login-a');b=create('login-b')
    for home in (a,b,a):
        with profile_scope(home):
            assert cli.process_command('/login') is True
            argv,kwargs=calls[-1]
            assert argv[1:4]==['-m','science_layer.entry','--sci-login-result']
            assert argv[-1]=='model'
            assert kwargs['env']['HERMES_HOME']==str(home)
            assert not getattr(cli,'_login_setup_open',False)
    assert (cli.agent.model,cli.agent._cached_system_prompt,cli.agent.tools,cli.conversation_history)==before


def test_busy_login_never_starts_a_setup_child(monkeypatch):
    monkeypatch.setattr(model_login.subprocess,'run',lambda *a,**k:(_ for _ in ()).throw(AssertionError('child started')))
    cli=SimpleNamespace(_agent_running=True)
    model_login.open_model_setup(cli)
    assert not hasattr(cli,'_login_setup_open')
