"""Account rendering is one panel, with decimal display and literal untrusted text."""
from io import StringIO
from rich.console import Console
from rich.panel import Panel
from plugins.boltzmann.authentication import AuthenticationResult
from plugins.boltzmann import onboarding
from science_layer.cli import ScientistCLI
from science_layer import wizards


def test_fractional_balance_is_formatted_without_changing_service_values():
    result=AuthenticationResult(True,'verified','user[bold]@example.test',8741.000000000045,595)
    output=StringIO();console=Console(file=output,width=140,color_system=None)
    console.print(result.account_panel(details='Tools authorized. Start /new.'))
    text=output.getvalue()
    assert text.count('Boltzmann account')==1
    assert 'Available credits: 8,741.00' in text and 'Frozen credits: 595.00' in text
    assert 'user[bold]@example.test' in text and '8741.000000000045' not in text
    assert result.credits==8741.000000000045


def test_login_success_and_failure_use_single_structured_panel(science_home,monkeypatch):
    from plugins.boltzmann import auth
    messages=[]
    class UI:
        def __init__(self,cli):pass
        def secret(self,*a):return 'fake-fixture-key'
    monkeypatch.setattr(wizards,'Wizard',UI)
    monkeypatch.setattr(auth,'current_key',lambda:'')
    monkeypatch.setattr(onboarding,'connect',lambda **kw:(AuthenticationResult(True,'verified','fixture@example.test',0,0),'Tools authorized.'))
    cli=ScientistCLI.__new__(ScientistCLI);cli._console_print=messages.append;cli._agent_running=False
    cli._sci_login('')
    assert len(messages)==2 and isinstance(messages[0],Panel)
    assert 'Available credits: 0.00' in messages[0].renderable.plain
    assert 'Tools authorized.' not in messages[0].renderable.plain
    assert messages[1].plain=='Tools authorized.'
    output=StringIO();console=Console(file=output,width=140,color_system=None)
    for message in messages:console.print(message)
    rendered=output.getvalue()
    assert rendered.index('╰') < rendered.index('Tools authorized.')
    monkeypatch.setattr(onboarding,'connect',lambda **kw:(AuthenticationResult(False,'Rejected'),'Rejected'))
    cli._sci_login('')
    assert messages[-1].title=='Boltzmann login failed' and messages[-1].renderable.plain=='Rejected'
