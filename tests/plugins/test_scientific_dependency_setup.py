"""Managed dependency failures retain selections and never publish a broken MCP."""
from types import SimpleNamespace
import subprocess,sys
import pytest
from plugins.boltzmann import services, tooluniverse_research
from plugins.boltzmann.host import profile_scope,read_config,update_config
from science_layer import service_wizard,wizards
from science_layer.profile_wizard import profile_wizard
from science_layer.skill_add import Cancelled


def test_managed_install_provisions_only_the_reviewed_default_mcps(science_home, monkeypatch):
    import pm
    from hermes_cli import mcp_config
    from hermes_cli.tools_config import _get_platform_tools
    from plugins.boltzmann import provider_routing, research_provider_defaults
    from plugins.boltzmann.default_mcps import provision

    install_calls = []
    tool_calls = []
    python = science_home / 'environments' / 'science-tooluniverse' / 'venv' / 'bin' / 'python'
    biomcp_bin = science_home / 'environments' / research_provider_defaults.BIOMCP_ENV / 'bin' / 'biomcp'

    def install(name, requirements, *, explicit, timeout):
        assert explicit
        install_calls.append((name, requirements))
        return python

    def install_tool(name, requirements, command, *, root, explicit, timeout):
        assert explicit
        tool_calls.append((name, requirements, command))
        return biomcp_bin

    def no_probe(*args, **kwargs):
        pytest.fail('Provisioning defaults must not contact an MCP server.')

    monkeypatch.setattr(pm, 'ensure_environment', install)
    monkeypatch.setattr(pm, 'ensure_python_tool', install_tool)
    monkeypatch.setattr(mcp_config, '_probe_single_server', no_probe)
    provision()
    config = read_config()
    servers = config['mcp_servers']
    defaults = set(provider_routing.TIER_0_FREE)
    assert defaults == {'tooluniverse', 'pubmed', 'clinicaltrials', 'opentargets',
                        'gprofiler', 'corollary', 'huggingface', 'biomcp'}
    assert set(servers) == defaults
    assert all(entry['enabled'] for entry in servers.values())
    assert defaults <= _get_platform_tools(config, 'cli')
    assert servers['tooluniverse']['command'] == str(python)
    assert servers['biomcp']['command'] == str(biomcp_bin)
    assert tooluniverse_research.is_reviewed_config(servers['tooluniverse'])
    for name, entry in servers.items():
        assert not services.required_secrets({'kind': 'mcp', 'config': entry})
        assert entry['tools'] == services.DEFAULTS[name]['tools']
        assert not entry['sampling']['enabled'] and not entry['elicitation']['enabled']

    update_config(lambda cfg: cfg['mcp_servers']['pubmed'].update(enabled=False))
    update_config(lambda cfg: cfg['mcp_servers']['clinicaltrials']['tools'].update(include=['get_study']))
    before = (science_home / 'config.yaml').read_bytes()
    provision()
    assert (science_home / 'config.yaml').read_bytes() == before
    assert 'pubmed' not in _get_platform_tools(read_config(), 'cli')
    assert install_calls == [('science-tooluniverse', [f'tooluniverse=={tooluniverse_research.VERSION}'])]
    assert tool_calls == [(
        research_provider_defaults.BIOMCP_ENV,
        [f'biomcp-cli=={research_provider_defaults.BIOMCP_VERSION}'],
        'biomcp',
    )]


def test_dependency_installation_requires_explicit_connection_approval(science_home,monkeypatch):
    import pm
    monkeypatch.setattr(pm,'ensure_environment',lambda *args,**kwargs:pytest.fail('Unapproved setup cannot install dependencies.'))
    with pytest.raises(ValueError,match='Approve'):services.discover('tooluniverse')
    ui=SimpleNamespace(many=lambda title,options,selected=():['mcp:tooluniverse'] if title=='MCP connections' else [],
        show=lambda text:None,choose=lambda *args:(_ for _ in ()).throw(Cancelled()))
    before=(science_home/'config.yaml').read_bytes()
    with pytest.raises(Cancelled):service_wizard.selections(ui,{})
    assert (science_home/'config.yaml').read_bytes()==before and not (science_home/'.env').exists()


