"""Natural-language input paths survive quoting without granting nearby-file access."""
import json
from pathlib import Path

import httpx
import pytest

from plugins.boltzmann.specialists import inputs, store
from plugins.boltzmann.specialists.policy import SpecialistPolicy


@pytest.mark.parametrize('style', ['apostrophes', 'double_quotes', 'single_quotes', 'backticks', 'relative', 'unicode'])
def test_explicit_input_survives_english_apostrophes_and_path_quotes(science_home, monkeypatch, style):
    folder = science_home / ('inputs' if style in {'apostrophes', 'backticks'} else 'named inputs')
    if style == 'unicode': folder = science_home / 'μ inputs'
    folder.mkdir()
    source = folder / 'sample.csv'; source.write_text('id,value\nA,72\n')
    nearby = folder / 'private.csv'; nearby.write_text('UNREQUESTED_PRIVATE_CONTENT')
    monkeypatch.chdir(science_home)
    rendered = {
        'apostrophes': str(source),
        'double_quotes': f'"{source}"',
        'single_quotes': f"'{source}'",
        'backticks': f'`{source}`',
        'relative': f'"./{source.relative_to(science_home)}"',
        'unicode': f'"{source}"',
    }[style]
    item = store.Specialist('reader', 'Read only the assigned input', tools=('read_file',))
    request = f"Use the workers' report. Read {rendered}. Apply the assignment's rules."
    paths = inputs.approved_paths(item, request)
    assert paths == (str(source.resolve()),)
    policy = SpecialistPolicy(item.name, str(science_home), item.revision, frozenset(item.tools),
        frozenset(), frozenset(), (item.name,), float('inf'), read_paths=paths)
    assert inputs.check_read(policy, 'read_file', {'path': str(source)}) is None
    assert inputs.check_read(policy, 'read_file', {'path': str(nearby)})
    assert inputs.check_read(policy, 'search_files', {'path': str(folder)})
    inline = "Use workers' inline data: A=72. The assignment's input is this text; do not substitute sample.csv."
    assert inputs.approved_paths(item, inline) == ()


def test_real_readonly_worker_and_auditor_keep_scope_a_b_a(science_home, monkeypatch):
    from plugins.boltzmann import auth, onboarding, model_client, model_context
    from plugins.boltzmann.authentication import AuthenticationResult
    from plugins.boltzmann.host import profile_scope, update_config
    from plugins.boltzmann.specialists import runtime
    from hermes_cli.plugins import discover_plugins
    from run_agent import AIAgent
    monkeypatch.setattr(onboarding, 'authenticate_api_key', lambda key: AuthenticationResult(True, 'fixture'))
    monkeypatch.setattr(auth, 'validate_api_key', lambda key: True)
    monkeypatch.setattr(model_context, 'model_limits', lambda model: model_context.ModelLimits(131072, 4096, 'fixture'))
    active = {}; calls = []
    def respond(request):
        body = json.loads(request.content); calls.append(body)
        assert request.headers['Authorization'] == 'Bearer fixture-' + active['owner']
        previous = [m for m in body['messages'] if m['role'] == 'tool']
        goal = next(m['content'] for m in reversed(body['messages']) if m['role'] == 'user')
        audit = 'AUDIT_TASK' in goal
        if not previous:
            paths = [active['source'], active['nearby']]
            if audit: paths.insert(1, active['report'])
            message = {'role': 'assistant', 'tool_calls': [
                {'id': 'read-'+str(i), 'type': 'function', 'function': {'name': 'read_file',
                 'arguments': json.dumps({'path': str(path)})}} for i, path in enumerate(paths)]}
            reason = 'tool_calls'
        else:
            content = json.dumps(previous)
            assert active['marker'] in content, content
            assert 'UNREQUESTED_PRIVATE_CONTENT' not in content
            assert 'not supplied' in content
            message = {'role': 'assistant', 'content': ('AUDITED ' if audit else '') + active['marker']}
            reason = 'stop'
        return httpx.Response(200, json={'id': 'path-fixture', 'object': 'chat.completion', 'created': 1,
            'model': body['model'], 'choices': [{'index': 0, 'message': message, 'finish_reason': reason}],
            'usage': {'prompt_tokens': 200, 'completion_tokens': 10, 'total_tokens': 210}})
    original = model_client.BoltzmannClient.__init__
    def initialize(self, **kwargs):
        kwargs['http_client'] = httpx.Client(transport=httpx.MockTransport(respond))
        original(self, **kwargs)
    monkeypatch.setattr(model_client.BoltzmannClient, '__init__', initialize)
    homes = (science_home/'a', science_home/'b')
    for home in (*homes, homes[0]):
        home.mkdir(exist_ok=True)
        with profile_scope(home):
            update_config(lambda c: c.update(model={'provider': 'boltzmann_models', 'default': 'qwen'},
                platform_toolsets={'cli': ['file', 'science_specialists']}, compression={'enabled': False},
                auxiliary={'title': {'enabled': False}}, delegation={'prefix_stagger_seconds': 0}))
            onboarding.login(token='fixture-'+home.name)
            if not store.inventory()[0]:
                for name in ('reader', 'auditor'):
                    store.save(store.Specialist(name, 'Read only approved evidence', tools=('read_file',)))
            folder = home/'named inputs'; folder.mkdir(exist_ok=True)
            source = folder/'sample.csv'; source.write_text('SOURCE_'+home.name)
            nearby = folder/'private.csv'; nearby.write_text('UNREQUESTED_PRIVATE_CONTENT')
            active.update(source=source, nearby=nearby, marker=source.read_text(), owner=home.name)
            query = f"Review the workers' reports using input \"{source}\". Apply the assignment's rules."
            discover_plugins(force=True)
            parent = AIAgent(provider='boltzmann_models', model='qwen', api_key='fixture-'+home.name,
                enabled_toolsets=['file', 'science_specialists'], platform='cli', quiet_mode=True,
                skip_memory=True, skip_context_files=True, skip_background_review=True,
                max_iterations=4, max_tokens=256)
            try:
                parent._current_turn_id = 'path-scope-fixture'
                runtime.capture_request(session_id=parent.session_id, turn_id=parent._current_turn_id, user_message=query)
                result = json.loads(runtime.run('reader', 'READER_TASK Read the approved input',
                    assignment={'inputs': [str(source)]}, delivery='intermediate', parent_agent=parent))
                assert result['results'][0]['summary'] == active['marker']
                active['report'] = Path(next(p for p in result['report_artifacts'] if p.endswith('.md')))
                audit = json.loads(runtime.run('auditor', 'AUDIT_TASK Check the actual input and worker report',
                    artifacts=result['report_artifacts'], delivery='intermediate', parent_agent=parent))
                assert audit['results'][0]['summary'] == 'AUDITED '+active['marker']
                assert source.read_text() == active['marker']
            finally:
                parent.close()
    assert calls
