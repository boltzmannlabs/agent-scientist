"""A completed child's exact report is a verified artifact, not ambient filesystem access."""
import json
import os

import httpx
import pytest

from plugins.boltzmann import auth, onboarding, model_client, model_context
from plugins.boltzmann.authentication import AuthenticationResult
from plugins.boltzmann.host import profile_scope, update_config
from plugins.boltzmann.specialists import runtime, store
from plugins.boltzmann.specialists.assignment import verified_artifacts


def test_real_report_handoff_is_readable_only_when_verified_in_the_same_assignment_a_b_a(science_home, monkeypatch):
    from run_agent import AIAgent
    from hermes_cli.plugins import discover_plugins
    monkeypatch.setattr(onboarding, 'authenticate_api_key', lambda key: AuthenticationResult(True, 'fixture'))
    monkeypatch.setattr(auth, 'validate_api_key', lambda key: True)
    monkeypatch.setattr(model_context, 'model_limits', lambda model: model_context.ModelLimits(131072, 4096, 'fixture'))
    active = {}
    def respond(request):
        body = json.loads(request.content)
        prior = [m for m in body['messages'] if m['role'] == 'tool']
        goal = next(m['content'] for m in reversed(body['messages']) if m['role'] == 'user')
        audit = 'AUDIT_TASK' in goal
        if audit:assert str(active['report']) in json.dumps(body['messages'])
        if not prior:
            paths = [active['report'], active['unrelated']] if audit else [active['input']]
            message = {'role': 'assistant', 'tool_calls': [{'id': 'read-' + str(i), 'type': 'function',
                'function': {'name': 'read_file', 'arguments': json.dumps({'path': str(path)})}}
                for i, path in enumerate(paths)]}
            finish = 'tool_calls'
        else:
            assert active['marker'] in json.dumps(prior)
            assert 'PRIVATE_NEARBY_DATA' not in json.dumps(prior)
            message = {'role': 'assistant', 'content': ('AUDITED ' if audit else '') + active['marker']}
            finish = 'stop'
        return httpx.Response(200, json={'id': 'fixture', 'object': 'chat.completion', 'created': 1,
            'model': body['model'], 'choices': [{'index': 0, 'message': message, 'finish_reason': finish}],
            'usage': {'prompt_tokens': 200, 'completion_tokens': 10, 'total_tokens': 210}})
    original = model_client.BoltzmannClient.__init__
    def initialize(self, **kwargs):
        kwargs['http_client'] = httpx.Client(transport=httpx.MockTransport(respond))
        original(self, **kwargs)
    monkeypatch.setattr(model_client.BoltzmannClient, '__init__', initialize)
    a, b = science_home/'a', science_home/'b'
    foreign = None
    for home in (a, b, a):
        home.mkdir(exist_ok=True)
        with profile_scope(home):
            update_config(lambda c: c.update(model={'provider': 'boltzmann_models', 'default': 'qwen'},
                platform_toolsets={'cli': ['file', 'science_specialists']}, compression={'enabled': False},
                auxiliary={'title': {'enabled': False}}, delegation={'prefix_stagger_seconds': 0}))
            onboarding.login(token='fixture-' + home.name)
            if not store.inventory()[0]:
                for name in ('reader', 'auditor'):
                    store.save(store.Specialist(name, 'Read only approved files', tools=('read_file',)))
            source = home/'input.txt'; source.write_text('ORIGINAL_' + home.name)
            unrelated = home/'private.txt'; unrelated.write_text('PRIVATE_NEARBY_DATA')
            active.update(input=source, unrelated=unrelated, marker=source.read_text())
            discover_plugins(force=True)
            parent = AIAgent(provider='boltzmann_models', model='qwen', api_key='fixture-' + home.name,
                enabled_toolsets=['file', 'science_specialists'], skip_memory=True, skip_context_files=True,
                skip_background_review=True, quiet_mode=True, max_iterations=4, platform='cli', max_tokens=256)
            try:
                parent._current_turn_id='fixture-handoff'
                result=json.loads(runtime.run('reader', 'WORKER_TASK Read ' + str(source), parent_agent=parent))
                report=next(p for p in result['report_artifacts'] if p.endswith('.md'))
                from pathlib import Path
                active['report']=Path(report)
                assert Path(report).read_text()==active['marker']
                if os.name=='posix':assert Path(report).stat().st_mode & 0o777==0o600
                assignment=parent._sci_specialist_assignment
                assert report in verified_artifacts(assignment, result['report_artifacts'])
                assert any(p.endswith('.log') for p in result['report_artifacts'])
                if foreign and str(home)==str(b):
                    with pytest.raises(ValueError, match='not a frozen input or recorded output'):
                        runtime.run('auditor', 'AUDIT_TASK', artifacts=[foreign], parent_agent=parent)
                audit=json.loads(runtime.run('auditor', 'AUDIT_TASK Read the exact returned sibling report',
                    artifacts=result['report_artifacts'], delivery='intermediate', parent_agent=parent))
                assert audit['results'][0]['summary']=='AUDITED ' + active['marker']
                Path(report).write_text('mutated')
                with pytest.raises(ValueError, match='bytes changed'):
                    runtime.run('auditor', 'AUDIT_TASK', artifacts=[report], parent_agent=parent)
                if home==a and foreign is None:foreign=report
            finally:parent.close()