def test_failed_managed_setup_can_retry_then_remove_without_repeating_profile_selections(science_home,monkeypatch):
    import pm
    managed=science_home/'controlled-managed-runtime';attempts=[];panels=[];messages=[]
    def fail_setup(name,requirements,**kwargs):
        assert kwargs['explicit'] is True
        attempts.append(name)
        # A real child process retains an incomplete managed download marker.
        subprocess.run([sys.executable,'-c',"from pathlib import Path;import sys;p=Path(sys.argv[1]);p.mkdir(exist_ok=True);(p/'partial-download').write_text('fixture');sys.exit(23)",str(managed)],check=True)
    monkeypatch.setattr(pm,'ensure_environment',fail_setup)
    from hermes_cli import mcp_config
    monkeypatch.setattr(mcp_config,'_probe_single_server',lambda *args,**kwargs:pytest.fail('A failed install cannot proceed to discovery.'))
    def many(self,title,options,selected=()):
        panels.append(title)
        return ['biopython'] if title=='Scientific skills' else ['mcp:tooluniverse'] if title=='MCP connections' else []
    monkeypatch.setattr(wizards.Wizard,'many',many)
    recover=iter(['Retry','Remove service'])
    def answer(questions):
        q=questions[0];question=q['question']
        if 'setup failed' in question:value=next(recover)
        elif question.startswith('Activate the new'):value='Stay in current profile'
        else:value=q['choices'][0]
        return {'outcome':'submitted','answers':{'sci_setup':value}}
    cli=SimpleNamespace(_console_print=messages.append,_clarify_callback=answer)
    before=(science_home/'config.yaml').read_bytes()
    assert profile_wizard(cli,'retained-draft')
    target=science_home/'profiles/retained-draft'
    assert target.is_dir() and len(attempts)==2 and panels.count('Scientific skills')==1
    with profile_scope(target):
        cfg=read_config();assert cfg['science']['skills']==['biopython'] and not cfg['mcp_servers']
    assert (managed/'partial-download').read_text()=='fixture'
    assert any('already installed remains available' in text for text in messages)
    assert (science_home/'config.yaml').read_bytes()==before and not (science_home/'.env').exists()

    # A completed installation survives connection retries; approval to connect
    # is still requested each time and only the reviewed tools are published.
    installed=[];probes=[];approvals=[]
    python = science_home / 'environments' / 'science-tooluniverse' / 'venv' / 'bin' / 'python'
    def installed_tool(*args,**kwargs):
        installed.append(args[0]);return python
    monkeypatch.setattr(pm,'ensure_environment',installed_tool)
    update_config(lambda cfg: cfg.setdefault('mcp_servers', {}).update(tooluniverse={
        'command':str(python.with_name('tooluniverse')), 'tools':{'include':['execute_tool']},
    }))
    def reconnect(*args,**kwargs):
        probes.append(args[0])
        if len(probes)==1:raise ConnectionError('Controlled connection failure')
        return [('PubMed_search_articles','Search public publications'),('future_tool','Unapproved')]
    monkeypatch.setattr(mcp_config,'_probe_single_server',reconnect)
    def retry_answer(questions):
        q=questions[0];question=q['question'];approvals.append(question)
        if 'setup failed' in question:value='Retry'
        elif ': allowed tools ' in question:
            value='Done' if any(row.startswith('[selected] PubMed_search_articles') for row in q['choices']) else next(row for row in q['choices'] if row.startswith('PubMed_search_articles —'))
        else:value=q['choices'][0]
        return {'outcome':'submitted','answers':{'sci_setup':value}}
    cli._clarify_callback=retry_answer
    assert profile_wizard(cli,'connection-retry')
    assert installed==['science-tooluniverse'] and probes==['tooluniverse','tooluniverse']
    assert approvals.count('Approve managed ToolUniverse installation?')==1
    assert approvals.count('Approve local server execution and any package-runner download shown above?')==2
    with profile_scope(science_home/'profiles/connection-retry'):
        config = read_config()['mcp_servers']['tooluniverse']
        assert config['tools']['include']==['PubMed_search_articles']
        assert config['command']==str(python)
        assert tooluniverse_research.is_reviewed_config(config)
    assert read_config()['mcp_servers']['tooluniverse']['tools']['include']==['execute_tool']
